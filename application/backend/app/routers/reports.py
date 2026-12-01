import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.auth import get_current_user_id
from app.clients.engine_client import EngineError, get_engine_client
from app.config import get_settings
from app.db import get_db, get_db_ro
from app.models import Audit, Platform
from app.schemas import (
    AuditDiffOut,
    ComplianceOut,
    CorrectionTrackingUpdate,
    PolicyOut,
    PublicBadgeOut,
    ReportOut,
    ShareResponse,
)
from app.services.audit_diff import compute_audit_diff
from app.services.compliance_mapper import compute_compliance
from app.services.correction_tracking import normalize_tracking, upsert_tracking_item
from app.services.pdf_report import build_report_pdf
from app.services.policy_generator import generate_pssi_markdown
from app.services.public_badge import build_badge_svg
from app.services.redaction import redact
from app.services.workspace_access import platform_access_filter
from ai.report_analyzer import coerce_analysis_result

router = APIRouter(prefix="/reports", tags=["reports"])
settings = get_settings()


def _audit_pdf_filename(audit_id: int) -> str:
    return f"\u0189e\u0189eFIA-rapport-AUD-{audit_id:04d}.pdf"


def _audit_pdf_content_disposition(audit_id: int) -> str:
    utf_name = _audit_pdf_filename(audit_id)
    ascii_name = f"DedeFIA-rapport-AUD-{audit_id:04d}.pdf"
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(utf_name)}"


async def _load_audit(audit_id: int, db: AsyncSession, user_id: int) -> Audit:
    result = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(
            joinedload(Audit.scan_result),
            joinedload(Audit.score),
            joinedload(Audit.platform),
        )
        .where(Audit.id == audit_id, platform_access_filter(user_id))
    )
    audit = result.unique().scalar_one_or_none()
    if audit is None:
        raise HTTPException(status_code=404, detail="Rapport introuvable")
    return audit


def _share_urls(public_token: str) -> dict[str, str]:
    frontend = settings.frontend_base_url.rstrip("/")
    api_base = settings.resolved_api_public_url
    public_url = f"{frontend}/public/reports/{public_token}"
    badge_url = f"{frontend}/public/badge/{public_token}"
    badge_svg_url = f"{api_base}/reports/public/{public_token}/badge.svg"
    embed_html = (
        f'<a href="{public_url}" target="_blank" rel="noopener noreferrer">'
        f'<img src="{badge_svg_url}" alt="Audité par ƉeƉeFIA" width="280" height="72" />'
        f"</a>"
    )
    return {
        "public_url": public_url,
        "badge_url": badge_url,
        "badge_svg_url": badge_svg_url,
        "embed_html": embed_html,
    }


async def _load_public_audit(token: str, db: AsyncSession) -> Audit:
    result = await db.execute(
        select(Audit)
        .options(
            joinedload(Audit.scan_result),
            joinedload(Audit.score),
            joinedload(Audit.platform),
        )
        .where(Audit.public_token == token)
    )
    audit = result.unique().scalar_one_or_none()
    if audit is None or audit.status != "completed":
        raise HTTPException(status_code=404, detail="Rapport public introuvable ou non disponible")
    return audit


def _build_report_payload(audit: Audit) -> dict:
    analysis = (audit.scan_result.analysis_json if audit.scan_result else None) or {}
    if analysis:
        analysis = coerce_analysis_result(analysis)
    raw = (audit.scan_result.raw_json if audit.scan_result else None) or {}
    engine = audit.engine or "scanners"
    agent_graph = None

    if engine == "agents":
        # Graphe d'orchestration : snapshot stocké en fin de run, sinon lecture live.
        agent_graph = audit.agent_graph
        if agent_graph is None and audit.agent_run_name:
            try:
                from app.clients.dede_agent_client import get_dede_agent_client

                live = get_dede_agent_client().get_transcript(audit.agent_run_name)
                if live.get("agents"):
                    agent_graph = live
            except Exception:
                agent_graph = None

    findings = list(analysis.get("findings") or [])
    if not findings:
        for key in ("nuclei", "headers", "ssl"):
            value = raw.get(key)
            if isinstance(value, list):
                findings.extend(value)
            elif isinstance(value, dict) and value.get("findings"):
                findings.extend(value["findings"])
        findings.extend(raw.get("open_ports") or [])

    from app.services.finding_confidence import enrich_findings_with_confidence
    from app.services.finding_dedup import deduplicate_findings

    open_ports = raw.get("open_ports") or []
    findings = enrich_findings_with_confidence(deduplicate_findings(findings), open_ports=open_ports)

    data_residency = None
    if audit.platform and audit.platform.domain and engine != "agents":
        try:
            from app.services.data_residency import evaluate_residency

            data_residency = evaluate_residency(
                audit.platform.domain,
                audit.platform.data_residency_zone,
            )
        except Exception:
            data_residency = None

    coverage = None
    note = None
    # Score coverage/note : uniquement pertinent pour le moteur scanners.
    if raw and engine != "agents":
        try:
            score_data = get_engine_client().score(raw)
            coverage = score_data.get("coverage")
            note = score_data.get("note")
        except Exception:
            coverage = None
            note = None

    return {
        "audit_id": audit.id,
        "status": audit.status,
        "engine": engine,
        "agent_graph": agent_graph,
        "agent_run_name": audit.agent_run_name,
        "target": audit.platform.domain if audit.platform else None,
        "public_token": audit.public_token,
        "score": audit.score.global_score if audit.score else None,
        "risk_level": audit.score.risk_level if audit.score else None,
        "categories": audit.score.categories if audit.score else {},
        "coverage": coverage,
        "note": note,
        "summary": redact(audit.scan_result.summary if audit.scan_result else None),
        "findings": redact(findings),
        "recommendations": redact(
            analysis.get("recommandations") or analysis.get("recommendations") or []
        ),
        "plan_correction": redact(analysis.get("plan_correction") or []),
        "surface_hosts": raw.get("surface_hosts") or [],
        "open_ports": raw.get("open_ports") or [],
        "web_targets": raw.get("web_targets") or [],
        "data_residency": data_residency,
        "scan_profile": getattr(audit, "scan_profile", None) or raw.get("scan_profile"),
        "progress": audit.progress_json or [],
        "created_at": audit.created_at,
        "started_at": audit.started_at,
        "finished_at": audit.finished_at,
        "correction_tracking": normalize_tracking(
            audit.scan_result.correction_tracking_json if audit.scan_result else None
        ),
    }


@router.get("/public/{token}/badge", response_model=PublicBadgeOut)
async def get_public_badge_meta(token: str, db: AsyncSession = Depends(get_db_ro)):
    audit = await _load_public_audit(token, db)
    urls = _share_urls(token)
    return PublicBadgeOut(
        score=audit.score.global_score if audit.score else None,
        risk_level=audit.score.risk_level if audit.score else None,
        target=audit.platform.domain if audit.platform else None,
        audit_id=audit.id,
        finished_at=audit.finished_at,
        public_url=urls["public_url"],
        badge_svg_url=urls["badge_svg_url"],
    )


@router.get("/public/{token}/badge.svg")
async def get_public_badge_svg(token: str, db: AsyncSession = Depends(get_db_ro)):
    audit = await _load_public_audit(token, db)
    svg = build_badge_svg(
        audit.score.global_score if audit.score else None,
        audit.score.risk_level if audit.score else None,
    )
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/public/{token}", response_model=ReportOut)
async def get_public_report(
    token: str,
    db: AsyncSession = Depends(get_db_ro),
):
    """Consultation publique d'un rapport partagé via lien sécurisé (lecture seule)."""
    audit = await _load_public_audit(token, db)
    payload = await run_in_threadpool(_build_report_payload, audit)
    return ReportOut(**payload)


@router.get("/{audit_id}", response_model=ReportOut)
async def get_report(
    audit_id: int,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    audit = await _load_audit(audit_id, db, user_id)
    payload = await run_in_threadpool(_build_report_payload, audit)
    return ReportOut(**payload)


@router.get("/{audit_id}/diff", response_model=AuditDiffOut)
async def get_report_diff(
    audit_id: int,
    previous_id: int | None = None,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    """Compare l'audit courant avec un audit précédent sur la même plateforme."""
    current = await _load_audit(audit_id, db, user_id)
    if current.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="La comparaison n'est disponible que pour un audit terminé.",
        )

    comparable_result = await db.execute(
        select(Audit)
        .options(joinedload(Audit.score))
        .join(Audit.platform)
        .where(
            platform_access_filter(user_id),
            Audit.platform_id == current.platform_id,
            Audit.status == "completed",
        )
        .order_by(Audit.id.desc())
    )
    comparable_audits = [
        {
            "id": row.id,
            "score": row.score.global_score if row.score else None,
            "created_at": row.created_at,
        }
        for row in comparable_result.unique().scalars().all()
    ]

    previous: Audit | None = None
    if previous_id is not None:
        if previous_id == current.id:
            raise HTTPException(status_code=400, detail="Choisissez un audit différent.")
        prev_result = await db.execute(
            select(Audit)
            .join(Audit.platform)
            .options(joinedload(Audit.score), joinedload(Audit.scan_result))
            .where(
                Audit.id == previous_id,
                Audit.platform_id == current.platform_id,
                Audit.status == "completed",
                platform_access_filter(user_id),
            )
        )
        previous = prev_result.unique().scalar_one_or_none()
        if previous is None:
            raise HTTPException(status_code=404, detail="Audit de comparaison introuvable.")
    else:
        prev_result = await db.execute(
            select(Audit)
            .options(joinedload(Audit.score), joinedload(Audit.scan_result))
            .where(
                Audit.platform_id == current.platform_id,
                Audit.status == "completed",
                Audit.id < current.id,
            )
            .order_by(Audit.id.desc())
            .limit(1)
        )
        previous = prev_result.unique().scalar_one_or_none()

    payload = compute_audit_diff(current, previous)
    payload["comparable_audits"] = comparable_audits
    return AuditDiffOut(**payload)


@router.patch("/{audit_id}/tracking", response_model=ReportOut)
async def update_correction_tracking(
    audit_id: int,
    payload: CorrectionTrackingUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    audit = await _load_audit(audit_id, db, user_id)
    if audit.status != "completed" or audit.scan_result is None:
        raise HTTPException(
            status_code=400,
            detail="Le suivi des corrections n'est disponible que sur un rapport terminé.",
        )

    audit.scan_result.correction_tracking_json = upsert_tracking_item(
        audit.scan_result.correction_tracking_json,
        payload.kind,
        payload.index,
        payload.status,
        payload.assignee,
    )
    await db.commit()
    await db.refresh(audit)
    report_payload = await run_in_threadpool(_build_report_payload, audit)
    return ReportOut(**report_payload)


@router.post("/{audit_id}/share", response_model=ShareResponse)
async def share_report(
    audit_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """Génère un lien public de partage en lecture seule pour le jury ou la direction."""
    audit = await _load_audit(audit_id, db, user_id)
    if audit.status != "completed":
        raise HTTPException(status_code=400, detail="Seul un audit terminé peut être partagé")

    if not audit.public_token:
        audit.public_token = secrets.token_urlsafe(20)
        await db.commit()
        await db.refresh(audit)

    urls = _share_urls(audit.public_token)
    return ShareResponse(
        audit_id=audit.id,
        public_token=audit.public_token,
        **urls,
    )


@router.get("/{audit_id}/policy", response_model=PolicyOut)
@router.get("/{audit_id}/politique", response_model=PolicyOut)
async def get_report_policy(
    audit_id: int,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    """Génère la Politique de Sécurité des Systèmes d'Information (PSSI) en Markdown."""
    audit = await _load_audit(audit_id, db, user_id)
    if audit.status != "completed" or audit.scan_result is None:
        raise HTTPException(status_code=400, detail="L'audit doit être terminé pour générer la politique")

    payload = await run_in_threadpool(_build_report_payload, audit)
    score_val = audit.score.global_score if audit.score else 50.0
    findings = payload.get("findings") or []

    pssi_md = generate_pssi_markdown(
        platform_name=audit.platform.name,
        domain=audit.platform.domain,
        score=score_val,
        findings=findings,
    )

    return PolicyOut(
        audit_id=audit.id,
        platform_name=audit.platform.name,
        domain=audit.platform.domain,
        score=score_val,
        pssi_markdown=pssi_md,
    )


@router.get("/{audit_id}/compliance", response_model=ComplianceOut)
@router.get("/{audit_id}/conformite", response_model=ComplianceOut)
async def get_report_compliance(
    audit_id: int,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    """Cartographie CDP, RGPD et BCEAO a partir des findings de l'audit."""
    audit = await _load_audit(audit_id, db, user_id)
    if audit.status != "completed" or audit.scan_result is None:
        raise HTTPException(
            status_code=400,
            detail="L'audit doit etre termine pour evaluer la conformite",
        )

    payload = await run_in_threadpool(_build_report_payload, audit)
    findings = payload.get("findings") or []
    result = compute_compliance(findings)

    return ComplianceOut(
        audit_id=audit.id,
        platform_name=audit.platform.name,
        domain=audit.platform.domain,
        compliance_score=result["compliance_score"],
        compliance_level=result["compliance_level"],
        total_gaps=result["total_gaps"],
        frameworks=result["frameworks"],
    )


@router.post("/{audit_id}/reanalyze", response_model=ReportOut)
async def reanalyze_report(
    audit_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    """Régénère l'analyse IA à partir des données de scan déjà stockées."""
    audit = await _load_audit(audit_id, db, user_id)
    if audit.scan_result is None or not audit.scan_result.raw_json:
        raise HTTPException(status_code=400, detail="Aucune donnée de scan à ré-analyser")

    raw = audit.scan_result.raw_json or {}
    try:
        analysis = await run_in_threadpool(get_engine_client().analyze, raw)
    except EngineError as exc:
        raise HTTPException(status_code=503, detail=f"Analyse indisponible : {exc}") from exc

    analysis = coerce_analysis_result(analysis or {})
    if not analysis.get("findings") and raw.get("vulnerabilities"):
        for index, vuln in enumerate(raw.get("vulnerabilities") or []):
            if not isinstance(vuln, dict):
                continue
            analysis.setdefault("findings", []).append(
                {
                    "title": vuln.get("title") or vuln.get("name") or f"Vulnérabilité {index + 1}",
                    "severity": vuln.get("severity") or "low",
                    "description": vuln.get("description") or "",
                }
            )

    audit.scan_result.analysis_json = analysis
    audit.scan_result.summary = analysis.get("summary") or analysis.get("explications", "")
    await db.commit()
    await db.refresh(audit)
    payload = await run_in_threadpool(_build_report_payload, audit)
    return ReportOut(**payload)


@router.get("/{audit_id}/pdf")
async def get_report_pdf(
    audit_id: int,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    audit = await _load_audit(audit_id, db, user_id)
    if audit.status != "completed" or audit.scan_result is None:
        raise HTTPException(status_code=400, detail="Le rapport n'est pas encore disponible")

    payload = await run_in_threadpool(_build_report_payload, audit)
    payload["platform"] = {
        "name": audit.platform.name,
        "domain": audit.platform.domain,
        "url": audit.platform.url,
    }
    pdf_bytes = build_report_pdf(payload)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": _audit_pdf_content_disposition(audit_id),
        },
    )

