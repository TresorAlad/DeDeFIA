"""Synchronisation du cycle de vie des findings persistants."""

from __future__ import annotations

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Audit, FindingRecord, Platform
from app.services.audit_findings import extract_findings
from app.services.finding_dedup import finding_fingerprint


async def sync_finding_records(audit_id: int) -> None:
    async with SessionLocal() as db:
        audit = await db.get(Audit, audit_id)
        if audit is None or audit.status != "completed":
            return
        platform = await db.get(Platform, audit.platform_id)
        if platform is None:
            return

        current_keys: set[str] = set()
        for finding in extract_findings(audit):
            if not isinstance(finding, dict):
                continue
            fp = finding_fingerprint(finding)
            current_keys.add(fp)
            result = await db.execute(
                select(FindingRecord).where(
                    FindingRecord.platform_id == platform.id,
                    FindingRecord.fingerprint == fp,
                )
            )
            record = result.scalar_one_or_none()
            if record is None:
                db.add(
                    FindingRecord(
                        platform_id=platform.id,
                        fingerprint=fp,
                        status="open",
                        title=str(finding.get("title") or finding.get("type") or "Finding"),
                        severity=str(finding.get("severity") or "info"),
                        source=finding.get("source"),
                        host=finding.get("host"),
                        first_seen_audit_id=audit.id,
                        last_seen_audit_id=audit.id,
                    )
                )
            else:
                record.last_seen_audit_id = audit.id
                record.severity = str(finding.get("severity") or record.severity)
                if record.status == "fixed":
                    record.status = "open"

        open_result = await db.execute(
            select(FindingRecord).where(
                FindingRecord.platform_id == platform.id,
                FindingRecord.status == "open",
            )
        )
        for record in open_result.scalars().all():
            if record.fingerprint not in current_keys:
                record.status = "fixed"

        await db.commit()
