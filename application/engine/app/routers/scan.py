"""Endpoints de scan asynchrone et validation d'hôte."""

from __future__ import annotations

import threading
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from app.auth import require_service_token
from app.jobs import (
    ScanCancelled,
    assert_not_cancelled,
    cancel_job_by_audit,
    create_job,
    get_job,
    update_job,
)
from app.schemas import (
    ScanAccepted,
    ScanCreate,
    ScanStatus,
    ScoreRequest,
    ValidateHostRequest,
    ValidateHostResponse,
)

router = APIRouter(prefix="/v1", tags=["scan"])


def _run_scan_job(job_id: str, domain: str, url: str, scan_profile: str = "standard") -> None:
    """Execute l'orchestrateur dans un thread dedie."""
    from scanners.orchestrator import run_all

    def on_progress(step: str, detail: str | None = None) -> None:
        assert_not_cancelled(job_id)
        update_job(
            job_id,
            status="running",
            progress_step=step,
            progress_detail=detail,
        )

    try:
        assert_not_cancelled(job_id)
        update_job(job_id, status="running", progress_step="surface", progress_detail="Demarrage")
        raw = run_all(
            domain=domain,
            url=url,
            on_progress=on_progress,
            scan_profile=scan_profile,
        )
        assert_not_cancelled(job_id)
        update_job(
            job_id,
            status="completed",
            progress_step="done",
            progress_detail="Scan terminé",
            raw_json=raw,
            error=None,
        )
    except ScanCancelled:
        update_job(
            job_id,
            status="cancelled",
            progress_detail="Scan annulé par l'utilisateur",
            error="cancelled",
        )
    except Exception as exc:  # noqa: BLE001
        job = get_job(job_id)
        if job and job.get("status") == "cancelled":
            return
        update_job(
            job_id,
            status="failed",
            progress_detail=str(exc)[:500],
            error=str(exc),
        )


@router.post(
    "/scans",
    response_model=ScanAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_service_token)],
)
async def start_scan(payload: ScanCreate) -> ScanAccepted:
    job_id = create_job(payload.audit_id, payload.domain, payload.url)
    thread = threading.Thread(
        target=_run_scan_job,
        args=(job_id, payload.domain.strip(), payload.url.strip(), payload.scan_profile),
        name=f"dede-scan-{job_id[:8]}",
        daemon=True,
    )
    thread.start()
    return ScanAccepted(job_id=job_id, status="accepted")


@router.get(
    "/scans/{job_id}",
    response_model=ScanStatus,
    dependencies=[Depends(require_service_token)],
)
async def get_scan_status(job_id: str) -> ScanStatus:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job de scan introuvable")
    return ScanStatus(
        job_id=job.get("job_id") or job_id,
        audit_id=job.get("audit_id"),
        status=str(job.get("status") or "unknown"),
        progress_step=job.get("progress_step"),
        progress_detail=job.get("progress_detail"),
        raw_json=job.get("raw_json") if isinstance(job.get("raw_json"), dict) else None,
        error=job.get("error"),
    )


@router.post(
    "/scans/by-audit/{audit_id}/cancel",
    dependencies=[Depends(require_service_token)],
)
async def cancel_scan(audit_id: int) -> dict[str, Any]:
    job = cancel_job_by_audit(audit_id)
    if job is None:
        return {"cancelled": False, "reason": "Aucun scan actif pour cet audit"}
    return {
        "cancelled": True,
        "job_id": job.get("job_id"),
        "status": job.get("status"),
    }


@router.post(
    "/score",
    dependencies=[Depends(require_service_token)],
)
async def score_scan(payload: ScoreRequest) -> dict[str, Any]:
    from scanners.scoring import compute_score

    return await run_in_threadpool(compute_score, payload.scan_json)


@router.post(
    "/validate-host",
    response_model=ValidateHostResponse,
    dependencies=[Depends(require_service_token)],
)
async def validate_host(payload: ValidateHostRequest) -> ValidateHostResponse:
    from scanners.ssrf_guard import UnresolvableTargetError, UnsafeTargetError, assert_public_host

    hostname = (payload.hostname or "").strip()
    if not hostname:
        return ValidateHostResponse(safe=False, reason="Nom d'hôte vide")

    try:
        await run_in_threadpool(assert_public_host, hostname)
        return ValidateHostResponse(safe=True, reason=None)
    except UnresolvableTargetError as exc:
        # Domaine irrésoluble : pas forcément dangereux (DNS temporaire).
        return ValidateHostResponse(safe=True, reason=str(exc))
    except UnsafeTargetError as exc:
        return ValidateHostResponse(safe=False, reason=str(exc))
