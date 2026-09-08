"""Politique de rate-limit adaptatif selon la presence d'un CDN."""

from __future__ import annotations

from typing import Any

CDN_MARKERS = (
    "cloudflare",
    "akamai",
    "fastly",
    "cloudfront",
    "incapsula",
    "sucuri",
)


def detect_cdn(headers: dict[str, Any] | None, tech: list[str] | None = None) -> bool:
    if not headers and not tech:
        return False
    blob = " ".join(str(v).lower() for v in (headers or {}).values())
    blob += " " + " ".join(str(t).lower() for t in (tech or []))
    return any(marker in blob for marker in CDN_MARKERS)


def nuclei_rate_limits(cdn_detected: bool) -> dict[str, int]:
    if cdn_detected:
        return {"rate_limit": 30, "concurrency": 10}
    return {"rate_limit": 100, "concurrency": 25}
