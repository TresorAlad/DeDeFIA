import secrets
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, get_current_user_id
from app.clients.engine_client import EngineError, get_engine_client
from app.config import get_settings
from app.db import get_db, get_db_ro
from app.models import Audit, Platform, ScanResult, Score, User
from app.privileges import user_can_bypass_ownership
from app.services.workspace_access import (
    get_platform_for_user,
    platform_access_filter,
    resolve_workspace_for_new_platform,
)
from app.workspace_roles import (
    PERMISSION_MANAGE_CI,
    PERMISSION_MANAGE_MONITORING,
    PERMISSION_MANAGE_PLATFORMS,
)
from app.schemas import (
    PlatformCiSettingsUpdate,
    PlatformCiTokenOut,
    PlatformCiTokenStatus,
    PlatformCreate,
    PlatformMonitoringUpdate,
    PlatformOut,
    PlatformScheduleUpdate,
    PlatformUpdate,
)

router = APIRouter(prefix="/platforms", tags=["platforms"])
settings = get_settings()

VERIFICATION_PATH = "/.well-known/dede-verification.txt"
# Beaucoup d'hébergeurs (Vercel, Netlify) redirigent l'apex vers www, ou http
# vers https. On suit ces redirections mais en revalidant l'hôte à chaque saut
# pour ne pas rouvrir de faille SSRF via une redirection vers une IP interne.
MAX_VERIFICATION_REDIRECTS = 5


def _platform_out(platform: Platform) -> PlatformOut:
    return PlatformOut(
        id=platform.id,
        name=platform.name,
        domain=platform.domain,
        url=platform.url,
        verification_status=platform.verification_status,
        verification_token=platform.verification_token,
        schedule_enabled=bool(platform.schedule_enabled),
        schedule_interval=platform.schedule_interval,
        schedule_engine=platform.schedule_engine or "scanners",
        next_scheduled_at=platform.next_scheduled_at,
        alerts_enabled=bool(platform.alerts_enabled),
        has_ci_token=bool(platform.ci_token),
        ci_min_score=platform.ci_min_score,
        ci_block_critical=bool(platform.ci_block_critical),
        baseline_audit_id=platform.baseline_audit_id,
        webhook_url=platform.webhook_url,
        alert_score_threshold=platform.alert_score_threshold,
        data_residency_zone=platform.data_residency_zone,
    )


async def _assert_host_safe(hostname: str) -> None:
    """Valide l'hôte via le microservice engine (garde SSRF)."""
    try:
        safe, reason = await run_in_threadpool(
            get_engine_client().validate_host,
            hostname,
        )
    except EngineError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Validation d'hôte indisponible : {exc}",
        ) from exc
    if not safe:
        raise HTTPException(status_code=400, detail=reason or "Cible non autorisée")


async def _fetch_verification_body(start_url: str) -> str | None:
    """Récupère le corps du fichier de preuve en suivant les redirections sûres."""
    current_url = start_url
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
            for _ in range(MAX_VERIFICATION_REDIRECTS):
                parsed = urlparse(current_url)
                if parsed.scheme not in ("http", "https"):
                    return None
                try:
                    await _assert_host_safe(parsed.hostname or "")
                except HTTPException:
                    return None

                response = await client.get(current_url)

                if response.is_redirect:
                    location = response.headers.get("Location")
                    if not location:
                        return None
                    current_url = urljoin(current_url, location)
                    continue

                if response.status_code < 400:
                    return response.text
                return None
    except httpx.HTTPError:
        return None
    return None


@router.get("", response_model=list[PlatformOut])
async def list_platforms(
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(select(Platform).where(platform_access_filter(user_id)))
    return [_platform_out(p) for p in result.scalars().all()]


@router.post("", response_model=PlatformOut, status_code=status.HTTP_201_CREATED)
async def create_platform(
    payload: PlatformCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    domain = payload.domain.lower().strip()
    await _assert_host_safe(domain)
    workspace = await resolve_workspace_for_new_platform(db, user_id)

    platform = Platform(
        owner_id=user_id,
        workspace_id=workspace.id,
        name=payload.name,
        domain=domain,
        url=payload.url.strip(),
        verification_status="pending",
        verification_token=secrets.token_urlsafe(16),
    )
    db.add(platform)
    await db.commit()
    await db.refresh(platform)
    return _platform_out(platform)


async def _get_platform(
    db: AsyncSession, platform_id: int, user_id: int, permission: str
) -> Platform:
    return await get_platform_for_user(db, user_id, platform_id, permission)


@router.patch("/{platform_id}", response_model=PlatformOut)
async def update_platform(
    platform_id: int,
    payload: PlatformUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_PLATFORMS)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Aucune modification fournie.")

    new_name = data.get("name")
    new_domain = data.get("domain")
    new_url = data.get("url")

    if new_domain is not None:
        domain = new_domain.lower().strip()
        await _assert_host_safe(domain)
        if domain != platform.domain:
            platform.domain = domain
            # Changement de domaine : la preuve de propriété n'est plus valable.
            platform.verification_status = "pending"
            platform.verification_token = secrets.token_urlsafe(16)

    if new_url is not None:
        url = new_url.strip()
        if url != platform.url:
            platform.url = url
            # Une nouvelle URL cible doit aussi être revalidée.
            if platform.verification_status == "verified":
                platform.verification_status = "pending"
                platform.verification_token = (
                    platform.verification_token or secrets.token_urlsafe(16)
                )

    if new_name is not None:
        platform.name = new_name.strip()

    await db.commit()
    await db.refresh(platform)
    return _platform_out(platform)


@router.patch("/{platform_id}/schedule", response_model=PlatformOut)
async def update_platform_schedule(
    platform_id: int,
    payload: PlatformScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_MONITORING)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Aucune modification fournie.")

    if "schedule_enabled" in data:
        platform.schedule_enabled = bool(data["schedule_enabled"])

    if "schedule_interval" in data:
        interval = data["schedule_interval"]
        if interval is not None and interval not in {"daily", "weekly", "monthly"}:
            raise HTTPException(
                status_code=400,
                detail="Frequence invalide. Valeurs possibles : daily, weekly, monthly.",
            )
        platform.schedule_interval = interval

    if "schedule_engine" in data and data["schedule_engine"] is not None:
        engine = data["schedule_engine"].strip().lower()
        if engine not in settings.audit_engines_list:
            raise HTTPException(
                status_code=400,
                detail=f"Moteur d'audit inconnu « {engine} ».",
            )
        platform.schedule_engine = engine

    if "alerts_enabled" in data:
        platform.alerts_enabled = bool(data["alerts_enabled"])

    if platform.schedule_enabled:
        if platform.verification_status != "verified":
            raise HTTPException(
                status_code=400,
                detail="La plateforme doit être vérifiée avant d'activer la planification.",
            )
        if not platform.schedule_interval:
            platform.schedule_interval = "weekly"
        if platform.next_scheduled_at is None:
            platform.next_scheduled_at = datetime.now(timezone.utc)
    else:
        platform.next_scheduled_at = None

    await db.commit()
    await db.refresh(platform)
    return _platform_out(platform)


@router.delete("/{platform_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_platform(
    platform_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_PLATFORMS)

    audits_result = await db.execute(
        select(Audit).where(Audit.platform_id == platform.id)
    )
    audits = list(audits_result.scalars().all())
    audit_ids = [a.id for a in audits]

    if audit_ids:
        for model in (ScanResult, Score):
            rows = await db.execute(select(model).where(model.audit_id.in_(audit_ids)))
            for row in rows.scalars().all():
                await db.delete(row)
        for audit in audits:
            await db.delete(audit)

    await db.delete(platform)
    await db.commit()
    return None


@router.post("/{platform_id}/verify", response_model=PlatformOut)
async def verify_platform(
    platform_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    platform = await _get_platform(db, platform_id, user.id, PERMISSION_MANAGE_PLATFORMS)

    if platform.verification_status == "verified":
        return _platform_out(platform)

    # Membres d'équipe : bypass explicite (pas de preuve fichier requise).
    if await user_can_bypass_ownership(db, user):
        platform.verification_status = "verified"
        await db.commit()
        await db.refresh(platform)
        return _platform_out(platform)

    # ALLOW_DEV_AUTO_VERIFY : uniquement en environment=development.
    if settings.auto_verify_enabled:
        platform.verification_status = "verified"
        await db.commit()
        await db.refresh(platform)
        return _platform_out(platform)

    await _assert_host_safe(platform.domain)

    body = None
    for scheme in ("https", "http"):
        body = await _fetch_verification_body(
            f"{scheme}://{platform.domain}{VERIFICATION_PATH}"
        )
        if body is not None:
            break

    if body is None or platform.verification_token not in body:
        raise HTTPException(
            status_code=400,
            detail=(
                "Preuve de propriété introuvable. Déposez un fichier accessible à "
                f"https://{platform.domain}{VERIFICATION_PATH} contenant exactement : "
                f"{platform.verification_token}"
            ),
        )

    platform.verification_status = "verified"
    await db.commit()
    await db.refresh(platform)
    return _platform_out(platform)


@router.post("/{platform_id}/ci-token", response_model=PlatformCiTokenOut)
async def create_platform_ci_token(
    platform_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_CI)
    if platform.verification_status != "verified":
        raise HTTPException(
            status_code=400,
            detail="La plateforme doit être vérifiée avant d'activer l'intégration CI.",
        )
    platform.ci_token = secrets.token_urlsafe(32)
    await db.commit()
    await db.refresh(platform)
    return PlatformCiTokenOut(
        platform_id=platform.id,
        ci_token=platform.ci_token,
        ci_min_score=platform.ci_min_score,
        ci_block_critical=bool(platform.ci_block_critical),
    )


@router.delete("/{platform_id}/ci-token", response_model=PlatformCiTokenStatus)
async def revoke_platform_ci_token(
    platform_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_CI)
    platform.ci_token = None
    await db.commit()
    await db.refresh(platform)
    return PlatformCiTokenStatus(
        platform_id=platform.id,
        has_ci_token=False,
        ci_min_score=platform.ci_min_score,
        ci_block_critical=bool(platform.ci_block_critical),
    )


@router.patch("/{platform_id}/ci-settings", response_model=PlatformOut)
async def update_platform_ci_settings(
    platform_id: int,
    payload: PlatformCiSettingsUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_CI)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Aucune modification fournie.")
    if "ci_min_score" in data and data["ci_min_score"] is not None:
        platform.ci_min_score = data["ci_min_score"]
    if "ci_block_critical" in data and data["ci_block_critical"] is not None:
        platform.ci_block_critical = bool(data["ci_block_critical"])
    await db.commit()
    await db.refresh(platform)
    return _platform_out(platform)


@router.patch("/{platform_id}/monitoring", response_model=PlatformOut)
async def update_platform_monitoring(
    platform_id: int,
    payload: PlatformMonitoringUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    platform = await _get_platform(db, platform_id, user_id, PERMISSION_MANAGE_MONITORING)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Aucune modification fournie.")
    if "baseline_audit_id" in data:
        baseline_id = data["baseline_audit_id"]
        if baseline_id is not None:
            audit = await db.get(Audit, baseline_id)
            if audit is None or audit.platform_id != platform.id:
                raise HTTPException(status_code=400, detail="Audit baseline invalide pour cette plateforme.")
        platform.baseline_audit_id = baseline_id
    if "webhook_url" in data:
        platform.webhook_url = data["webhook_url"]
    if "webhook_secret" in data:
        platform.webhook_secret = data["webhook_secret"]
    if "alert_score_threshold" in data:
        platform.alert_score_threshold = data["alert_score_threshold"]
    if "data_residency_zone" in data:
        platform.data_residency_zone = data["data_residency_zone"]
    await db.commit()
    await db.refresh(platform)
    return _platform_out(platform)
