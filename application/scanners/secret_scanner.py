"""Detection de secrets exposes dans les reponses HTTP."""

from __future__ import annotations

import re
from typing import Any

PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "api_key",
        re.compile(r"(?i)(api[_-]?key|apikey)\s*[:=]\s*['\"]?([a-zA-Z0-9_\-]{16,})"),
        "high",
    ),
    (
        "aws_key",
        re.compile(r"AKIA[0-9A-Z]{16}"),
        "critical",
    ),
    (
        "jwt",
        re.compile(r"eyJ[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}\.[a-zA-Z0-9_-]{10,}"),
        "high",
    ),
    (
        "env_leak",
        re.compile(r"(?m)^(DB_PASSWORD|SECRET_KEY|AWS_SECRET|MISTRAL_API_KEY)\s*=\s*.+$"),
        "critical",
    ),
]


def scan_response_secrets(url: str, body: str, *, max_findings: int = 10) -> list[dict[str, Any]]:
    if not body:
        return []
    findings: list[dict[str, Any]] = []
    for name, pattern, severity in PATTERNS:
        if len(findings) >= max_findings:
            break
        if pattern.search(body):
            findings.append(
                {
                    "type": "secret_exposure",
                    "title": f"Secret potentiel detecte ({name})",
                    "severity": severity,
                    "description": f"Motif {name} trouve dans la reponse de {url}",
                    "matched_at": url,
                    "source": "secret_scanner",
                }
            )
    return findings
