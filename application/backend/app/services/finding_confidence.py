"""Score de confiance des findings."""

from __future__ import annotations

from typing import Any


def assign_confidence(finding: dict[str, Any], *, open_ports: list[dict[str, Any]] | None = None) -> str:
    ftype = str(finding.get("type") or "").lower()
    source = str(finding.get("source") or "").lower()
    if ftype in {"vulnerability", "obsolete_service", "secret_exposure"}:
        return "confirmed"
    if source == "nuclei" and finding.get("template_id"):
        return "confirmed"
    if ftype in {"open_port", "exposed_path"}:
        return "confirmed"
    if ftype in {"missing_header", "weak_protocol", "certificate_info"}:
        return "probable"
    if open_ports and finding.get("port"):
        host = str(finding.get("host") or "").lower()
        port = finding.get("port")
        for item in open_ports:
            if str(item.get("host") or "").lower() == host and item.get("port") == port:
                return "confirmed"
    if source in {"naabu", "httpx", "path_discovery", "secret_scanner"}:
        return "probable"
    return "info"


def enrich_findings_with_confidence(
    findings: list[dict[str, Any]],
    *,
    open_ports: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        item = dict(finding)
        item["confidence"] = assign_confidence(item, open_ports=open_ports)
        enriched.append(item)
    return enriched
