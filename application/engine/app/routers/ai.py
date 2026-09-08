"""Endpoints IA (analyse Mistral + chatbot)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.auth import require_service_token
from app.schemas import AnalyzeRequest, ChatRequest, ChatResponse

router = APIRouter(prefix="/v1", tags=["ai"])


@router.post(
    "/analyze",
    dependencies=[Depends(require_service_token)],
)
async def analyze_scan(payload: AnalyzeRequest) -> dict[str, Any]:
    from ai.report_analyzer import analyze

    try:
        return await run_in_threadpool(analyze, payload.scan_json)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Analyse indisponible : {exc}") from exc


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(require_service_token)],
)
async def chat_about_report(payload: ChatRequest) -> ChatResponse:
    from ai.chatbot import ask_about_report

    try:
        answer = await run_in_threadpool(
            ask_about_report,
            payload.question,
            payload.report_context,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=503,
            detail=f"Assistant indisponible pour le moment : {exc}",
        ) from exc
    return ChatResponse(answer=answer)
