"""Detection de derive entre deux audits (surface, certificats, score)."""

from __future__ import annotations

from typing import Any

from app.models import Audit


def _hosts_from_audit(audit: Audit) -> set[str]:
    raw = audit.scan_result.raw_json if audit.scan_result else {}
    if not isinstance(raw, dict):
        return set()
    hosts: set[str] = set()
    for host in raw.get("surface_hosts") or []:
        if host:
            hosts.add(str(host).lower().strip().rstrip("."))
    for item in raw.get("amass") or []:
        if isinstance(item, dict) and item.get("type") == "subdomain":
            host = str(item.get("host") or "").lower().strip().rstrip(".")
            if host:
                hosts.add(host)
    return hosts


def _ssl_messages(audit: Audit) -> list[str]:
    raw = audit.scan_result.raw_json if audit.scan_result else {}
    if not isinstance(raw, dict):
        return []
    ssl = raw.get("ssl") or {}
    findings = ssl.get("findings", []) if isinstance(ssl, dict) else []
    messages: list[str] = []
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        text = " ".join(
            str(finding.get(key) or "")
            for key in ("message", "title", "type", "severity")
        ).lower()
        if any(token in text for token in ("expir", "expire", "tls 1.0", "tls 1.1", "weak")):
            messages.append(finding.get("title") or finding.get("message") or "Alerte TLS")
    return messages


def detect_drift(current: Audit, previous: Audit | None) -> list[dict[str, Any]]:
    """Retourne des signaux de derive actionnables entre deux audits."""
    if previous is None:
        return []

    signals: list[dict[str, Any]] = []

    cur_hosts = _hosts_from_audit(current)
    prev_hosts = _hosts_from_audit(previous)
    new_hosts = sorted(cur_hosts - prev_hosts)
    removed_hosts = sorted(prev_hosts - cur_hosts)

    for host in new_hosts[:8]:
        signals.append(
            {
                "type": "new_subdomain",
                "severity": "medium",
                "title": f"Nouveau sous-domaine detecte : {host}",
                "detail": "La surface exposee a augmente depuis le dernier audit.",
            }
        )
    if len(new_hosts) > 8:
        signals.append(
            {
                "type": "new_subdomain",
                "severity": "medium",
                "title": f"{len(new_hosts) - 8} autre(s) sous-domaine(s) nouveaux",
                "detail": "Elargissement significatif de la surface d'attaque.",
            }
        )

    for host in removed_hosts[:3]:
        signals.append(
            {
                "type": "removed_subdomain",
                "severity": "info",
                "title": f"Sous-domaine plus visible : {host}",
                "detail": "Peut indiquer un retrait ou un changement DNS.",
            }
        )

    cur_score = current.score.global_score if current.score else None
    prev_score = previous.score.global_score if previous.score else None
    if cur_score is not None and prev_score is not None:
        delta = round(cur_score - prev_score, 1)
        if delta <= -10:
            signals.append(
                {
                    "type": "score_drop",
                    "severity": "high",
                    "title": f"Baisse de score importante ({prev_score} -> {cur_score})",
                    "detail": f"Delta {delta} points depuis le dernier audit.",
                }
            )
        elif delta >= 10:
            signals.append(
                {
                    "type": "score_improvement",
                    "severity": "info",
                    "title": f"Amelioration notable du score ({prev_score} -> {cur_score})",
                    "detail": f"Gain de {delta} points.",
                }
            )

    prev_ssl = set(_ssl_messages(previous))
    cur_ssl = set(_ssl_messages(current))
    for alert in sorted(cur_ssl - prev_ssl):
        signals.append(
            {
                "type": "ssl_drift",
                "severity": "high",
                "title": f"Nouvelle alerte TLS : {alert}",
                "detail": "La configuration de chiffrement a change ou s'est degradee.",
            }
        )

    prev_ports = _ports_from_audit(previous)
    cur_ports = _ports_from_audit(current)
    new_ports = sorted(cur_ports - prev_ports)
    for host, port in new_ports[:6]:
        signals.append(
            {
                "type": "new_port",
                "severity": "medium",
                "title": f"Nouveau port ouvert : {host}:{port}",
                "detail": "La surface reseau exposee a evolue depuis le dernier audit.",
            }
        )

    return signals


def _ports_from_audit(audit: Audit) -> set[tuple[str, int]]:
    raw = audit.scan_result.raw_json if audit.scan_result else {}
    if not isinstance(raw, dict):
        return set()
    ports: set[tuple[str, int]] = set()
    for item in raw.get("open_ports") or []:
        if not isinstance(item, dict):
            continue
        host = str(item.get("host") or "").lower().rstrip(".")
        try:
            port = int(item.get("port"))
        except (TypeError, ValueError):
            continue
        if host:
            ports.add((host, port))
    return ports
