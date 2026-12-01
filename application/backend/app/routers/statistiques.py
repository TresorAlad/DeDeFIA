"""Routeur des statistiques & indicateurs clés pour le tableau de bord ƉEƉE."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.auth import get_current_user_id
from app.db import get_db_ro
from app.services.workspace_access import platform_access_filter
from app.models import Audit, Platform, ScanResult, Score
from app.schemas import DashboardStatsOut, HistoriqueStatsOut, PointHistorique

router = APIRouter(prefix="/statistiques", tags=["statistiques"])


@router.get("/dashboard", response_model=DashboardStatsOut)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
) -> DashboardStatsOut:
    """Retourne les métriques synthétiques du tableau de bord d'accueil."""
    # 1. Total des plateformes
    plat_count_res = await db.execute(
        select(func.count(Platform.id)).where(platform_access_filter(user_id))
    )
    total_plateformes = plat_count_res.scalar() or 0

    # 2. Audits de l'utilisateur avec score et résultats
    audits_res = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(
            joinedload(Audit.score),
            joinedload(Audit.platform),
            joinedload(Audit.scan_result),
        )
        .where(platform_access_filter(user_id))
        .order_by(Audit.id.desc())
    )
    audits = audits_res.unique().scalars().all()
    total_audits = len(audits)

    scores_list: list[float] = []
    severites = {"critique": 0, "eleve": 0, "moyen": 0, "faible": 0, "info": 0}
    categories_accum: dict[str, list[float]] = {
        "configuration": [],
        "network_exposure": [],
        "web_security": [],
        "access_control": [],
        "data_protection": [],
    }

    total_vulnerabilites = 0
    derniers: list[dict] = []

    for a in audits:
        if a.score and a.score.global_score is not None:
            scores_list.append(a.score.global_score)
            cats = a.score.categories or {}
            for cat_key in categories_accum:
                if cat_key in cats and isinstance(cats[cat_key], (int, float)):
                    categories_accum[cat_key].append(float(cats[cat_key]))

        if a.scan_result and a.scan_result.raw_json:
            raw = a.scan_result.raw_json
            # Compte des vulnérabilités dans raw_json
            for k in ("nuclei", "headers", "ssl"):
                items = raw.get(k)
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            sev = str(item.get("severity") or item.get("severite") or "info").lower()
                            if "crit" in sev:
                                severites["critique"] += 1
                            elif "high" in sev or "elev" in sev:
                                severites["eleve"] += 1
                            elif "med" in sev or "moyen" in sev:
                                severites["moyen"] += 1
                            elif "low" in sev or "faibl" in sev:
                                severites["faible"] += 1
                            else:
                                severites["info"] += 1
                            total_vulnerabilites += 1
                elif isinstance(items, dict) and items.get("findings"):
                    for item in items["findings"]:
                        if isinstance(item, dict):
                            sev = str(item.get("severity") or "info").lower()
                            if "crit" in sev:
                                severites["critique"] += 1
                            elif "high" in sev or "elev" in sev:
                                severites["eleve"] += 1
                            elif "med" in sev or "moyen" in sev:
                                severites["moyen"] += 1
                            else:
                                severites["faible"] += 1
                            total_vulnerabilites += 1
            # Audits par agents IA : vulnérabilités dans raw_json["vulnerabilities"]
            agent_vulns = raw.get("vulnerabilities")
            if isinstance(agent_vulns, list):
                for item in agent_vulns:
                    if isinstance(item, dict):
                        sev = str(item.get("severity") or item.get("severite") or "info").lower()
                        if "crit" in sev:
                            severites["critique"] += 1
                        elif "high" in sev or "elev" in sev:
                            severites["eleve"] += 1
                        elif "med" in sev or "moyen" in sev:
                            severites["moyen"] += 1
                        elif "low" in sev or "faibl" in sev:
                            severites["faible"] += 1
                        else:
                            severites["info"] += 1
                        total_vulnerabilites += 1

        if len(derniers) < 5:
            derniers.append(
                {
                    "audit_id": a.id,
                    "platform_id": a.platform_id,
                    "platform_name": a.platform.name if a.platform else "Plateforme",
                    "domain": a.platform.domain if a.platform else "",
                    "status": a.status,
                    "score": a.score.global_score if a.score else None,
                    "risk_level": a.score.risk_level if a.score else None,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
            )

    score_moyen = round(sum(scores_list) / len(scores_list), 1) if scores_list else 0.0

    repartition_categories = {
        cat_k: round(sum(vals) / len(vals), 1) if vals else 0.0
        for cat_k, vals in categories_accum.items()
    }

    return DashboardStatsOut(
        score_moyen=score_moyen,
        total_plateformes=total_plateformes,
        total_audits=total_audits,
        total_vulnerabilites=total_vulnerabilites,
        repartition_severite=severites,
        repartition_categories=repartition_categories,
        derniers_audits=derniers,
    )


@router.get("/historique", response_model=HistoriqueStatsOut)
async def get_historique_stats(
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
) -> HistoriqueStatsOut:
    """Retourne la série temporelle des scores pour tracer la courbe d'évolution."""
    res = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(joinedload(Audit.score), joinedload(Audit.platform))
        .where(platform_access_filter(user_id), Audit.status == "completed")
        .order_by(Audit.created_at.asc())
    )
    audits = res.unique().scalars().all()

    points: list[PointHistorique] = []
    for a in audits:
        if a.score and a.score.global_score is not None:
            points.append(
                PointHistorique(
                    audit_id=a.id,
                    platform_id=a.platform_id,
                    platform_name=a.platform.name if a.platform else "Plateforme",
                    score=a.score.global_score,
                    risk_level=a.score.risk_level,
                    date=a.created_at,
                )
            )

    return HistoriqueStatsOut(historique=points)
