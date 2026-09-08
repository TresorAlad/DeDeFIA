"""Orchestrateur des analyses d'audit (pipeline fixe, non agentic)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from scanners.http_headers import analyze_headers
from scanners.httpx_probe import probe_web_targets
from scanners.nuclei_runner import run_nuclei
from scanners.path_discovery import discover_paths
from scanners.port_scanner import scan_ports
from scanners.rate_policy import detect_cdn, nuclei_rate_limits
from scanners.scan_profiles import get_profile
from scanners.secret_scanner import scan_response_secrets
from scanners.ssl_analyzer import analyze_ssl
from scanners.ssrf_guard import UnsafeTargetError, assert_public_host, safe_get
from scanners.subdomain_discovery import discover_subdomains

ProgressCallback = Callable[[str, str | None], None]


def _normalize_url(url: str, domain: str) -> str:
    value = (url or "").strip()
    if not value:
        return f"https://{domain}"
    if not value.startswith(("http://", "https://")):
        return f"https://{value}"
    return value


def _collect_surface_hosts(domain: str, amass_findings: list[dict[str, Any]]) -> list[str]:
    hosts: list[str] = []
    seen: set[str] = set()
    apex = domain.lower().strip().rstrip(".")
    if apex:
        hosts.append(apex)
        seen.add(apex)
    for finding in amass_findings:
        if finding.get("type") != "subdomain":
            continue
        host = str(finding.get("host") or "").lower().strip().rstrip(".")
        if not host or host in seen:
            continue
        seen.add(host)
        hosts.append(host)
    return hosts


def _hosts_for_port_scan(
    primary_host: str,
    surface_hosts: list[str],
    web_hosts: set[str],
    max_hosts: int,
) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for host in [primary_host, *surface_hosts]:
        if not host or host in seen:
            continue
        if host != primary_host and host not in web_hosts:
            continue
        seen.add(host)
        ordered.append(host)
        if len(ordered) >= max_hosts:
            break
    return ordered


def _fallback_web_targets(primary_url: str, open_ports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if open_ports:
        urls: set[str] = {primary_url}
        for item in open_ports:
            host = str(item.get("host") or "").lower().rstrip(".")
            port = item.get("port")
            if not host:
                continue
            try:
                port_int = int(port)
            except (TypeError, ValueError):
                port_int = 443
            if port_int in {443, 8443}:
                urls.add(f"https://{host}" if port_int == 443 else f"https://{host}:{port_int}")
            else:
                urls.add(f"http://{host}" if port_int == 80 else f"http://{host}:{port_int}")
        return [
            {"url": url, "host": urlparse(url).hostname or "", "port": None, "status_code": None, "title": "", "tech": []}
            for url in urls
        ]
    return [{"url": primary_url, "host": urlparse(primary_url).hostname or "", "port": None, "status_code": None, "title": "", "tech": []}]


def _notify(on_progress: ProgressCallback | None, step: str, detail: str | None = None) -> None:
    if on_progress is None:
        return
    try:
        on_progress(step, detail)
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ == "ScanCancelled":
            raise
        pass


def _empty_blocked_payload(domain: str, target_url: str, exc: Exception) -> dict[str, Any]:
    return {
        "domain": domain,
        "url": target_url,
        "surface_hosts": [],
        "targets_scanned": [],
        "open_ports": [],
        "web_targets": [],
        "path_findings": [],
        "ports_filtered_count": 0,
        "hosts_skipped": [],
        "amass": [],
        "nuclei": [],
        "ssl": {"findings": []},
        "headers": [{"type": "blocked_target", "tool": "orchestrator", "severity": "info", "message": f"Audit refuse : {exc}"}],
    }


def run_all(
    domain: str,
    url: str,
    on_progress: ProgressCallback | None = None,
    scan_profile: str = "standard",
) -> dict[str, Any]:
    profile = get_profile(scan_profile)
    max_extra_hosts = int(profile["max_extra_hosts"])
    max_extra_ssl = int(profile["max_extra_ssl_headers"])
    max_port_hosts = int(profile["max_port_hosts"])

    target_url = _normalize_url(url, domain)
    parsed = urlparse(target_url)
    primary_host = (parsed.hostname or domain).lower().strip().rstrip(".")
    blocked_hosts: list[dict[str, Any]] = []
    hosts_skipped: list[str] = []
    path_findings: list[dict[str, Any]] = []

    try:
        assert_public_host(primary_host)
    except UnsafeTargetError as exc:
        _notify(on_progress, "failed", str(exc))
        return _empty_blocked_payload(domain, target_url, exc)

    _notify(on_progress, "surface", "Decouverte active : DNS, certificats, sous-domaines")
    amass = discover_subdomains(domain)
    surface_hosts = _collect_surface_hosts(domain, amass)
    web_hosts = {
        str(f.get("host") or "").lower().rstrip(".")
        for f in amass
        if f.get("type") == "subdomain" and f.get("web", True)
    }
    _notify(on_progress, "surface", f"{len(surface_hosts)} hote(s) decouvert(s)")

    port_hosts = _hosts_for_port_scan(primary_host, surface_hosts, web_hosts, max_port_hosts)
    _notify(on_progress, "ports", f"Scan de ports sur {len(port_hosts)} hote(s)")
    port_result = scan_ports(port_hosts, ports=str(profile["ports"]), max_hosts=max_port_hosts)
    open_ports = port_result.get("open_ports") or []
    port_findings = port_result.get("findings") or []
    ports_probed = port_result.get("ports_probed") or 0
    ports_filtered_count = max(0, (ports_probed * len(port_hosts)) - len(open_ports))

    _notify(on_progress, "httpx", f"Verification web de {len(open_ports) or 1} cible(s)")
    httpx_result = probe_web_targets(open_ports)
    web_targets = httpx_result.get("web_targets") or []
    if not web_targets:
        web_targets = _fallback_web_targets(target_url, open_ports)
    ports_filtered_count += httpx_result.get("inactive_count") or 0

    cdn_detected = any(detect_cdn(None, t.get("tech")) for t in web_targets)
    rate_cfg = nuclei_rate_limits(cdn_detected)

    nuclei: list[dict[str, Any]] = list(port_findings)
    nuclei.extend(httpx_result.get("findings") or [])

    ssl: dict[str, Any] = {"findings": []}
    headers: list[dict[str, Any]] = []
    targets_scanned: list[str] = []

    primary_target = web_targets[0]["url"] if web_targets else target_url
    _notify(on_progress, "nuclei", "Recherche de vulnerabilites sur cibles actives")
    targets_scanned.append(primary_target)
    for finding in run_nuclei(
        primary_target,
        timeout=int(profile["nuclei_timeout_primary"]),
        tags=profile.get("nuclei_tags"),
        **rate_cfg,
    ):
        if isinstance(finding, dict):
            finding.setdefault("host", primary_host)
        nuclei.append(finding)

    _notify(on_progress, "ssl", f"Analyse SSL/TLS de {primary_host}")
    ssl_ports = {443}
    for item in open_ports:
        try:
            port_int = int(item.get("port"))
        except (TypeError, ValueError):
            continue
        if port_int in {443, 8443}:
            ssl_ports.add(port_int)
    for port in sorted(ssl_ports):
        ssl_result = analyze_ssl(primary_host, port=port)
        for finding in ssl_result.get("findings", []):
            if isinstance(finding, dict):
                finding.setdefault("host", primary_host)
                finding.setdefault("port", port)
            ssl.setdefault("findings", []).append(finding)

    _notify(on_progress, "headers", "En-tetes HTTP de securite")
    for target in web_targets[:1]:
        url_value = target.get("url") or primary_target
        for finding in analyze_headers(url_value):
            if isinstance(finding, dict):
                finding.setdefault("host", target.get("host") or primary_host)
            headers.append(finding)
        if profile.get("secret_scan"):
            try:
                response = safe_get(url_value, timeout=15, retries=0)
                nuclei.extend(scan_response_secrets(url_value, response.text[:50000]))
            except Exception:
                pass

    if profile.get("path_discovery"):
        _notify(on_progress, "paths", "Recherche de chemins sensibles")
        for target in web_targets[:3]:
            url_value = target.get("url") or primary_target
            found = discover_paths(url_value)
            for finding in found:
                finding.setdefault("host", target.get("host") or primary_host)
            path_findings.extend(found)
            nuclei.extend(found)

    extra_hosts: list[str] = []
    for host in surface_hosts:
        if host == primary_host or host not in web_hosts:
            continue
        try:
            assert_public_host(host)
        except UnsafeTargetError as exc:
            blocked_hosts.append(
                {
                    "type": "blocked_target",
                    "tool": "orchestrator",
                    "severity": "info",
                    "host": host,
                    "message": f"Sous-domaine ignore : {exc}",
                }
            )
            continue
        extra_hosts.append(host)

    if extra_hosts[:max_extra_hosts]:
        _notify(on_progress, "nuclei", f"Scan des sous-domaines ({min(len(extra_hosts), max_extra_hosts)})")
    for host in extra_hosts[:max_extra_hosts]:
        if host in hosts_skipped:
            continue
        host_targets = [t for t in web_targets if str(t.get("host") or "").lower().rstrip(".") == host]
        extra_url = host_targets[0]["url"] if host_targets else f"https://{host}"
        targets_scanned.append(extra_url)
        try:
            for finding in run_nuclei(
                extra_url,
                timeout=int(profile["nuclei_timeout_extra"]),
                tags=profile.get("nuclei_tags"),
                **rate_cfg,
            ):
                if isinstance(finding, dict):
                    finding.setdefault("host", host)
                nuclei.append(finding)
        except Exception:
            hosts_skipped.append(host)

    if extra_hosts[:max_extra_ssl]:
        _notify(on_progress, "ssl", "SSL / en-tetes des sous-domaines")
    for host in extra_hosts[:max_extra_ssl]:
        if host in hosts_skipped:
            continue
        for finding in analyze_ssl(host).get("findings", []):
            if isinstance(finding, dict):
                finding.setdefault("host", host)
            ssl.setdefault("findings", []).append(finding)
        for finding in analyze_headers(f"https://{host}"):
            if isinstance(finding, dict):
                finding.setdefault("host", host)
            headers.append(finding)

    headers.extend(blocked_hosts)

    return {
        "domain": domain,
        "url": target_url,
        "scan_profile": scan_profile,
        "surface_hosts": surface_hosts,
        "targets_scanned": targets_scanned,
        "open_ports": open_ports,
        "web_targets": web_targets,
        "path_findings": path_findings,
        "ports_filtered_count": ports_filtered_count,
        "hosts_skipped": hosts_skipped,
        "amass": amass,
        "nuclei": nuclei,
        "ssl": ssl,
        "headers": headers,
    }
