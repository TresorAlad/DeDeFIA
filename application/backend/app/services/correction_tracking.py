"""Suivi manuel des corrections (recommandations et plan d'action)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

TRACKING_KINDS = ("recommendation", "plan")


def normalize_tracking(raw: dict | list | None) -> dict[str, list[dict[str, Any]]]:
    if not raw:
        return {"recommendations": [], "plan_correction": []}
    if isinstance(raw, list):
        return {"recommendations": raw, "plan_correction": []}
    return {
        "recommendations": list(raw.get("recommendations") or []),
        "plan_correction": list(raw.get("plan_correction") or []),
    }


def get_tracking_item(
    tracking: dict[str, list[dict[str, Any]]],
    kind: str,
    index: int,
) -> dict[str, Any] | None:
    key = "recommendations" if kind == "recommendation" else "plan_correction"
    for item in tracking.get(key, []):
        if item.get("index") == index:
            return item
    return None


def upsert_tracking_item(
    raw: dict | list | None,
    kind: str,
    index: int,
    status: str | None,
    assignee: str,
) -> dict[str, list[dict[str, Any]]]:
    tracking = normalize_tracking(raw)
    key = "recommendations" if kind == "recommendation" else "plan_correction"
    items = tracking[key]
    existing = get_tracking_item(tracking, kind, index)

    if status is None and not assignee.strip():
        tracking[key] = [item for item in items if item.get("index") != index]
        return tracking

    payload = {
        "index": index,
        "status": status,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "assignee": assignee.strip(),
    }
    if existing is None:
        items.append(payload)
    else:
        for idx, item in enumerate(items):
            if item.get("index") == index:
                items[idx] = payload
                break
    tracking[key] = items
    return tracking
