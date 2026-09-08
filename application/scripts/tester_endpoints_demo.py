"""Script de test automatisé validant tous les endpoints de démonstration ƉEƉE."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./dede_demo.db"
os.environ["JWT_SECRET"] = "secret_de_test_demo_2026"

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_flux_complet():
    print("[TEST] 1. Test /health...")
    r = client.get("/health")
    assert r.status_code == 200, f"Health failed: {r.text}"
    print("   -> OK :", r.json())

    print("[TEST] 2. Connexion avec le compte démo...")
    r = client.post(
        "/auth/login",
        json={"email": "demo@dede.app", "password": "DedeDemo2026!"},
    )
    assert r.status_code == 200, f"Login failed: {r.text}"
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("   -> OK : Token JWT obtenu avec succès.")

    print("[TEST] 3. Liste des plateformes (/platforms)...")
    r = client.get("/platforms", headers=headers)
    assert r.status_code == 200, f"Platforms failed: {r.text}"
    plateformes = r.json()
    assert len(plateformes) >= 3
    print(f"   -> OK : {len(plateformes)} plateformes trouvées.")

    print("[TEST] 4. Liste des audits (/audits)...")
    r = client.get("/audits", headers=headers)
    assert r.status_code == 200, f"Audits failed: {r.text}"
    audits = r.json()
    assert len(audits) >= 3
    print(f"   -> OK : {len(audits)} audits trouvés.")
    audit_id = audits[0]["id"]

    print("[TEST] 5. Statistiques du Dashboard (/statistiques/dashboard)...")
    r = client.get("/statistiques/dashboard", headers=headers)
    assert r.status_code == 200, f"Dashboard stats failed: {r.text}"
    stats = r.json()
    print("   -> OK : Score moyen =", stats["score_moyen"], "| Vulnérabilités =", stats["total_vulnerabilites"])
    print("      Répartition sévérités :", stats["repartition_severite"])

    print("[TEST] 6. Historique des scores (/statistiques/historique)...")
    r = client.get("/statistiques/historique", headers=headers)
    assert r.status_code == 200, f"Historique failed: {r.text}"
    historique = r.json()["historique"]
    print(f"   -> OK : {len(historique)} points d'historique disponibles pour les graphiques.")

    print(f"[TEST] 7. Consultation du rapport #{audit_id} (/reports/{audit_id})...")
    r = client.get(f"/reports/{audit_id}", headers=headers)
    assert r.status_code == 200, f"Report failed: {r.text}"
    rapport = r.json()
    print(f"   -> OK : Score = {rapport['score']}/100 | Risque = {rapport['risk_level']}")
    print(f"      Constats = {len(rapport['findings'])} | Recommandations = {len(rapport['recommendations'])}")

    print(f"[TEST] 8. Génération de la Politique PSSI (/reports/{audit_id}/policy)...")
    r = client.get(f"/reports/{audit_id}/policy", headers=headers)
    assert r.status_code == 200, f"Policy failed: {r.text}"
    policy = r.json()
    print(f"   -> OK : PSSI générée ({len(policy['pssi_markdown'])} caractères)")

    print(f"[TEST] 9. Génération du lien de partage public (/reports/{audit_id}/share)...")
    r = client.post(f"/reports/{audit_id}/share", headers=headers)
    assert r.status_code == 200, f"Share failed: {r.text}"
    share_data = r.json()
    public_token = share_data["public_token"]
    print(f"   -> OK : Lien public = {share_data['public_url']}")

    print(f"[TEST] 10. Consultation publique sans authentification (/reports/public/{public_token})...")
    r_public = client.get(f"/reports/public/{public_token}")
    assert r_public.status_code == 200, f"Public report failed: {r_public.text}"
    print(f"   -> OK : Rapport public accessible en lecture seule.")

    print(f"[TEST] 11. Téléchargement du PDF (/reports/{audit_id}/pdf)...")
    r_pdf = client.get(f"/reports/{audit_id}/pdf", headers=headers)
    assert r_pdf.status_code == 200, f"PDF failed: {r_pdf.text}"
    assert r_pdf.headers["content-type"] == "application/pdf"
    print(f"   -> OK : PDF ReportLab généré avec succès ({len(r_pdf.content)} octets).")

    print(f"[TEST] 12. Question au Chatbot IA (/chatbot/{audit_id})...")
    r_chat = client.post(
        f"/chatbot/{audit_id}",
        headers=headers,
        json={"question": "Comment corriger le fichier .env exposé ?"},
    )
    assert r_chat.status_code == 200, f"Chatbot failed: {r_chat.text}"
    answer = r_chat.json()["answer"]
    assert len(answer) > 10
    print(f"   -> OK : Réponse de l'assistant SOC IA obtenue ({len(answer)} caractères) :")
    print(f"      « {answer[:120]}... »")

    print("\n" + "=" * 60)
    print("TOUS LES 12 TESTS DE DÉMONSTRATION SONT VALIDÉS AVEC SUCCÈS !")
    print("=" * 60)


if __name__ == "__main__":
    test_flux_complet()
