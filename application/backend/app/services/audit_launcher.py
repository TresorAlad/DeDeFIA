"""Création et mise en file d'attente d'un audit (manuel ou planifié)."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Audit, Platform, User
from app.privileges import user_can_bypass_ownership
from app.progress import initial_progress
from app.queue import enqueue_audit

settings = get_settings()


async def ensure_platform_ready_for_audit(
    db: AsyncSession,
    platform: Platform,
    user: User | None = None,
    *,
    allow_bypass: bool | None = None,
) -> None:
    bypass = allow_bypass if allow_bypass is not None else (
        await user_can_bypass_ownership(db, user) if user is not None else False
    )
    if platform.verification_status != "verified":
        if bypass:
            platform.verification_status = "verified"
            await db.commit()
            await db.refresh(platform)
        else:
            raise HTTPException(
                status_code=400,
                detail="Vérification de propriété requise avant de lancer un audit",
            )

    existing = await db.execute(
        select(Audit).where(
            Audit.platform_id == platform.id,
            Audit.status.in_(["queued", "running"]),
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409,
            detail="Un audit est déjà en cours pour cette plateforme.",
        )


async def create_and_enqueue_audit(
    db: AsyncSession,
    platform: Platform,
    *,
    engine: str | None = None,
    trigger: str = "manual",
    scan_profile: str = "standard",
) -> Audit:
    chosen = (engine or platform.schedule_engine or "scanners").strip().lower()
    if chosen not in settings.audit_engines_list:
        raise HTTPException(
            status_code=400,
            detail=f"Moteur d'audit inconnu « {chosen} ».",
        )

    audit = Audit(
        platform_id=platform.id,
        status="queued",
        engine=chosen,
        scan_profile=scan_profile,
        trigger=trigger,
        progress_json=initial_progress(chosen),
    )
    db.add(audit)
    await db.commit()
    await db.refresh(audit)

    try:
        enqueue_audit(audit.id)
    except Exception as exc:  # noqa: BLE001
        audit.status = "failed"
        audit.error_message = f"Impossible de mettre en file d'attente: {exc}"
        await db.commit()
        raise HTTPException(
            status_code=503,
            detail="File d'attente indisponible (Redis ?)",
        ) from exc

    return audit
