"""Planification périodique des audits automatiques."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import get_settings
from app.db import SessionLocal
from app.models import Platform
from app.services.audit_launcher import create_and_enqueue_audit, ensure_platform_ready_for_audit

settings = get_settings()

INTERVALS = {
    "daily": timedelta(days=1),
    "weekly": timedelta(days=7),
    "monthly": timedelta(days=30),
}


def compute_next_run(interval: str, from_dt: datetime | None = None) -> datetime:
    base = from_dt or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    delta = INTERVALS.get(interval, INTERVALS["weekly"])
    return base + delta


async def run_due_scheduled_audits() -> int:
    """Lance les audits planifiés dont l'échéance est dépassée. Retourne le nombre lancé."""
    now = datetime.now(timezone.utc)
    launched = 0

    async with SessionLocal() as db:
        result = await db.execute(
            select(Platform)
            .options(joinedload(Platform.owner))
            .where(
                Platform.schedule_enabled.is_(True),
                Platform.verification_status == "verified",
                Platform.next_scheduled_at.is_not(None),
                Platform.next_scheduled_at <= now,
            )
        )
        platforms = list(result.unique().scalars().all())

        for platform in platforms:
            interval = platform.schedule_interval or "weekly"
            try:
                await ensure_platform_ready_for_audit(
                    db,
                    platform,
                    user=platform.owner,
                )
                await create_and_enqueue_audit(
                    db,
                    platform,
                    engine=platform.schedule_engine,
                    trigger="scheduled",
                )
                platform.next_scheduled_at = compute_next_run(interval, now)
                launched += 1
                print(
                    f"[DEDE] Audit planifié lancé pour {platform.domain} "
                    f"(prochain : {platform.next_scheduled_at.isoformat()})"
                )
            except Exception as exc:  # noqa: BLE001
                # Reporte au prochain créneau pour ne pas boucler en erreur.
                platform.next_scheduled_at = compute_next_run(interval, now)
                print(f"[DEDE] Audit planifié ignoré pour {platform.domain}: {exc}")

        if platforms:
            await db.commit()

    return launched


async def scheduler_loop() -> None:
    interval_seconds = max(60, settings.scheduler_interval_minutes * 60)
    while True:
        try:
            count = await run_due_scheduled_audits()
            if count:
                print(f"[DEDE] Scheduler : {count} audit(s) planifie(s) lance(s).")
            try:
                from app.services.retention import purge_expired_audits

                removed = await purge_expired_audits()
                if removed:
                    print(f"[DEDE] Retention : {removed} audit(s) purges.")
            except Exception as exc:  # noqa: BLE001
                print(f"[DEDE] Retention ignoree: {exc}")
            await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            break
        except Exception as exc:  # noqa: BLE001
            print(f"[DEDE] Scheduler erreur: {exc}")
            await asyncio.sleep(interval_seconds)
