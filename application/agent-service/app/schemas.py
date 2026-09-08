"""Schémas Pydantic de l'API agent-service."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AgentAuditCreate(BaseModel):
    audit_id: int | None = None
    target: str = Field(min_length=1, max_length=500)
    scan_mode: str = "standard"  # quick | standard | deep
    auth_token: str = ""
    run_name: str | None = None  # nom du dossier de run (sinon généré)


class AgentAuditAccepted(BaseModel):
    run_name: str
    pid: int | None = None
    status: str = "launched"


class AgentRunStatus(BaseModel):
    run_name: str
    status: str
    finished: bool
    start_time: str | None = None
    end_time: str | None = None
    target: str | None = None
    scan_mode: str | None = None
    error: str | None = None
    run: dict[str, Any] = {}


class TranscriptOut(BaseModel):
    agents: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
