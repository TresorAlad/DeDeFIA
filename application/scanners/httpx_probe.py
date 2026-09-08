"""Verification web des ports ouverts via httpx CLI (ProjectDiscovery)."""

from __future__ import annotations

import json
import subprocess
from typing import Any

from scanners.tools import find_binary

WEB_PORTS = {80, 443, 8080, 8443, 8000, 8888, 3000, 5000}


def _build_urls(open_ports: list[dict[str, Any]]) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for item in open_ports:
        if not isinstance(item, dict):
            continue
        host = str(item.get("host") or "").lower().strip().rstrip(".")
        port = item.get("port")
        if not host or port is None:
            continue
        try:
            port_int = int(port)
        except (TypeError, ValueError):
            continue
        if port_int not in WEB_PORTS and port_int not in {443, 8443}:
            scheme = "http"
        elif port_int in {443, 8443}:
            scheme = "https"
        else:
            scheme = "http"
        if port_int in {80, 443}:
            url = f"{scheme}://{host}"
        else:
            url = f"{scheme}://{host}:{port_int}"
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def _parse_httpx_output(stdout: str) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        url = item.get("url") or item.get("input")
        if not url:
            continue
        host = str(item.get("host") or item.get("input") or "").lower().rstrip(".")
        port = item.get("port")
        try:
            port_int = int(port) if port is not None else None
        except (TypeError, ValueError):
            port_int = None
        targets.append(
            {
                "url": url,
                "host": host,
                "port": port_int,
                "status_code": item.get("status_code") or item.get("status-code"),
                "title": item.get("title") or "",
                "tech": item.get("tech") or [],
                "scheme": item.get("scheme") or "",
            }
        )
    return targets


def probe_web_targets(
    open_ports: list[dict[str, Any]],
    *,
    timeout: int = 120,
) -> dict[str, Any]:
    """Probes HTTP/HTTPS sur les ports ouverts et retourne les cibles actives."""
    binary = find_binary("httpx")
    urls = _build_urls(open_ports)
    if binary is None:
        return {
            "findings": [
                {
                    "type": "tool_unavailable",
                    "tool": "httpx",
                    "severity": "info",
                    "message": "Le module de verification web est indisponible.",
                }
            ],
            "web_targets": [{"url": u, "host": u.split("://")[-1].split("/")[0], "port": None, "status_code": None, "title": ""} for u in urls[:1]] if urls else [],
            "inactive_count": max(0, len(urls) - 1),
        }

    if not urls:
        return {
            "findings": [],
            "web_targets": [],
            "inactive_count": 0,
        }

    cmd = [
        binary,
        "-silent",
        "-json",
        "-nc",
        "-status-code",
        "-title",
        "-tech-detect",
        "-timeout",
        "10",
        "-retries",
        "1",
    ]

    try:
        completed = subprocess.run(
            cmd,
            input="\n".join(urls),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        partial = _parse_httpx_output(exc.stdout if isinstance(exc.stdout, str) else "")
        findings: list[dict[str, Any]] = []
        if not partial:
            findings.append(
                {
                    "type": "timeout",
                    "tool": "httpx",
                    "severity": "medium",
                    "message": f"La verification web a depasse le delai de {timeout}s.",
                }
            )
        return {
            "findings": findings,
            "web_targets": partial,
            "inactive_count": max(0, len(urls) - len(partial)),
        }
    except OSError as exc:
        return {
            "findings": [
                {
                    "type": "error",
                    "tool": "httpx",
                    "severity": "medium",
                    "message": str(exc),
                }
            ],
            "web_targets": [],
            "inactive_count": len(urls),
        }

    web_targets = _parse_httpx_output(completed.stdout)
    findings: list[dict[str, Any]] = []
    if completed.returncode != 0 and not web_targets:
        findings.append(
            {
                "type": "error",
                "tool": "httpx",
                "severity": "medium",
                "message": completed.stderr.strip() or "La verification web a echoue sans sortie.",
            }
        )

    return {
        "findings": findings,
        "web_targets": web_targets,
        "inactive_count": max(0, len(urls) - len(web_targets)),
    }
