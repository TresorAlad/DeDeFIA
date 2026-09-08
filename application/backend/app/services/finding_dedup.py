"""Deduplication des findings multi-sources."""

from __future__ import annotations

from typing import Any

SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4, "critique": 4}


def _severity_rank(value: str | None) -> int:
    return SEVERITY_ORDER.get(str(value or "info").lower(), 0)


def finding_fingerprint(finding: dict[str, Any]) -> str:
    template = finding.get("template_id") or ""
    ftype = finding.get("type") or ""
    title = finding.get("title") or finding.get("name") or ""
    host = finding.get("host") or finding.get("matched_at") or ""
    port = finding.get("port") or ""
    header = finding.get("header") or ""
    if template:
        return f"nuclei|{template}|{host}|{port}"
    if header:
        return f"header|{header}|{host}"
    return f"{ftype}|{title}|{host}|{port}"


def deduplicate_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        key = finding_fingerprint(finding)
        existing = merged.get(key)
        if existing is None:
            merged[key] = dict(finding)
            continue
        if _severity_rank(finding.get("severity")) > _severity_rank(existing.get("severity")):
            existing["severity"] = finding.get("severity")
        for field in ("description", "message", "evidence"):
            extra = finding.get(field)
            if extra and extra not in str(existing.get(field) or ""):
                existing[field] = f"{existing.get(field) or ''} | {extra}".strip(" |")
    return list(merged.values())
