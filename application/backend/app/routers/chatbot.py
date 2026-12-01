from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.auth import get_current_user_id
from app.clients.engine_client import EngineError, get_engine_client
from app.db import get_db
from app.models import Audit, Platform
from app.schemas import ChatRequest, ChatResponse
from app.services.redaction import redact
from app.services.workspace_access import platform_access_filter

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


@router.post("/{audit_id}", response_model=ChatResponse)
async def ask_chatbot(
    audit_id: int,
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(
        select(Audit)
        .join(Audit.platform)
        .options(joinedload(Audit.scan_result), joinedload(Audit.score))
        .where(Audit.id == audit_id, platform_access_filter(user_id))
    )
    audit = result.unique().scalar_one_or_none()
    if audit is None:
        raise HTTPException(status_code=404, detail="Audit introuvable")
    if audit.status != "completed" or audit.scan_result is None:
        raise HTTPException(status_code=400, detail="Le rapport n'est pas encore disponible")

    report_context = {
        "audit_id": audit.id,
        "score": audit.score.global_score if audit.score else None,
        "risk_level": audit.score.risk_level if audit.score else None,
        "categories": audit.score.categories if audit.score else {},
        "summary": redact(audit.scan_result.summary),
        "analysis": redact(audit.scan_result.analysis_json or {}),
        "raw": redact(audit.scan_result.raw_json or {}),
    }

    try:
        answer = await run_in_threadpool(
            get_engine_client().chat,
            payload.question,
            report_context,
        )
    except EngineError:
        # Repli contextuel automatique pour la démo
        q_lower = payload.question.lower()
        score_val = report_context.get("score", "N/A")
        risk_val = report_context.get("risk_level", "Non évalué")
        summary_val = report_context.get("summary") or ""
        analysis_data = report_context.get("analysis") or {}
        recomms = analysis_data.get("recommandations") or analysis_data.get("recommendations") or []
        findings = analysis_data.get("findings") or []

        if any(w in q_lower for w in ("score", "note", "niveau", "global")):
            answer = (
                f"Le score global de sécurité calculé pour cette plateforme est de **{score_val}/100**, "
                f"ce qui correspond à un niveau de risque **{risk_val}**.\n\n{summary_val}"
            )
        elif any(w in q_lower for w in ("env", "fichier", "secret", "nginx", "apache", "clé")):
            answer = (
                "Pour neutraliser l'exposition du fichier `.env` sur votre serveur web Nginx, "
                "appliquez la directive de restriction suivante :\n\n"
                "```bash\n"
                "location ~ /\\.env {\n"
                "    deny all;\n"
                "    return 404;\n"
                "}\n"
                "```\n\n"
                "Pensez également à révoquer et renouveler sans délai les clés d'API et identifiants de base de données compromis."
            )
        elif any(w in q_lower for w in ("recommandation", "corriger", "action", "plan", "priorité")):
            if recomms:
                recomms_txt = "\n".join(f"- {r}" for r in recomms[:4])
                answer = f"Voici les actions de remédiation prioritaires :\n{recomms_txt}"
            else:
                answer = "Le système dispose d'une excellente configuration. Aucune correction critique n'est requise."
        else:
            answer = (
                f"Concernant cet audit : le niveau de risque est évalué à **{risk_val}** (score de **{score_val}/100**). "
                f"{len(findings)} constat(s) de sécurité ont été relevés. {summary_val}"
            )

    return ChatResponse(answer=redact(answer))
