"""Verification de la localisation des donnees (GeoIP legere)."""

from __future__ import annotations

import json
import socket
import urllib.request
from typing import Any


def lookup_host_country(host: str) -> dict[str, Any]:
    host = str(host or "").strip().lower().rstrip(".")
    if not host:
        return {"country": None, "country_code": None, "ip": None}
    try:
        ip = socket.gethostbyname(host)
    except OSError:
        return {"country": None, "country_code": None, "ip": None, "error": "resolution_failed"}
    try:
        with urllib.request.urlopen(f"https://ipapi.co/{ip}/json/", timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
        return {
            "ip": ip,
            "country": data.get("country_name"),
            "country_code": data.get("country_code"),
            "region": data.get("region"),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ip": ip, "country": None, "country_code": None, "error": str(exc)}


def evaluate_residency(host: str, expected_zone: str | None) -> dict[str, Any]:
    geo = lookup_host_country(host)
    expected = (expected_zone or "").strip().upper()
    code = str(geo.get("country_code") or "").upper()
    compliant = True
    detail = "Localisation non verifiee."
    if expected and code:
        compliant = expected in {code, "EU"} or code == expected
        detail = (
            f"Hebergement detecte : {geo.get('country')} ({code})."
            if compliant
            else f"Alerte : hebergement {code}, zone attendue {expected}."
        )
    return {"geo": geo, "expected_zone": expected or None, "compliant": compliant, "detail": detail}
