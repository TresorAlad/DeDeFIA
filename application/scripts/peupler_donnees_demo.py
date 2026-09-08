"""Script de peuplement de données de démonstration pour ƉEƉE."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Ajouter backend/ au PYTHONPATH
ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Si DATABASE_URL n'est pas configuré, utiliser SQLite local pour la démo
db_path = (ROOT_DIR / "dede_demo.db").as_posix()
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")

from passlib.context import CryptContext
from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import Audit, Platform, ScanResult, Score, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def peupler_demo() -> None:
    print("[DEDE] Initialisation des tables en base de données...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        # 1. Vérifier si l'utilisateur de démo existe déjà
        user_res = await db.execute(select(User).where(User.email == "demo@dede.app"))
        user = user_res.scalar_one_or_none()

        if user is None:
            print("[DEDE] Création du compte de démonstration (demo@dede.app)...")
            user = User(
                organization_name="AfrikTech Innovations",
                full_name="Directeur Démo ƉEƉE",
                email="demo@dede.app",
                hashed_password=pwd_context.hash("DedeDemo2026!"),
                terms_accepted_at=datetime.now(timezone.utc),
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
        else:
            print(f"[DEDE] Compte démo existant trouvé (ID: {user.id}).")

        # 2. Définition des 3 plateformes de démonstration
        plateformes_data = [
            {
                "name": "Boutique Artisanat Bénin",
                "domain": "boutique-artisanat.bj",
                "url": "https://boutique-artisanat.bj",
                "score": 38.5,
                "risk_level": "Critique",
                "categories": {
                    "configuration": 25.0,
                    "network_exposure": 40.0,
                    "web_security": 30.0,
                    "access_control": 50.0,
                    "data_protection": 45.0,
                },
                "findings": [
                    {
                        "tool": "nuclei",
                        "type": "exposed_env",
                        "severity": "critical",
                        "name": "Fichier .env exposé publiquement",
                        "message": "Le fichier de configuration .env contenant les identifiants de base de données et clés API est accessible en lecture publique.",
                        "matched_at": "https://boutique-artisanat.bj/.env",
                    },
                    {
                        "tool": "nuclei",
                        "type": "cve_vulnerability",
                        "severity": "high",
                        "name": "CVE-2023-45133 - Injection de code (RCE)",
                        "message": "Version vulnérable de composant permettant l'exécution arbitraire de commandes à distance.",
                    },
                    {
                        "tool": "headers",
                        "type": "missing_header",
                        "severity": "medium",
                        "name": "En-tête Content-Security-Policy (CSP) manquant",
                        "message": "Absence de directive CSP, exposant l'application aux attaques par injection de scripts XSS.",
                    },
                    {
                        "tool": "ssl",
                        "type": "weak_cipher",
                        "severity": "medium",
                        "name": "Protocoles TLS obsolètes activés",
                        "message": "Le serveur supporte encore TLS 1.0 et TLS 1.1.",
                    },
                ],
                "summary": "Posture de sécurité très vulnérable nécessitant une intervention immédiate. Un fichier sensible .env est accessible publiquement, révélant des secrets applicatifs.",
                "recommandations": [
                    "Supprimer immédiatement l'accès public au fichier .env et révoquer toutes les clés exposées.",
                    "Appliquer le correctif de sécurité sur le serveur web sous 48 heures.",
                    "Déployer les en-têtes HTTP de sécurité stricts (HSTS, CSP, X-Frame-Options).",
                ],
                "plan_correction": [
                    {"delai": "48h", "action": "Suppression du fichier .env et rotation des mots de passe DB."},
                    {"delai": "2 semaines", "action": "Mise à jour du framework et désactivation des versions TLS 1.0/1.1."},
                    {"delai": "Bonnes pratiques", "action": "Mise en place d'une sauvegarde automatisée 3-2-1."},
                ],
            },
            {
                "name": "Fintech Paiements Afrique",
                "domain": "fintech-afrique.com",
                "url": "https://fintech-afrique.com",
                "score": 74.0,
                "risk_level": "Moyen",
                "categories": {
                    "configuration": 70.0,
                    "network_exposure": 80.0,
                    "web_security": 65.0,
                    "access_control": 85.0,
                    "data_protection": 70.0,
                },
                "findings": [
                    {
                        "tool": "headers",
                        "type": "missing_header",
                        "severity": "medium",
                        "name": "En-tête Strict-Transport-Security (HSTS) incomplet",
                        "message": "La directive HSTS ne couvre pas les sous-domaines (`includeSubDomains` manquant).",
                    },
                    {
                        "tool": "ssl",
                        "type": "expiring_cert",
                        "severity": "medium",
                        "name": "Certificat SSL expirant dans moins de 15 jours",
                        "message": "Le certificat X.509 actuel arrive à expiration le 25 août 2026.",
                    },
                    {
                        "tool": "amass",
                        "type": "exposed_subdomain",
                        "severity": "low",
                        "name": "Sous-domaine dev.fintech-afrique.com indexé",
                        "message": "Un environnement de développement est exposé sur l'espace DNS public.",
                    },
                ],
                "summary": "Bonne posture d'ensemble avec quelques faiblesses sur le renouvellement de certificat et l'exposition d'un sous-domaine de test.",
                "recommandations": [
                    "Renouveler immédiatement le certificat SSL via Let's Encrypt / Certbot.",
                    "Restreindre l'accès au sous-domaine dev aux seules adresses IP autorisées (VPN).",
                    "Compléter la directive HSTS.",
                ],
                "plan_correction": [
                    {"delai": "48h", "action": "Renouvellement du certificat SSL."},
                    {"delai": "2 semaines", "action": "Sécurisation du sous-domaine de pré-production."},
                    {"delai": "Bonnes pratiques", "action": "Mise en place de la surveillance continue des certificats."},
                ],
            },
            {
                "name": "Portail National de Santé",
                "domain": "portail-sante.org",
                "url": "https://portail-sante.org",
                "score": 92.5,
                "risk_level": "Faible",
                "categories": {
                    "configuration": 95.0,
                    "network_exposure": 90.0,
                    "web_security": 90.0,
                    "access_control": 95.0,
                    "data_protection": 90.0,
                },
                "findings": [
                    {
                        "tool": "headers",
                        "type": "info",
                        "severity": "info",
                        "name": "Bannière serveur visible",
                        "message": "L'en-tête Server indique `nginx/1.24.0`. Masquage conseillé.",
                    }
                ],
                "summary": "Excellente robustesse cyber. Les protocoles TLS modernes et les en-têtes de protection sont conformes aux standards internationaux.",
                "recommandations": [
                    "Masquer la version exacte du serveur web dans la configuration Nginx.",
                    "Maintenir la veille sur les vulnérabilités applicatives.",
                ],
                "plan_correction": [
                    {"delai": "2 semaines", "action": "Désactiver `server_tokens` dans Nginx."},
                    {"delai": "Bonnes pratiques", "action": "Re-test bimensuel via ƉEƉE."},
                ],
            },
        ]

        now = datetime.now(timezone.utc)

        for i, p_data in enumerate(plateformes_data):
            # Vérifier si la plateforme existe déjà
            plat_res = await db.execute(
                select(Platform).where(Platform.owner_id == user.id, Platform.domain == p_data["domain"])
            )
            platform = plat_res.scalar_one_or_none()

            if platform is None:
                print(f"[DEDE] Création de la plateforme démo : {p_data['name']} ({p_data['domain']})...")
                platform = Platform(
                    owner_id=user.id,
                    name=p_data["name"],
                    domain=p_data["domain"],
                    url=p_data["url"],
                    verification_status="verified",
                    verification_token=f"dede-verify-demo-{i+1:04d}",
                    created_at=now - timedelta(days=5 - i),
                )
                db.add(platform)
                await db.commit()
                await db.refresh(platform)

            # Vérifier si un audit existe déjà pour cette plateforme
            audit_res = await db.execute(
                select(Audit).where(Audit.platform_id == platform.id)
            )
            audit = audit_res.scalar_one_or_none()

            if audit is None:
                print(f"[DEDE] Création de l'audit et des résultats pour {p_data['domain']} (Score: {p_data['score']})...")
                audit = Audit(
                    platform_id=platform.id,
                    status="completed",
                    public_token=f"demo-share-token-{i+1:04d}",
                    progress_json=[
                        {"key": "surface", "label": "Surface d'attaque", "status": "done"},
                        {"key": "nuclei", "label": "Vulnérabilités Nuclei", "status": "done"},
                        {"key": "ssl", "label": "Analyse TLS/SSL", "status": "done"},
                        {"key": "headers", "label": "En-têtes de sécurité", "status": "done"},
                        {"key": "score", "label": "Score de sécurité", "status": "done"},
                        {"key": "ai", "label": "Analyse IA Mistral", "status": "done"},
                    ],
                    started_at=now - timedelta(days=2 - i, minutes=10),
                    finished_at=now - timedelta(days=2 - i),
                    created_at=now - timedelta(days=2 - i, minutes=12),
                )
                db.add(audit)
                await db.commit()
                await db.refresh(audit)

                # ScanResult
                scan_res = ScanResult(
                    audit_id=audit.id,
                    raw_json={
                        "domain": p_data["domain"],
                        "url": p_data["url"],
                        "surface_hosts": [p_data["domain"]],
                        "nuclei": [f for f in p_data["findings"] if f.get("tool") == "nuclei"],
                        "ssl": {"findings": [f for f in p_data["findings"] if f.get("tool") == "ssl"]},
                        "headers": [f for f in p_data["findings"] if f.get("tool") == "headers"],
                        "amass": [f for f in p_data["findings"] if f.get("tool") == "amass"],
                    },
                    analysis_json={
                        "summary": p_data["summary"],
                        "findings": p_data["findings"],
                        "recommandations": p_data["recommandations"],
                        "plan_correction": p_data["plan_correction"],
                    },
                    summary=p_data["summary"],
                )
                db.add(scan_res)

                # Score
                score_obj = Score(
                    audit_id=audit.id,
                    global_score=p_data["score"],
                    risk_level=p_data["risk_level"],
                    categories=p_data["categories"],
                )
                db.add(score_obj)
                await db.commit()

        print("\n" + "=" * 60)
        print("[SUCCES] Base de demonstration DEDE initialisee avec succes !")
        print("=" * 60)
        print("Identifiants Demo :")
        print("   Email    : demo@dede.app")
        print("   Password : DedeDemo2026!")
        print("\nPlateformes creees :")
        print("   1. Boutique Artisanat (Critique - 38.5/100)")
        print("   2. Fintech Paiements  (Moyen    - 74.0/100)")
        print("   3. Portail de Sante   (Faible   - 92.5/100)")
        print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(peupler_demo())
