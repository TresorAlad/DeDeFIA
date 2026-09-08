"""Tests d'extraction de l'export ZIP agent."""

from __future__ import annotations

import json
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.runner import get_export  # noqa: E402


def test_get_export_from_zip(tmp_path: Path | None = None) -> None:
    base = Path(tempfile.mkdtemp())
    runs = base / "dede_runs"
    run = runs / "audit-test"
    run.mkdir(parents=True)

    zip_path = run / "export.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr(
            "penetration_test_report.md",
            "# Report\n\nEnglish summary of findings.\n",
        )
        archive.writestr(
            "Vulnérabilités/vuln1.json",
            json.dumps(
                {
                    "id": "V-1",
                    "title": "Open admin panel",
                    "severity": "high",
                    "description": "Admin panel exposed",
                }
            ),
        )
        archive.writestr(
            "Vulnérabilités/list.json",
            json.dumps(
                [
                    {
                        "id": "V-2",
                        "title": "Weak TLS",
                        "severity": "medium",
                        "description": "TLS 1.0",
                    }
                ]
            ),
        )

    class Settings:
        runs_dir = runs

    with patch("app.runner.get_settings", return_value=Settings()):
        export = get_export("audit-test")

    assert export["source"] == "zip"
    assert export["zip_name"] == "export.zip"
    assert "English summary" in export["markdown"]
    ids = [v.get("id") for v in export["vulnerabilities"] if isinstance(v, dict)]
    assert "V-1" in ids
    assert "V-2" in ids


def test_get_export_legacy() -> None:
    base = Path(tempfile.mkdtemp())
    runs = base / "dede_runs"
    run = runs / "audit-legacy"
    run.mkdir(parents=True)
    (run / "vulnerabilities.json").write_text(
        json.dumps([{"id": "L1", "title": "x", "severity": "low"}]),
        encoding="utf-8",
    )
    (run / "penetration_test_report.md").write_text(
        "Legacy EN report line.\n",
        encoding="utf-8",
    )

    class Settings:
        runs_dir = runs

    with patch("app.runner.get_settings", return_value=Settings()):
        export = get_export("audit-legacy")

    assert export["source"] == "legacy_files"
    assert export["vulnerabilities"][0]["id"] == "L1"
    assert "Legacy EN" in export["markdown"]


if __name__ == "__main__":
    test_get_export_from_zip()
    test_get_export_legacy()
    print("OK")
