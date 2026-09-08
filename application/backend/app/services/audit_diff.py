"""Comparaison structurée entre deux audits (diff vulns + scores)."""

from __future__ import annotations

from app.models import Audit
from app.services.audit_alerts import compare_audits
from app.services.drift_detector import detect_drift
from app.services.audit_findings import (
    CATEGORY_LABELS,
    extract_findings,
    finding_key,
    is_scanner_category_breakdown,
)


def _category_labels(previous: Audit, current: Audit) -> list[str]:
    prev_cats = previous.score.categories or {} if previous.score else {}
    cur_cats = current.score.categories or {} if current.score else {}
    if is_scanner_category_breakdown(prev_cats) or is_scanner_category_breakdown(cur_cats):
        return CATEGORY_LABELS
    return sorted(set(prev_cats) | set(cur_cats), key=str)


def compute_audit_diff(current: Audit, previous: Audit | None) -> dict:
    current_score = current.score.global_score if current.score else None
    previous_score = previous.score.global_score if previous and previous.score else None
    score_delta = None
    if current_score is not None and previous_score is not None:
        score_delta = round(current_score - previous_score, 1)

    if previous is None:
        return {
            "current_audit_id": current.id,
            "previous_audit_id": None,
            "current_created_at": current.created_at,
            "previous_created_at": None,
            "current_score": current_score,
            "previous_score": None,
            "score_delta": None,
            "improving": None,
            "new_findings": [],
            "fixed_findings": [],
            "category_changes": [],
            "alert_summary": [],
            "drift_signals": [],
        }

    prev_findings = extract_findings(previous)
    cur_findings = extract_findings(current)
    prev_map = {finding_key(f): f for f in prev_findings}
    cur_map = {finding_key(f): f for f in cur_findings}

    new_findings = [cur_map[key] for key in cur_map if key not in prev_map]
    fixed_findings = [prev_map[key] for key in prev_map if key not in cur_map]

    prev_cats = previous.score.categories or {} if previous.score else {}
    cur_cats = current.score.categories or {} if current.score else {}
    category_changes: list[dict] = []
    for label in _category_labels(previous, current):
        prev_val = prev_cats.get(label)
        cur_val = cur_cats.get(label)
        if prev_val is None and cur_val is None:
            continue
        delta = None
        if prev_val is not None and cur_val is not None:
            delta = round(float(cur_val) - float(prev_val), 1)
        category_changes.append(
            {
                "label": label,
                "previous": prev_val,
                "current": cur_val,
                "delta": delta,
            }
        )

    improving = score_delta is not None and score_delta > 0

    return {
        "current_audit_id": current.id,
        "previous_audit_id": previous.id,
        "current_created_at": current.created_at,
        "previous_created_at": previous.created_at,
        "current_score": current_score,
        "previous_score": previous_score,
        "score_delta": score_delta,
        "improving": improving if score_delta is not None else None,
        "new_findings": new_findings,
        "fixed_findings": fixed_findings,
        "category_changes": category_changes,
        "alert_summary": compare_audits(current, previous),
        "drift_signals": detect_drift(current, previous),
    }
