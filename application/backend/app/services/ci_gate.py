"""Évaluation des critères de passage CI/CD."""

from __future__ import annotations

from app.models import Audit, Platform
from app.services.audit_findings import CRITICAL_SEVERITIES, extract_findings


def evaluate_ci_audit(
    audit: Audit,
    platform: Platform,
    *,
    min_score: int | None = None,
    block_critical: bool | None = None,
) -> dict:
    threshold = min_score if min_score is not None else platform.ci_min_score
    block_crit = platform.ci_block_critical if block_critical is None else block_critical

    if audit.status in {"queued", "running"}:
        return {
            "passed": None,
            "pending": True,
            "critical_count": 0,
            "reasons": [],
        }

    if audit.status != "completed":
        return {
            "passed": False,
            "pending": False,
            "critical_count": 0,
            "reasons": [f"Audit terminé en échec ({audit.status})."],
        }

    score = audit.score.global_score if audit.score else 0
    reasons: list[str] = []

    if score < threshold:
        reasons.append(f"Score {round(score)}/100 inférieur au seuil {threshold}/100.")

    findings = extract_findings(audit)
    critical_count = sum(
        1 for item in findings if str(item.get("severity") or "").lower() in CRITICAL_SEVERITIES
    )
    if block_crit and critical_count > 0:
        reasons.append(
            f"{critical_count} vulnérabilité(s) critique(s) détectée(s)."
        )

    return {
        "passed": len(reasons) == 0,
        "pending": False,
        "critical_count": critical_count,
        "reasons": reasons,
    }
