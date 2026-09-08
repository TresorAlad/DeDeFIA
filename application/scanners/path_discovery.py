"""Decouverte legere de chemins sensibles."""

from __future__ import annotations

from typing import Any
from urllib.parse import urljoin

from scanners.ssrf_guard import safe_get

SENSITIVE_PATHS = [
    "/admin",
    "/api",
    "/api/v1",
    "/backup",
    "/.env",
    "/.git/config",
    "/wp-admin",
    "/wp-login.php",
    "/phpmyadmin",
    "/server-status",
    "/actuator",
    "/swagger",
    "/graphql",
    "/debug",
    "/config",
    "/login",
    "/dashboard",
    "/console",
    "/.well-known/security.txt",
]

HIGH_RISK_PATHS = {"/.env", "/.git/config", "/backup", "/debug", "/actuator", "/phpmyadmin"}


def discover_paths(base_url: str, *, max_requests: int = 50) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    tested = 0
    for path in SENSITIVE_PATHS:
        if tested >= max_requests:
            break
        url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
        tested += 1
        try:
            response = safe_get(url, timeout=8, max_retries=0)
        except Exception:
            continue
        if response.status_code in {200, 401, 403, 500}:
            severity = "high" if path in HIGH_RISK_PATHS else "medium"
            findings.append(
                {
                    "type": "exposed_path",
                    "title": f"Chemin sensible accessible : {path}",
                    "severity": severity,
                    "description": f"Reponse HTTP {response.status_code} sur {url}",
                    "matched_at": url,
                    "source": "path_discovery",
                }
            )
    return findings
