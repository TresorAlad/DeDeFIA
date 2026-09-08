"""Purge automatique des audits expires."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Audit, ScanResult, Score

settings = get_settings()


async def purge_expired_audits() -> int:
    days = getattr(settings, "retention_days", 365)
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    removed = 0
    async with SessionLocal() as db:
        result = await db.execute(
            select(Audit.id).where(
                Audit.finished_at.is_not(None),
                Audit.finished_at < cutoff,
            )
        )
        audit_ids = [row[0] for row in result.all()]
        if not audit_ids:
            return 0
        await db.execute(delete(Score).where(Score.audit_id.in_(audit_ids)))
        await db.execute(delete(ScanResult).where(ScanResult.audit_id.in_(audit_ids)))
        await db.execute(delete(Audit).where(Audit.id.in_(audit_ids)))
        await db.commit()
        removed = len(audit_ids)
    return removed
