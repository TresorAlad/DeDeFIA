"""Comparaison entre deux audits et déclenchement des alertes e-mail."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.db import SessionLocal
from app.models import Audit, Platform, User
from app.services.audit_findings import (
    CATEGORY_LABELS,
    CRITICAL_SEVERITIES,
    extract_findings,
    finding_key,
)
from app.services.drift_detector import detect_drift
from app.services.email import send_audit_alert_email


def compare_audits(current: Audit, previous: Audit | None) -> list[str]:
    reasons: list[str] = []
    if previous is None or not previous.score or not current.score:
        return reasons

    prev_score = previous.score.global_score
    cur_score = current.score.global_score
    if prev_score is not None and cur_score is not None and cur_score < prev_score:
        reasons.append(
            f"Le score de sécurité a baissé ({round(prev_score)} → {round(cur_score)}/100)."
        )

    prev_findings = extract_findings(previous)
    cur_findings = extract_findings(current)
    prev_critical = {
        finding_key(f)
        for f in prev_findings
        if str(f.get("severity") or "").lower() in CRITICAL_SEVERITIES
    }
    new_critical = [
        f
        for f in cur_findings
        if str(f.get("severity") or "").lower() in CRITICAL_SEVERITIES
        and finding_key(f) not in prev_critical
    ]
    for finding in new_critical[:5]:
        title = finding.get("title") or finding.get("type") or "Vulnérabilité critique"
        reasons.append(f"Nouvelle vulnérabilité critique : {title}.")
    if len(new_critical) > 5:
        reasons.append(f"... et {len(new_critical) - 5} autre(s) vulnérabilité(s) critique(s).")

    prev_cats = previous.score.categories or {}
    cur_cats = current.score.categories or {}
    for label in CATEGORY_LABELS:
        prev_val = prev_cats.get(label)
        cur_val = cur_cats.get(label)
        if prev_val is not None and cur_val is None:
            reasons.append(f"La categorie « {label} » n'est plus evaluee (etait {round(prev_val)} %).")

    if previous is not None:
        for signal in detect_drift(current, previous):
            reasons.append(signal.get("title") or "Signal de derive detecte.")

    return reasons


async def maybe_send_audit_alerts(audit_id: int) -> None:
    async with SessionLocal() as db:
        result = await db.execute(
            select(Audit)
            .options(
                joinedload(Audit.score),
                joinedload(Audit.scan_result),
                joinedload(Audit.platform).joinedload(Platform.owner),
            )
            .where(Audit.id == audit_id)
        )
        current = result.unique().scalar_one_or_none()
        if current is None or current.status != "completed":
            return

        platform = current.platform
        owner: User | None = platform.owner if platform else None
        if not platform or not owner:
            return
        if not platform.alerts_enabled or not owner.email_alerts_enabled:
            return

        cur_score = current.score.global_score if current.score else None
        if platform.alert_score_threshold is not None and cur_score is not None:
            if cur_score < platform.alert_score_threshold:
                reasons_threshold = [
                    f"Score sous le seuil configure ({round(cur_score)} < {platform.alert_score_threshold})."
                ]
                send_audit_alert_email(
                    to=owner.email,
                    platform_name=platform.name,
                    domain=platform.domain,
                    audit_id=current.id,
                    reasons=reasons_threshold,
                    score=cur_score,
                    previous_score=None,
                )

        prev_result = await db.execute(
            select(Audit)
            .options(joinedload(Audit.score), joinedload(Audit.scan_result))
            .where(
                Audit.platform_id == platform.id,
                Audit.status == "completed",
                Audit.id < current.id,
            )
            .order_by(Audit.id.desc())
            .limit(1)
        )
        previous = prev_result.unique().scalar_one_or_none()
        reasons = compare_audits(current, previous)
        if not reasons:
            return

        send_audit_alert_email(
            to=owner.email,
            platform_name=platform.name,
            domain=platform.domain,
            audit_id=current.id,
            reasons=reasons,
            score=current.score.global_score if current.score else None,
            previous_score=previous.score.global_score if previous and previous.score else None,
        )
