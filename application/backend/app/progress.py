"""Suivi d'audit étape par étape (bande de suivi UI)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

PROGRESS_STEPS: list[dict[str, str]] = [
    {"key": "queued", "label": "Reçu"},
    {"key": "surface", "label": "Surface DNS"},
    {"key": "ports", "label": "Ports reseau"},
    {"key": "httpx", "label": "Verification web"},
    {"key": "nuclei", "label": "Vulnerabilites"},
    {"key": "ssl", "label": "SSL / TLS"},
    {"key": "headers", "label": "En-tetes HTTP"},
    {"key": "paths", "label": "Chemins sensibles"},
    {"key": "score", "label": "Score"},
    {"key": "ai", "label": "Analyse IA"},
    {"key": "done", "label": "Termine"},
]

# Étapes du moteur dede-agent (audit par agents IA).
PROGRESS_STEPS_AGENTS: list[dict[str, str]] = [
    {"key": "queued", "label": "Reçu"},
    {"key": "orchestration", "label": "Orchestration des agents"},
    {"key": "agents", "label": "Agents IA au travail"},
    {"key": "report", "label": "Collecte du rapport"},
    {"key": "ai", "label": "Traduction et analyse"},
    {"key": "done", "label": "Terminé"},
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def initial_progress(engine: str = "scanners") -> list[dict[str, Any]]:
    steps_meta = PROGRESS_STEPS_AGENTS if engine == "agents" else PROGRESS_STEPS
    steps: list[dict[str, Any]] = []
    for index, meta in enumerate(steps_meta):
        status = "done" if index == 0 else "pending"
        steps.append(
            {
                "key": meta["key"],
                "label": meta["label"],
                "status": status,
                "at": _now_iso() if index == 0 else None,
                "detail": "Audit mis en file" if index == 0 else None,
            }
        )
    return steps


def progress_current_key(steps: list[dict[str, Any]]) -> str:
    for step in reversed(steps):
        if step.get("status") in {"active", "done", "failed"}:
            return str(step.get("key") or "surface")
    return "surface"


def mark_step(
    steps: list[dict[str, Any]],
    key: str,
    status: str,
    detail: str | None = None,
) -> list[dict[str, Any]]:
    """Met à jour une étape et marque les précédentes comme terminées."""
    updated: list[dict[str, Any]] = []
    found = False
    for step in steps:
        item = dict(step)
        if item["key"] == key:
            found = True
            item["status"] = status
            item["at"] = _now_iso()
            if detail is not None:
                item["detail"] = detail
        elif not found:
            if item["status"] not in {"done", "failed"}:
                item["status"] = "done"
                item["at"] = item.get("at") or _now_iso()
        elif item["status"] == "active" and status == "active":
            item["status"] = "pending"
        updated.append(item)
    return updated


def mark_cancelled(
    steps: list[dict[str, Any]] | None,
    detail: str = "Annulé par l'utilisateur",
    engine: str = "scanners",
) -> list[dict[str, Any]]:
    """Fige la progression : l'étape active devient failed, le reste reste en attente."""
    current = list(steps) if isinstance(steps, list) and steps else initial_progress(engine)
    key = progress_current_key(current)
    # Si tout est encore pending sauf "queued", marquer la première étape utile.
    if key == "queued":
        first_keys = [s["key"] for s in current]
        key = first_keys[1] if len(first_keys) > 1 else ("orchestration" if engine == "agents" else "surface")
    return mark_step(current, key, "failed", detail)