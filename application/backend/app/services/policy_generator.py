"""Générateur de Politique de Sécurité des Systèmes d'Information (PSSI) en Markdown."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def generate_pssi_markdown(platform_name: str, domain: str, score: float, findings: list[dict[str, Any]]) -> str:
    """Génère un document PSSI complet et personnalisé en Markdown."""
    now_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
    
    # Détection des points critiques
    has_ssl_issue = any("ssl" in str(f.get("type", "")).lower() or "tls" in str(f.get("message", "")).lower() for f in findings)
    has_header_issue = any("header" in str(f.get("type", "")).lower() or "csp" in str(f.get("message", "")).lower() for f in findings)
    has_cve_issue = any(f.get("severity") in ("critical", "high") for f in findings)
    
    doc = f"""# 📜 POLITIQUE DE SÉCURITÉ DES SYSTÈMES D'INFORMATION (PSSI)
**Organisation / Plateforme :** {platform_name} ({domain})  
**Date d'émission :** {now_str}  
**Indice de Posture ƉEƉE :** {score:.1f}/100  
**Statut :** Document Officiel de Conformité & de Gouvernance

---

## 1. Objectifs & Périmètre

La présente Politique de Sécurité des Systèmes d'Information (PSSI) a pour objet de définir les règles et exigences minimales de sécurité applicables à l'infrastructure, aux applications web et aux données de **{platform_name}** ({domain}).

Elle s'applique à l'ensemble des collaborateurs, administrateurs système, développeurs et prestataires tiers intervenant sur le périmètre numérique.

---

## 2. Politique de Mots de Passe & Authentification (MFA)

1. **Complexité :** Tout mot de passe administrateur ou utilisateur doit comporter au minimum **14 caractères**, incluant majuscules, minuscules, chiffres et caractères spéciaux.
2. **Authentification Multi-Facteurs (MFA) :** L'activation du MFA (TOTP / FIDO2) est **obligatoire** sur l'ensemble des comptes d'administration (accès hébergeur, base de données, consoles cloud).
3. **Interdiction de réutilisation :** Il est formellement interdit de réutiliser des mots de passe personnels pour des accès professionnels.
4. **Gestionnaires de mots de passe :** L'usage d'un gestionnaire de mots de passe d'entreprise certifié (ex: Bitwarden, KeePassXC) est préconisé.

---

## 3. Chiffrement & Sécurité des Communications (TLS/HTTPS)

1. **Protocole de Transport :** Toutes les communications HTTP doivent être obligatoirement redirigées vers **HTTPS**.
2. **Versions TLS autorisées :** Seules les versions **TLS 1.2 et TLS 1.3** sont tolérées. Les protocoles obsolètes (SSLv3, TLS 1.0, TLS 1.1) doivent être désactivés.
3. **En-tête HSTS :** L'en-tête `Strict-Transport-Security` doit être activé avec une durée minimale de 6 mois (`max-age=15552000; includeSubDomains`).
{"4. **Action Requise :** L'audit a relevé des fragilités sur la configuration SSL/TLS qui doivent être corrigées immédiatement." if has_ssl_issue else "4. **État :** La configuration TLS actuelle répond aux normes recommandées."}

---

## 4. Durcissement Applicatif & En-têtes Web

1. **Protection contre le Cross-Site Scripting (XSS) & Clickjacking :**
   - Mise en place obligatoire d'une `Content-Security-Policy` (CSP).
   - En-tête `X-Frame-Options: DENY` ou `SAMEORIGIN`.
   - En-tête `X-Content-Type-Options: nosniff`.
2. **Masquage des signatures logicielles :** Désactivation des bannières `Server` et `X-Powered-By` pour limiter la reconnaissance par des attaquants.
{"3. **Priorité Haute :** Des en-têtes de sécurité essentiels sont manquants et doivent être déployés sur le serveur web." if has_header_issue else ""}

---

## 5. Stratégie de Sauvegarde 3-2-1

Pour garantir la résilience de **{platform_name}** face aux ransomwares et pannes matérielles :
- **3 copies** distinctes des données critiques et de la base de données.
- **2 supports** de stockage différents (ex: disque local et stockage objet S3 chiffré).
- **1 copie externalisée et hors-ligne (Air-Gapped)** ou immuable (Object Lock).
- **Test de restauration :** Un exercice de restauration à blanc doit être mené **au moins une fois par trimestre**.

---

## 6. Gestion des Vulnérabilités & Patch Management

1. **Délai de correction (SLA Sécurité) :**
   - **Vulnérabilités Critiques :** Correction sous **48 heures**.
   - **Vulnérabilités Élevées :** Correction sous **14 jours**.
   - **Vulnérabilités Moyennes / Faibles :** Correction lors du sprint suivant.
2. **Scan continu :** Réalisation d'un audit de sécurité automatisé via **ƉEƉE** à chaque mise en production majeure.
{"3. **Alerte :** Des vulnérabilités de sévérité élevée ou critique sont actuellement détectées et doivent faire l'objet d'un correctif immédiat." if has_cve_issue else ""}

---

## 7. Procédure de Réaction en Cas d'Incident

En cas de suspicion d'intrusion, de fuite de données ou de compromission :
1. **Isolation :** Isoler le serveur ou le compte compromis du réseau sans éteindre la machine (pour préserver les preuves en mémoire RAM).
2. **Notification :** Alerter le Responsable de la Sécurité (RSSI / DSI) dans un délai maximal de **2 heures**.
3. **Révocation :** Révoquer immédiatement l'ensemble des clés d'API, certificats et sessions actives.
4. **Analyse Post-Mortem :** Rédaction d'un rapport d'incident identifiant la cause racine et les actions correctives.

---

**Approuvé pour {platform_name}**  
*Généré automatiquement par la plateforme de cyberdéfense intelligente ƉEƉE.*
"""
    return doc
