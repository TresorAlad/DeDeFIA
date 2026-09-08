"""Scan de ports via naabu (ProjectDiscovery)."""

from __future__ import annotations

import subprocess
from typing import Any

from scanners.ssrf_guard import UnsafeTargetError, assert_public_host
from scanners.tools import find_binary

DEFAULT_PORTS = "80,443,8080,8443,8000,8888,22,21,25,445,3389"
SENSITIVE_PORTS = {21, 22, 445, 3389}
MAX_HOSTS = 20


def _finding_type(port: int) -> str:
    return "obsolete_service" if port in SENSITIVE_PORTS else "open_port"


def _finding_severity(port: int) -> str:
    return "high" if port in SENSITIVE_PORTS else "info"


def _parse_naabu_output(stdout: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        host, _, port_raw = line.partition(":")
        try:
            port = int(port_raw.strip())
        except ValueError:
            continue
        host = host.strip().lower().rstrip(".")
        if not host:
            continue
        findings.append(
            {
                "type": _finding_type(port),
                "host": host,
                "port": port,
                "severity": _finding_severity(port),
                "title": f"Port {port} ouvert sur {host}",
                "message": f"Service detecte sur le port {port}.",
                "source": "naabu",
            }
        )
    return findings


def scan_ports(
    hosts: list[str],
    *,
    ports: str = DEFAULT_PORTS,
    timeout: int = 180,
    max_hosts: int = MAX_HOSTS,
) -> dict[str, Any]:
    """Scanne les ports ouverts sur une liste d'hotes publics."""
    binary = find_binary("naabu")
    if binary is None:
        return {
            "findings": [
                {
                    "type": "tool_unavailable",
                    "tool": "naabu",
                    "severity": "info",
                    "message": "Le module de scan de ports est indisponible.",
                }
            ],
            "open_ports": [],
            "hosts_scanned": 0,
            "ports_probed": 0,
        }

    safe_hosts: list[str] = []
    skipped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for host in hosts:
        normalized = str(host or "").lower().strip().rstrip(".")
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        try:
            assert_public_host(normalized)
        except UnsafeTargetError as exc:
            skipped.append(
                {
                    "type": "blocked_target",
                    "tool": "naabu",
                    "severity": "info",
                    "host": normalized,
                    "message": str(exc),
                }
            )
            continue
        safe_hosts.append(normalized)
        if len(safe_hosts) >= max_hosts:
            break

    if not safe_hosts:
        return {
            "findings": skipped,
            "open_ports": [],
            "hosts_scanned": 0,
            "ports_probed": len(ports.split(",")),
        }

    cmd = [
        binary,
        "-host",
        ",".join(safe_hosts),
        "-silent",
        "-nc",
    ]
    if ports == "top-100":
        cmd.extend(["-top-ports", "100"])
    else:
        cmd.extend(["-p", ports])

    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        partial = _parse_naabu_output(exc.stdout if isinstance(exc.stdout, str) else "")
        findings = partial + skipped
        return {
            "findings": findings or [
                {
                    "type": "timeout",
                    "tool": "naabu",
                    "severity": "medium",
                    "message": f"Le scan de ports a depasse le delai de {timeout}s.",
                }
            ],
            "open_ports": partial,
            "hosts_scanned": len(safe_hosts),
            "ports_probed": len(ports.split(",")),
        }
    except OSError as exc:
        return {
            "findings": skipped
            + [
                {
                    "type": "error",
                    "tool": "naabu",
                    "severity": "medium",
                    "message": str(exc),
                }
            ],
            "open_ports": [],
            "hosts_scanned": len(safe_hosts),
            "ports_probed": len(ports.split(",")),
        }

    open_ports = _parse_naabu_output(completed.stdout)
    findings = open_ports + skipped
    if completed.returncode != 0 and not open_ports:
        findings.append(
            {
                "type": "error",
                "tool": "naabu",
                "severity": "medium",
                "message": completed.stderr.strip() or "Le scan de ports a echoue sans sortie.",
            }
        )

    return {
        "findings": findings,
        "open_ports": open_ports,
        "hosts_scanned": len(safe_hosts),
        "ports_probed": len(ports.split(",")),
    }
