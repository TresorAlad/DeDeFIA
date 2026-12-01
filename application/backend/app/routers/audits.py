from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.auth import get_audit_from_ci_token, get_current_user, get_current_user_id, get_platform_from_ci_token
from app.config import get_settings
from app.db import get_db, get_db_ro
from app.models import Audit, Platform, ScanResult, Score, User
from app.privileges import user_can_bypass_ownership
from app.progress import mark_cancelled
from app.queue import cancel_queued_audit
from app.schemas import AuditOut, CiAuditOut, CiAuditRequest, CiAuditStatusOut, StartAuditRequest
from app.services.audit_launcher import create_and_enqueue_audit, ensure_platform_ready_for_audit
from app.services.ci_gate import evaluate_ci_audit
from app.services.workspace_access import get_platform_for_user, platform_access_filter
from app.workspace_roles import PERMISSION_LAUNCH_AUDIT, PERMISSION_VIEW_REPORTS

router = APIRouter(prefix="/audits", tags=["audits"])
settings = get_settings()


@router.get("", response_model=list[AuditOut])
async def list_audits(
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(joinedload(Audit.score))
        .where(platform_access_filter(user_id))
        .order_by(Audit.id.desc())
    )
    audits = result.unique().scalars().all()
    out = []
    for audit in audits:
        out.append(
            AuditOut(
                id=audit.id,
                platform_id=audit.platform_id,
                status=audit.status,
                engine=audit.engine or "scanners",
                score=audit.score.global_score if audit.score else None,
                risk_level=audit.score.risk_level if audit.score else None,
                created_at=audit.created_at,
            )
        )
    return out


@router.post("/platform/{platform_id}", response_model=AuditOut, status_code=status.HTTP_201_CREATED)
async def start_audit(
    platform_id: int,
    payload: StartAuditRequest = StartAuditRequest(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Accepte { "engine": "scanners"|"agents", "scan_profile": "standard" } depuis le front.
    engine = (payload.engine or "scanners").strip().lower()
    scan_profile = (payload.scan_profile or "standard").strip().lower()
    if scan_profile not in {"quick", "standard", "deep"}:
        scan_profile = "standard"
    if engine not in settings.audit_engines_list:
        raise HTTPException(
            status_code=400,
            detail=f"Moteur d'audit inconnu « {engine} ». Valeurs possibles : {', '.join(settings.audit_engines_list)}.",
        )

    platform = await get_platform_for_user(
        db, user.id, platform_id, PERMISSION_LAUNCH_AUDIT
    )

    await ensure_platform_ready_for_audit(db, platform, user=user)
    audit = await create_and_enqueue_audit(
        db,
        platform,
        engine=engine,
        trigger="manual",
        scan_profile=scan_profile,
    )

    return AuditOut(
        id=audit.id,
        platform_id=audit.platform_id,
        status=audit.status,
        engine=engine,
        score=None,
        risk_level=None,
        created_at=audit.created_at,
    )


@router.post("/ci/{platform_id}", response_model=CiAuditOut, status_code=status.HTTP_201_CREATED)
async def start_ci_audit(
    platform_id: int,
    payload: CiAuditRequest = CiAuditRequest(),
    db: AsyncSession = Depends(get_db),
    platform: Platform = Depends(get_platform_from_ci_token),
):
    if platform.id != platform_id:
        raise HTTPException(status_code=404, detail="Plateforme introuvable")

    engine = (payload.engine or "scanners").strip().lower()
    if engine not in settings.audit_engines_list:
        raise HTTPException(status_code=400, detail=f"Moteur d'audit inconnu « {engine} ».")

    await ensure_platform_ready_for_audit(db, platform, allow_bypass=True)
    audit = await create_and_enqueue_audit(
        db,
        platform,
        engine=engine,
        trigger="ci",
    )

    return CiAuditOut(
        audit_id=audit.id,
        platform_id=platform.id,
        status=audit.status,
        engine=engine,
    )


@router.get("/ci/{audit_id}", response_model=CiAuditStatusOut)
async def get_ci_audit_status(
    audit_id: int,
    min_score: int | None = None,
    block_critical: bool | None = None,
    audit_platform: tuple[Audit, Platform] = Depends(get_audit_from_ci_token),
):
    audit, platform = audit_platform
    if audit.id != audit_id:
        raise HTTPException(status_code=404, detail="Audit introuvable")

    gate = evaluate_ci_audit(
        audit,
        platform,
        min_score=min_score,
        block_critical=block_critical,
    )
    frontend = settings.frontend_base_url.rstrip("/")
    report_url = f"{frontend}/reports/{audit.id}" if audit.status == "completed" else None

    return CiAuditStatusOut(
        audit_id=audit.id,
        platform_id=platform.id,
        status=audit.status,
        score=audit.score.global_score if audit.score else None,
        risk_level=audit.score.risk_level if audit.score else None,
        passed=gate["passed"],
        pending=gate["pending"],
        critical_count=gate["critical_count"],
        reasons=gate["reasons"],
        report_url=report_url,
    )


@router.post("/{audit_id}/cancel", response_model=AuditOut)
async def cancel_audit(
    audit_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(joinedload(Audit.score))
        .where(Audit.id == audit_id, platform_access_filter(user_id))
    )
    audit = result.unique().scalar_one_or_none()
    if audit is None:
        raise HTTPException(status_code=404, detail="Audit introuvable")

    if audit.status not in {"queued", "running"}:
        raise HTTPException(
            status_code=400,
            detail="Seuls les audits en file ou en cours peuvent être annulés.",
        )

    audit.status = "cancelled"
    audit.finished_at = datetime.now(timezone.utc)
    audit.error_message = "Annulé par l'utilisateur"
    audit.progress_json = mark_cancelled(audit.progress_json, engine=audit.engine or "scanners")
    await db.commit()
    await db.refresh(audit)

    cancel_queued_audit(audit.id)
    try:
        if (audit.engine or "scanners") == "agents":
            from app.clients.dede_agent_client import get_dede_agent_client

            if audit.agent_run_name:
                get_dede_agent_client().cancel_audit(audit.agent_run_name)
        else:
            from app.clients.engine_client import get_engine_client

            get_engine_client().cancel_scan(audit.id)
    except Exception as exc:  # noqa: BLE001
        # L'audit est déjà annulé en base : le worker s'arrêtera au prochain contrôle.
        print(f"[DEDE] Annulation partielle (audit {audit.id}): {exc}")

    return AuditOut(
        id=audit.id,
        platform_id=audit.platform_id,
        status=audit.status,
        engine=audit.engine or "scanners",
        score=audit.score.global_score if audit.score else None,
        risk_level=audit.score.risk_level if audit.score else None,
        created_at=audit.created_at,
    )


async def _cancel_running_audit(audit: Audit) -> None:
    if audit.status not in {"queued", "running"}:
        return

    audit.status = "cancelled"
    audit.finished_at = datetime.now(timezone.utc)
    audit.error_message = "Annulé par l'utilisateur"
    audit.progress_json = mark_cancelled(audit.progress_json, engine=audit.engine or "scanners")

    cancel_queued_audit(audit.id)
    try:
        if (audit.engine or "scanners") == "agents":
            from app.clients.dede_agent_client import get_dede_agent_client

            if audit.agent_run_name:
                get_dede_agent_client().cancel_audit(audit.agent_run_name)
        else:
            from app.clients.engine_client import get_engine_client

            get_engine_client().cancel_scan(audit.id)
    except Exception as exc:  # noqa: BLE001
        print(f"[DEDE] Annulation partielle (audit {audit.id}): {exc}")


@router.delete("/{audit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_audit(
    audit_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(joinedload(Audit.score), joinedload(Audit.scan_result))
        .where(Audit.id == audit_id, platform_access_filter(user_id))
    )
    audit = result.unique().scalar_one_or_none()
    if audit is None:
        raise HTTPException(status_code=404, detail="Audit introuvable")

    if audit.status in {"queued", "running"}:
        await _cancel_running_audit(audit)

    for model in (ScanResult, Score):
        rows = await db.execute(select(model).where(model.audit_id == audit.id))
        for row in rows.scalars().all():
            await db.delete(row)

    await db.delete(audit)
    await db.commit()
    return None
