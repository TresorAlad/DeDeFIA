"""Profils de scan scanners (quick, standard, deep)."""

from __future__ import annotations

from typing import Any

PROFILES: dict[str, dict[str, Any]] = {
    "quick": {
        "ports": "80,443",
        "max_port_hosts": 5,
        "max_extra_hosts": 3,
        "max_extra_ssl_headers": 3,
        "nuclei_timeout_primary": 240,
        "nuclei_timeout_extra": 120,
        "nuclei_tags": "cve,critical,high,misconfig,exposure",
        "path_discovery": False,
        "secret_scan": False,
    },
    "standard": {
        "ports": "80,443,8080,8443,8000,8888,22,21,25,445,3389",
        "max_port_hosts": 20,
        "max_extra_hosts": 10,
        "max_extra_ssl_headers": 10,
        "nuclei_timeout_primary": 420,
        "nuclei_timeout_extra": 240,
        "nuclei_tags": None,
        "path_discovery": False,
        "secret_scan": True,
    },
    "deep": {
        "ports": "top-100",
        "max_port_hosts": 25,
        "max_extra_hosts": 25,
        "max_extra_ssl_headers": 25,
        "nuclei_timeout_primary": 600,
        "nuclei_timeout_extra": 360,
        "nuclei_tags": None,
        "path_discovery": True,
        "secret_scan": True,
    },
}


def get_profile(name: str | None) -> dict[str, Any]:
    key = (name or "standard").strip().lower()
    return dict(PROFILES.get(key, PROFILES["standard"]))
