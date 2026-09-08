"""Retire toute trace des outils d'analyse avant exposition au client.

Les données brutes conservées en base gardent le nom de l'outil d'origine, utile
au diagnostic. Rien de tout cela ne doit en revanche apparaître dans l'interface,
le PDF ou les réponses de l'API : la plateforme présente des volets d'analyse,
pas son outillage.
"""

from __future__ import annotations

import re
from typing import Any

# Clés purement techniques, sans valeur pour l'utilisateur final.
_DROPPED_KEYS = frozenset({"tool", "source", "template_id"})

_TOOL_LABELS: dict[str, str] = {
    "amass": "le module de cartographie",
    "nuclei": "le module de détection de vulnérabilités",
    "sslyze": "le module d'analyse TLS",
    "httpx": "le module d'analyse HTTP",
}

_TOOL_PATTERN = re.compile(r"\b(" + "|".join(_TOOL_LABELS) + r")\b", re.IGNORECASE)


def _redact_text(value: str) -> str:
    return _TOOL_PATTERN.sub(lambda match: _TOOL_LABELS[match.group(0).lower()], value)


def redact(value: Any) -> Any:
    """Copie la valeur en supprimant les clés et mentions liées à l'outillage."""
    if isinstance(value, dict):
        return {
            key: redact(item) for key, item in value.items() if key not in _DROPPED_KEYS
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _redact_text(value)
    return value
