"""Extraction normalisée des findings d'un audit (scanners ou agents)."""

from __future__ import annotations

from app.models import Audit

CATEGORY_LABELS = [
    "Configuration",
    "Exposition réseau",
    "Sécurité Web",
    "Gestion des accès",
    "Protection des données",
]
CRITICAL_SEVERITIES = {"critical", "critique"}


def extract_findings(audit: Audit) -> list[dict]:
    if not audit.scan_result:
        return []

    analysis = audit.scan_result.analysis_json or {}
    findings = analysis.get("findings")
    if isinstance(findings, list) and findings:
        return [f for f in findings if isinstance(f, dict)]

    raw = audit.scan_result.raw_json or {}
    collected: list[dict] = []

    for key in ("nuclei", "headers"):
        value = raw.get(key)
        if isinstance(value, list):
            collected.extend(f for f in value if isinstance(f, dict))

    collected.extend(f for f in raw.get("open_ports") or [] if isinstance(f, dict))
    collected.extend(f for f in raw.get("path_findings") or [] if isinstance(f, dict))

    ssl = raw.get("ssl")
    if isinstance(ssl, dict):
        collected.extend(f for f in ssl.get("findings", []) if isinstance(f, dict))

    for index, vuln in enumerate(raw.get("vulnerabilities") or []):
        if not isinstance(vuln, dict):
            continue
        collected.append(
            {
                "id": vuln.get("id") or f"VULN-{index + 1}",
                "title": vuln.get("title") or vuln.get("name") or "Vulnérabilité détectée",
                "severity": vuln.get("severity") or "low",
                "description": vuln.get("description") or "",
                "host": vuln.get("host") or vuln.get("matched_at"),
            }
        )

    return collected


def finding_key(item: dict) -> str:
    item_id = item.get("id")
    if item_id:
        return f"id:{item_id}".lower()
    return "|".join(
        [
            str(item.get("title") or item.get("type") or item.get("name") or ""),
            str(item.get("severity") or ""),
            str(item.get("host") or item.get("matched_at") or ""),
        ]
    ).lower()


def is_scanner_category_breakdown(categories: dict) -> bool:
    if not categories:
        return True
    keys = {str(k) for k in categories}
    if keys & set(CATEGORY_LABELS):
        return True
    severity_keys = {"critical", "high", "medium", "low", "critique", "haute", "moyenne", "basse"}
    return not keys <= severity_keys
