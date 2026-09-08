"""Supervision du CLI dede-agent : spawn, suivi des runs, transcript, annulation.

Le microservice ne réimplémente rien : il délègue au CLI ``dede`` installé dans le
venv ``DEDE_AGENT_PYTHON`` et projette les données de run via le module partagé
``dede.interface.viewer.transcript`` (même projection que le TUI et le viewer web).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

from app.config import get_settings

_TERMINAL_STATUSES = {"completed", "stopped", "failed", "interrupted"}

# Procès démarrés par ce service : run_name -> subprocess.Popen
_ACTIVE_PROCESSES: dict[str, subprocess.Popen] = {}
_PROCESSES_LOCK = threading.Lock()

# Cache court du transcript (le front poll toutes les 2 s ; projeter le
# transcript spawn un interpréteur Python — on ne le fait pas à chaque poll).
_TRANSCRIPT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_TRANSCRIPT_CACHE_TTL = 2.0
_TRANSCRIPT_LOCK = threading.Lock()

_TRANSCRIPT_SCRIPT = """
import json
import sys
from pathlib import Path

from dede.interface.viewer.transcript import build_run_state

print(json.dumps(build_run_state(Path(sys.argv[1]))))
"""


def _runs_dir() -> Path:
    return get_settings().runs_dir


_RUN_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]+$")


def _validate_run_name(run_name: str) -> str:
    if not run_name or not _RUN_NAME_RE.match(run_name):
        raise ValueError(
            "run_name invalide : seuls lettres, chiffres, tirets et underscores sont autorisés"
        )
    return run_name


def _run_dir(run_name: str) -> Path:
    _validate_run_name(run_name)
    base = _runs_dir()
    candidate = base / run_name
    # Anti-tentative de traversée de chemin (défense en profondeur).
    if base.resolve() not in candidate.resolve().parents and candidate.resolve() != base.resolve():
        raise ValueError("run_name invalide")
    return candidate


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


# --------------------------------------------------------------------------- #
# Lancement / supervision
# --------------------------------------------------------------------------- #


def launch_audit(
    *,
    target: str,
    scan_mode: str = "standard",
    auth_token: str = "",
    run_name: str | None = None,
) -> tuple[str, int | None]:
    """Spawne le CLI dede-agent en arrière-plan. Retourne (run_name, pid)."""
    settings = get_settings()
    python_bin = Path(settings.agent_python)
    if not python_bin.is_file():
        raise RuntimeError(
            f"Interpréteur dede-agent introuvable : {python_bin}. "
            "Vérifiez DEDE_AGENT_PYTHON (venv dede-agent)."
        )

    if not run_name:
        import uuid

        run_name = f"audit-{uuid.uuid4().hex[:6]}"
    _validate_run_name(run_name)

    args = [
        str(python_bin),
        "-m",
        "dede.interface.main",
        "--target",
        target,
        "--scan-mode",
        scan_mode,
        "--non-interactive",
    ]
    if auth_token and not settings.skip_auth:
        args += ["--auth-token", auth_token]

    # Plafond budgétaire du run (USD) — DEDE_MAX_BUDGET dans le .env.
    if settings.max_budget_usd is not None and settings.max_budget_usd > 0:
        args += ["--max-budget-usd", f"{settings.max_budget_usd:g}"]

    env = {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        "DEDE_RUN_NAME": run_name,
        # Image sandbox déterministe (pas d'héritage du shell hôte).
        "DEDE_IMAGE": settings.dede_image,
    }
    # Mode test : bypass de la vérification d'autorisation côté cible.
    if settings.skip_auth:
        env["DEDE_SKIP_AUTH"] = "1"

    workspace = Path(settings.workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    log_path = workspace / f"{run_name}.agent.log"

    with open(log_path, "ab") as log_file:
        proc = subprocess.Popen(
            args,
            cwd=str(workspace),
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    with _PROCESSES_LOCK:
        _ACTIVE_PROCESSES[run_name] = proc

    return run_name, proc.pid


def cancel_audit(run_name: str) -> bool:
    """Termine le process du run s'il est encore actif. Retourne True si tué."""
    with _PROCESSES_LOCK:
        proc = _ACTIVE_PROCESSES.pop(run_name, None)
    if proc is None or proc.poll() is not None:
        return False
    try:
        import signal

        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        proc.terminate()
    return True


# --------------------------------------------------------------------------- #
# Lecture des runs
# --------------------------------------------------------------------------- #


def list_runs() -> list[dict[str, Any]]:
    base = _runs_dir()
    if not base.is_dir():
        return []
    runs: list[dict[str, Any]] = []
    for entry in sorted(base.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not entry.is_dir():
            continue
        record = _load_json(entry / "run.json", None)
        if not isinstance(record, dict):
            continue
        runs.append(
            {
                "run_name": entry.name,
                "status": record.get("status"),
                "finished": _is_finished(record),
                "target": _primary_target(record),
                "scan_mode": record.get("scan_mode"),
                "start_time": record.get("start_time"),
                "end_time": record.get("end_time"),
                "agents": len(_load_json(entry / ".state" / "agents.json", {}).get("statuses", {})),
            }
        )
    return runs


def get_run_status(run_name: str) -> dict[str, Any] | None:
    """Le run.json brut + drapeaux calculés. None si le run n'existe pas."""
    record = _load_json(_run_dir(run_name) / "run.json", None)
    if not isinstance(record, dict):
        return None
    return {
        "run_name": run_name,
        "status": record.get("status"),
        "finished": _is_finished(record),
        "target": _primary_target(record),
        "scan_mode": record.get("scan_mode"),
        "start_time": record.get("start_time"),
        "end_time": record.get("end_time"),
        "error": record.get("error"),
        "run": record,
    }


def get_transcript(run_name: str) -> dict[str, Any]:
    """Agents + événements via la projection partagée du viewer dede-agent.

    Mise en cache courte (2 s) : le front poll le transcript pendant le run et
    la projection spawn un interpréteur Python, on évite de le faire à chaque poll.
    """
    _validate_run_name(run_name)

    with _TRANSCRIPT_LOCK:
        cached = _TRANSCRIPT_CACHE.get(run_name)
        if cached and time.monotonic() - cached[0] < _TRANSCRIPT_CACHE_TTL:
            return cached[1]

    settings = get_settings()
    python_bin = Path(settings.agent_python)
    if not python_bin.is_file():
        return {"agents": [], "events": []}
    try:
        completed = subprocess.run(
            [
                str(python_bin),
                "-c",
                _TRANSCRIPT_SCRIPT,
                str(_run_dir(run_name)),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
        if completed.returncode != 0:
            return {"agents": [], "events": []}
        data = json.loads(completed.stdout.strip() or "{}")
        data = data if isinstance(data, dict) else {}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        data = {"agents": [], "events": []}

    with _TRANSCRIPT_LOCK:
        _TRANSCRIPT_CACHE[run_name] = (time.monotonic(), data)
    return data


def get_vulnerabilities(run_name: str) -> list[Any]:
    data = _load_json(_run_dir(run_name) / "vulnerabilities.json", [])
    return data if isinstance(data, list) else []


def get_report(run_name: str) -> dict[str, Any]:
    """Rapport markdown + SARIF (vides tant que le run n'a pas écrit ces fichiers)."""
    run = _run_dir(run_name)
    markdown = ""
    try:
        markdown = (run / "penetration_test_report.md").read_text(encoding="utf-8")
    except OSError:
        pass
    sarif = ""
    try:
        sarif = (run / "findings.sarif").read_text(encoding="utf-8")
    except OSError:
        pass
    return {"markdown": markdown, "sarif": sarif}


# --------------------------------------------------------------------------- #
# Export ZIP (rapport MD racine + dossier vulnérabilités)
# --------------------------------------------------------------------------- #

_VULN_DIR_NAMES = frozenset(
    {
        "vulnerabilite",
        "vulnerabilites",
        "vulnerability",
        "vulnerabilities",
        "vuln",
        "vulns",
    }
)


def _normalize_name(name: str) -> str:
    """Minuscules sans accents pour comparer les noms de dossiers."""
    decomposed = unicodedata.normalize("NFKD", name or "")
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "", ascii_only.lower())


def _find_latest_zip(run_dir: Path) -> Path | None:
    """ZIP le plus récent dans le dossier du run (hors extracted/)."""
    if not run_dir.is_dir():
        return None
    candidates: list[Path] = []
    for path in run_dir.rglob("*.zip"):
        try:
            if "extracted" in path.parts:
                continue
            if path.is_file():
                candidates.append(path)
        except OSError:
            continue
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def _safe_extract_zip(zip_path: Path, dest: Path) -> None:
    """Dézippe en empêchant Zip Slip (chemins hors dest)."""
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(zip_path, "r") as archive:
        for member in archive.infolist():
            target = (dest / member.filename).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise ValueError(f"Entrée ZIP suspecte refusée : {member.filename}")
        archive.extractall(dest)


def _archive_root(extracted: Path) -> Path:
    """Si le ZIP contient un seul dossier racine, l'utiliser comme racine logique."""
    if not extracted.is_dir():
        return extracted
    children = [p for p in extracted.iterdir() if not p.name.startswith(".")]
    if len(children) == 1 and children[0].is_dir():
        return children[0]
    return extracted


def _find_root_markdown(root: Path) -> str:
    """Premier fichier .md à la racine de l'archive (hors sous-dossiers)."""
    md_files = sorted(
        [p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".md"],
        key=lambda p: p.name.lower(),
    )
    for path in md_files:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            continue
    return ""


def _find_vuln_dir(root: Path) -> Path | None:
    for path in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if path.is_dir() and _normalize_name(path.name) in _VULN_DIR_NAMES:
            return path
    return None


def _read_vuln_file(path: Path) -> Any | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"filename": path.name, "content": text}
    if suffix in {".md", ".txt", ".yaml", ".yml", ".sarif"}:
        return {"filename": path.name, "content": text}
    # Autres fichiers texte potentiels.
    if "\0" not in text[:4096]:
        return {"filename": path.name, "content": text[:50000]}
    return None


def _load_vulnerabilities_from_dir(vuln_dir: Path) -> list[Any]:
    vulns: list[Any] = []
    for path in sorted(vuln_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith("."):
            continue
        parsed = _read_vuln_file(path)
        if parsed is None:
            continue
        if isinstance(parsed, list):
            vulns.extend(item for item in parsed if item is not None)
        elif isinstance(parsed, dict):
            # Certains exports regroupent sous une clé "vulnerabilities".
            nested = parsed.get("vulnerabilities")
            if isinstance(nested, list):
                vulns.extend(item for item in nested if item is not None)
            else:
                vulns.append(parsed)
        else:
            vulns.append({"value": parsed})
    return vulns


def get_export(run_name: str) -> dict[str, Any]:
    """Export post-audit : ZIP (MD anglais + dossier vulns) ou fichiers legacy.

    Retourne :
      markdown, vulnerabilities, zip_name, source ("zip" | "legacy_files")
    """
    run = _run_dir(run_name)
    zip_path = _find_latest_zip(run)

    if zip_path is not None:
        extracted = run / "extracted"
        try:
            # Réextraction si le ZIP est plus récent que le dossier extracted.
            need_extract = True
            if extracted.is_dir():
                try:
                    if extracted.stat().st_mtime >= zip_path.stat().st_mtime:
                        need_extract = False
                except OSError:
                    need_extract = True
            if need_extract:
                if extracted.exists():
                    shutil.rmtree(extracted, ignore_errors=True)
                _safe_extract_zip(zip_path, extracted)

            root = _archive_root(extracted)
            markdown = _find_root_markdown(root)
            vuln_dir = _find_vuln_dir(root)
            vulns = _load_vulnerabilities_from_dir(vuln_dir) if vuln_dir else []

            if markdown or vulns:
                return {
                    "markdown": markdown,
                    "vulnerabilities": vulns,
                    "zip_name": zip_path.name,
                    "source": "zip",
                }
        except (OSError, ValueError, zipfile.BadZipFile):
            pass

    # Fallback legacy : fichiers plats du run.
    legacy_report = get_report(run_name)
    return {
        "markdown": legacy_report.get("markdown") or "",
        "vulnerabilities": get_vulnerabilities(run_name),
        "zip_name": None,
        "source": "legacy_files",
        "sarif": legacy_report.get("sarif") or "",
    }


def _is_finished(record: dict[str, Any]) -> bool:
    return record.get("status") in _TERMINAL_STATUSES and bool(record.get("end_time"))


def _primary_target(record: dict[str, Any]) -> str | None:
    targets = record.get("targets_info")
    if isinstance(targets, list):
        for entry in targets:
            if isinstance(entry, dict):
                original = entry.get("original")
                if isinstance(original, str) and original:
                    return original
    return None
