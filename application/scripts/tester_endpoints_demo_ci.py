"""Tests CI backend : parcours demo sans chatbot Mistral (pas de cle API requise)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./dede_ci_test.db")
os.environ.setdefault("JWT_SECRET", "ci-test-secret")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json().get("status") == "ok"


def test_demo_login_and_reports() -> None:
    login = client.post(
        "/auth/login",
        json={"email": "demo@dede.app", "password": "DedeDemo2026!"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    platforms = client.get("/platforms", headers=headers)
    assert platforms.status_code == 200
    items = platforms.json()
    assert len(items) >= 1

    reports = client.get("/reports", headers=headers)
    assert reports.status_code == 200
    audit_list = reports.json()
    assert len(audit_list) >= 1

    audit_id = audit_list[0]["id"]
    report = client.get(f"/reports/{audit_id}", headers=headers)
    assert report.status_code == 200
    body = report.json()
    assert "score" in body
    assert "findings" in body

    pdf = client.get(f"/reports/{audit_id}/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"


if __name__ == "__main__":
    test_health()
    test_demo_login_and_reports()
    print("Tests CI backend OK")
