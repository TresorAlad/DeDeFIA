"""Envoi d'e-mails transactionnels (alertes d'audit)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.config import get_settings

settings = get_settings()


def send_email(to: str, subject: str, body: str) -> bool:
    """Envoie un e-mail texte. Retourne False si SMTP non configuré."""
    if not settings.smtp_enabled:
        print(f"[DEDE] SMTP inactif - e-mail non envoyé à {to}: {subject}")
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.email_from
    message["To"] = to
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
        print(f"[DEDE] E-mail envoyé à {to}: {subject}")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[DEDE] Échec envoi e-mail à {to}: {exc}")
        return False


def send_audit_alert_email(
    to: str,
    platform_name: str,
    domain: str,
    audit_id: int,
    reasons: list[str],
    score: float | None,
    previous_score: float | None,
) -> bool:
    audit_ref = f"AUD-{audit_id:04d}"
    report_url = f"{settings.frontend_base_url.rstrip('/')}/reports/{audit_id}"
    subject = f"ƉeƉeFIA - Alerte sécurité {platform_name} ({audit_ref})"

    score_line = "-"
    if score is not None:
        prev = f" (précédent : {round(previous_score)})" if previous_score is not None else ""
        score_line = f"{round(score)}/100{prev}"

    body_lines = [
        "Bonjour,",
        "",
        f"Un audit de sécurité vient de se terminer sur la plateforme « {platform_name} » ({domain}).",
        f"Référence : {audit_ref}",
        f"Score : {score_line}",
        "",
        "Alertes détectées :",
    ]
    body_lines.extend(f"- {reason}" for reason in reasons)
    body_lines.extend(
        [
            "",
            f"Consulter le rapport : {report_url}",
            "",
            "—",
            "ƉeƉeFIA - Surveillance de sécurité automatisée",
            "Vous recevez cet e-mail car les alertes sont activées sur cette plateforme.",
        ]
    )
    return send_email(to, subject, "\n".join(body_lines))
