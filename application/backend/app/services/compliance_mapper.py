"""Cartographie des findings vers referentiels CDP, RGPD et BCEAO."""

from __future__ import annotations

from typing import Any

FRAMEWORKS = {
    "cdp": {
        "name": "Loi sur la protection des donnees (CDP - Afrique francophone)",
        "articles": {
            "ssl_tls": "Art. 34 - Securite du traitement (chiffrement des communications)",
            "headers": "Art. 34 - Mesures techniques de protection des acces",
            "exposure": "Art. 32 - Minimisation de l'exposition des systemes",
            "access": "Art. 35 - Controle d'acces et authentification",
            "breach_risk": "Art. 41 - Notification en cas de violation de donnees",
        },
    },
    "rgpd": {
        "name": "RGPD (Reglement europeen)",
        "articles": {
            "ssl_tls": "Art. 32 - Securite du traitement",
            "headers": "Art. 32 - Integrite et confidentialite",
            "exposure": "Art. 25 - Protection des donnees des la conception",
            "access": "Art. 32 - Capacite a garantir la confidentialite",
            "breach_risk": "Art. 33 - Notification de violation",
        },
    },
    "bceao": {
        "name": "Instructions BCEAO (services financiers)",
        "articles": {
            "ssl_tls": "Instruction sur la securite des canaux de paiement electronique",
            "headers": "Exigences de durcissement applicatif des plateformes financieres",
            "exposure": "Reduction de la surface d'attaque des services exposes",
            "access": "Controle d'acces aux interfaces d'administration",
            "breach_risk": "Gestion des incidents impactant les donnees clients",
        },
    },
}

SEVERITY_WEIGHT = {
    "critical": 18.0,
    "high": 12.0,
    "medium": 6.0,
    "low": 3.0,
    "info": 0.0,
}

THEME_RULES: list[dict[str, Any]] = [
    {
        "theme": "ssl_tls",
        "keywords": ("ssl", "tls", "certificat", "cipher", "weak_protocol", "hsts"),
        "sources": ("sslyze", "ssl"),
    },
    {
        "theme": "headers",
        "keywords": ("header", "csp", "x-frame", "nosniff", "referrer", "http_headers"),
        "sources": ("http_headers", "headers"),
    },
    {
        "theme": "exposure",
        "keywords": ("subdomain", "exposure", "takeover", "directory", "listing", "surface", "open_port", "obsolete_service"),
        "sources": ("amass", "nuclei", "naabu"),
    },
    {
        "theme": "access",
        "keywords": ("auth", "login", "admin", "default-login", "jwt", "access", "2fa"),
        "sources": ("nuclei",),
    },
    {
        "theme": "breach_risk",
        "keywords": (".env", "secret", "token", "backup", "sql", "rce", "injection", "disclosure"),
        "sources": ("nuclei",),
    },
]


def _finding_theme(finding: dict[str, Any]) -> str | None:
    blob = " ".join(
        str(finding.get(key) or "")
        for key in ("type", "title", "message", "description", "source", "severity")
    ).lower()
    source = str(finding.get("source") or finding.get("tool") or "").lower()

    for rule in THEME_RULES:
        if rule["sources"] and source and source not in rule["sources"]:
            if not any(source in str(finding.get(key) or "").lower() for key in ("type",)):
                keyword_hit = any(k in blob for k in rule["keywords"])
                if not keyword_hit:
                    continue
        if any(keyword in blob for keyword in rule["keywords"]):
            return rule["theme"]
    return None


def _severity(finding: dict[str, Any]) -> str:
    value = str(finding.get("severity") or "info").lower()
    if value in SEVERITY_WEIGHT:
        return value
    if "crit" in value:
        return "critical"
    if "high" in value or "elev" in value:
        return "high"
    if "med" in value or "moyen" in value:
        return "medium"
    if "low" in value or "faible" in value:
        return "low"
    return "info"


def compute_compliance(findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Produit un score de conformite et les ecarts par referentiel."""
    gaps: list[dict[str, Any]] = []
    penalty = 0.0

    for finding in findings:
        if not isinstance(finding, dict):
            continue
        if finding.get("type") in {"tool_unavailable", "timeout", "error", "blocked_target"}:
            continue
        theme = _finding_theme(finding)
        if not theme:
            continue
        severity = _severity(finding)
        weight = SEVERITY_WEIGHT.get(severity, 0.0)
        penalty += weight
        title = finding.get("title") or finding.get("name") or finding.get("type") or "Ecart detecte"
        for code, framework in FRAMEWORKS.items():
            gaps.append(
                {
                    "framework": code,
                    "framework_name": framework["name"],
                    "theme": theme,
                    "article": framework["articles"][theme],
                    "severity": severity,
                    "title": title,
                    "description": finding.get("description") or finding.get("message") or "",
                    "remediation_priority": "haute" if severity in {"critical", "high"} else "moyenne",
                    "estimated_effort": "1-3 jours" if severity in {"critical", "high"} else "1 jour",
                }
            )

    global_score = max(0.0, min(100.0, round(100.0 - penalty, 1)))

    frameworks_out: list[dict[str, Any]] = []
    for code, framework in FRAMEWORKS.items():
        fw_gaps = [g for g in gaps if g["framework"] == code]
        fw_penalty = sum(SEVERITY_WEIGHT.get(g["severity"], 0.0) for g in fw_gaps)
        fw_score = max(0.0, min(100.0, round(100.0 - fw_penalty, 1)))
        frameworks_out.append(
            {
                "code": code,
                "name": framework["name"],
                "score": fw_score,
                "gaps_count": len(fw_gaps),
                "gaps": fw_gaps[:12],
            }
        )

    if global_score >= 85:
        level = "Conforme"
    elif global_score >= 65:
        level = "Partiellement conforme"
    elif global_score >= 40:
        level = "Non conforme"
    else:
        level = "Critique"

    return {
        "compliance_score": global_score,
        "compliance_level": level,
        "frameworks": frameworks_out,
        "total_gaps": len(gaps),
    }
