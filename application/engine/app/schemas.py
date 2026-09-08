"""Schémas Pydantic de l'API engine."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ScanCreate(BaseModel):
    audit_id: int
    domain: str
    url: str
    scan_profile: str = "standard"


class ScanAccepted(BaseModel):
    job_id: str
    status: str = "accepted"


class ScanStatus(BaseModel):
    job_id: str
    audit_id: int | None = None
    status: str
    progress_step: str | None = None
    progress_detail: str | None = None
    raw_json: dict[str, Any] | None = None
    error: str | None = None


class ScoreRequest(BaseModel):
    scan_json: dict[str, Any]


class AnalyzeRequest(BaseModel):
    scan_json: dict[str, Any]


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    report_context: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    answer: str


class ValidateHostRequest(BaseModel):
    hostname: str


class ValidateHostResponse(BaseModel):
    safe: bool
    reason: str | None = None
