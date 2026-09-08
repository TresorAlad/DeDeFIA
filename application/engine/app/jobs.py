"""Persistance Redis des jobs de scan (statut, progression, résultat)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from redis import Redis

from app.config import get_settings

KEY_PREFIX = "dede:engine:scan:"
AUDIT_INDEX_PREFIX = "dede:engine:audit:"


class ScanCancelled(Exception):
    """Le scan a été annulé par l'utilisateur."""


def _redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def _key(job_id: str) -> str:
    return f"{KEY_PREFIX}{job_id}"


def _audit_key(audit_id: int) -> str:
    return f"{AUDIT_INDEX_PREFIX}{audit_id}"


def create_job(audit_id: int, domain: str, url: str) -> str:
    job_id = str(uuid.uuid4())
    payload = {
        "job_id": job_id,
        "audit_id": audit_id,
        "domain": domain,
        "url": url,
        "status": "queued",
        "progress_step": None,
        "progress_detail": None,
        "raw_json": None,
        "error": None,
    }
    save_job(job_id, payload)
    ttl = get_settings().scan_job_ttl_seconds
    _redis().set(_audit_key(audit_id), job_id, ex=ttl)
    return job_id


def save_job(job_id: str, payload: dict[str, Any]) -> None:
    ttl = get_settings().scan_job_ttl_seconds
    client = _redis()
    client.set(_key(job_id), json.dumps(payload, default=str), ex=ttl)


def get_job(job_id: str) -> dict[str, Any] | None:
    raw = _redis().get(_key(job_id))
    if not raw:
        return None
    data = json.loads(raw)
    return data if isinstance(data, dict) else None


def get_job_id_for_audit(audit_id: int) -> str | None:
    value = _redis().get(_audit_key(audit_id))
    return str(value) if value else None


def update_job(job_id: str, **fields: Any) -> dict[str, Any] | None:
    job = get_job(job_id)
    if job is None:
        return None
    # Une annulation gagne toujours sur une mise à jour de progression.
    if job.get("status") == "cancelled" and fields.get("status") not in {None, "cancelled"}:
        fields = {key: value for key, value in fields.items() if key != "status"}
        if not fields:
            return job
    job.update(fields)
    save_job(job_id, job)
    return job


def cancel_job_by_audit(audit_id: int) -> dict[str, Any] | None:
    """Marque le job engine comme annulé. Retourne None s'il n'existe pas."""
    job_id = get_job_id_for_audit(audit_id)
    if not job_id:
        return None
    job = get_job(job_id)
    if job is None:
        return None
    if job.get("status") in {"completed", "failed", "cancelled"}:
        return job
    return update_job(
        job_id,
        status="cancelled",
        progress_detail="Scan annulé par l'utilisateur",
        error="cancelled",
    )


def assert_not_cancelled(job_id: str) -> None:
    job = get_job(job_id)
    if job and job.get("status") == "cancelled":
        raise ScanCancelled("Scan annulé")
