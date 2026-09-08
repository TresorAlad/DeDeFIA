"""Point d'entrée FastAPI du microservice agent-service (dede-agent multi-agents).

Le backend ƉEƉE appelle ce service pour lancer des audits par agents IA et
consommer leur graphe d'orchestration, transcript, vulnérabilités et rapport.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel

from app.auth import require_service_token
from app.runner import (
    cancel_audit,
    get_export,
    get_report,
    get_run_status,
    get_transcript,
    get_vulnerabilities,
    launch_audit,
    list_runs,
)
from app.schemas import (
    AgentAuditAccepted,
    AgentAuditCreate,
    AgentRunStatus,
    TranscriptOut,
)

app = FastAPI(
    title="ƉEƉE Agent-service",
    description="Microservice dede-agent : audit multi-agents IA et graphe d'orchestration",
    version="1.0.0",
)

router = APIRouter(prefix="/v1", tags=["agent"])


@router.post(
    "/audits",
    response_model=AgentAuditAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_service_token)],
)
async def start_audit(payload: AgentAuditCreate) -> AgentAuditAccepted:
    try:
        run_name, pid = launch_audit(
            target=payload.target.strip(),
            scan_mode=payload.scan_mode.strip() or "standard",
            auth_token=payload.auth_token or "",
            run_name=payload.run_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return AgentAuditAccepted(run_name=run_name, pid=pid)


@router.get(
    "/audits",
    dependencies=[Depends(require_service_token)],
)
async def get_audits() -> dict:
    return {"runs": list_runs()}


@router.get(
    "/audits/{run_name}",
    response_model=AgentRunStatus,
    dependencies=[Depends(require_service_token)],
)
async def get_audit(run_name: str) -> AgentRunStatus:
    status_data = get_run_status(run_name)
    if status_data is None:
        raise HTTPException(status_code=404, detail="Run introuvable")
    return AgentRunStatus(
        run_name=status_data["run_name"],
        status=str(status_data["status"] or "unknown"),
        finished=bool(status_data["finished"]),
        start_time=status_data["start_time"],
        end_time=status_data["end_time"],
        target=status_data["target"],
        scan_mode=status_data["scan_mode"],
        error=status_data["error"],
        run=status_data["run"],
    )


@router.get(
    "/audits/{run_name}/transcript",
    response_model=TranscriptOut,
    dependencies=[Depends(require_service_token)],
)
async def get_audit_transcript(run_name: str) -> TranscriptOut:
    data = get_transcript(run_name)
    return TranscriptOut(
        agents=data.get("agents") or [],
        events=data.get("events") or [],
    )


@router.get(
    "/audits/{run_name}/vulnerabilities",
    dependencies=[Depends(require_service_token)],
)
async def get_audit_vulnerabilities(run_name: str) -> dict:
    return {"vulnerabilities": get_vulnerabilities(run_name)}


@router.get(
    "/audits/{run_name}/report",
    dependencies=[Depends(require_service_token)],
)
async def get_audit_report(run_name: str) -> dict:
    return get_report(run_name)


@router.get(
    "/audits/{run_name}/export",
    dependencies=[Depends(require_service_token)],
)
async def get_audit_export(run_name: str) -> dict:
    """Export post-audit : ZIP (MD + vulns) ou fichiers legacy."""
    try:
        return get_export(run_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/audits/{run_name}/cancel",
    dependencies=[Depends(require_service_token)],
)
async def cancel_audit_run(run_name: str) -> dict:
    killed = cancel_audit(run_name)
    return {"run_name": run_name, "cancelled": killed}


app.include_router(router)


class HealthOut(BaseModel):
    status: str
    service: str
    agent_python: str
    workspace: str


@app.get("/health")
async def health() -> HealthOut:
    from app.config import get_settings

    settings = get_settings()
    return HealthOut(
        status="ok",
        service="dede-agent-service",
        agent_python=settings.agent_python,
        workspace=settings.workspace,
    )
