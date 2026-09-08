"""Client HTTP vers le microservice agent-service (moteur dede-agent multi-agents)."""

from __future__ import annotations

from contextlib import contextmanager
import time
from typing import Any

import httpx

from app.config import get_settings


class AgentServiceError(RuntimeError):
    """Erreur d'appel au microservice agent-service."""


class AgentServiceCancelled(AgentServiceError):
    """Le run agent a été annulé."""


class DedeAgentClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.dede_agent_url.rstrip("/")
        self.token = settings.dede_agent_token
        self._headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    @contextmanager
    def _client(self, timeout: float):
        try:
            with httpx.Client(
                base_url=self.base_url,
                headers=self._headers,
                timeout=timeout,
            ) as client:
                yield client
        except httpx.HTTPError as exc:
            raise AgentServiceError(
                f"Erreur de communication avec le microservice dede-agent : {exc}"
            ) from exc

    def health(self) -> dict[str, Any]:
        with self._client(timeout=5.0) as client:
            response = client.get("/health")
            response.raise_for_status()
            return response.json()

    def start_audit(
        self,
        *,
        target: str,
        scan_mode: str = "standard",
        auth_token: str = "",
        run_name: str | None = None,
        audit_id: int | None = None,
    ) -> tuple[str, int | None]:
        """Lance un run dede-agent. Retourne (run_name, pid)."""
        with self._client(timeout=30.0) as client:
            response = client.post(
                "/v1/audits",
                json={
                    "audit_id": audit_id,
                    "target": target,
                    "scan_mode": scan_mode,
                    "auth_token": auth_token,
                    "run_name": run_name,
                },
            )
            if response.status_code >= 400:
                raise AgentServiceError(
                    f"Lancement audit agent refusé : {response.status_code} {response.text}"
                )
            data = response.json()
            run = data.get("run_name")
            if not run:
                raise AgentServiceError("Réponse agent-service sans run_name")
            pid = data.get("pid")
            return str(run), pid if isinstance(pid, int) else None

    def get_audit(self, run_name: str) -> dict[str, Any]:
        with self._client(timeout=30.0) as client:
            response = client.get(f"/v1/audits/{run_name}")
            if response.status_code == 404:
                raise AgentServiceError(f"Run introuvable : {run_name}")
            if response.status_code >= 400:
                raise AgentServiceError(f"Statut run : {response.status_code} {response.text}")
            data = response.json()
            if not isinstance(data, dict):
                raise AgentServiceError("Réponse statut invalide")
            return data

    def wait_audit(
        self,
        run_name: str,
        *,
        poll_interval: float = 3.0,
        on_progress: Any | None = None,
        max_wait_seconds: float = 7200.0,
        startup_grace_seconds: float = 180.0,
    ) -> dict[str, Any]:
        """Attend la fin du run agent. Retourne le statut final. Lève en cas d'échec.

        Pendant ``startup_grace_seconds``, un 404 « Run introuvable » est toléré :
        le CLI dede-agent peut mettre quelques secondes à écrire ``run.json``
        après le POST /v1/audits (course au démarrage).
        """
        deadline = time.monotonic() + max_wait_seconds
        startup_deadline = time.monotonic() + max(0.0, startup_grace_seconds)
        last_agents = -1
        seen_run = False

        while time.monotonic() < deadline:
            try:
                status_payload = self.get_audit(run_name)
                seen_run = True
            except AgentServiceError as exc:
                message = str(exc).lower()
                # Course au démarrage : le run n'existe pas encore côté agent-service.
                if (
                    not seen_run
                    and "introuvable" in message
                    and time.monotonic() < startup_deadline
                ):
                    if on_progress:
                        on_progress("agents", "Initialisation des agents IA")
                    time.sleep(poll_interval)
                    continue
                raise

            status = str(status_payload.get("status") or "")
            finished = bool(status_payload.get("finished"))

            # Progression : on remonte l'étape courante des agents au backend.
            if on_progress and not finished:
                transcript = self.get_transcript(run_name).get("agents") or []
                count = len(transcript)
                if count != last_agents:
                    last_agents = count
                    on_progress(
                        "agents",
                        f"{count} agent(s) en orchestration"
                        if count
                        else "Démarrage des agents",
                    )

            if finished:
                if status in {"completed", "stopped"}:
                    return status_payload
                if status == "cancelled":
                    raise AgentServiceCancelled("Run agent annulé")
                err = status_payload.get("error") or f"Run terminé avec statut {status}"
                raise AgentServiceError(str(err))

            time.sleep(poll_interval)

        raise AgentServiceError(f"Timeout d'attente du run agent ({int(max_wait_seconds)} s)")

    def get_transcript(self, run_name: str) -> dict[str, Any]:
        """Graphe d'orchestration : {agents, events}."""
        with self._client(timeout=45.0) as client:
            response = client.get(f"/v1/audits/{run_name}/transcript")
            if response.status_code >= 400:
                return {"agents": [], "events": []}
            data = response.json()
            return data if isinstance(data, dict) else {"agents": [], "events": []}

    def get_vulnerabilities(self, run_name: str) -> list[Any]:
        with self._client(timeout=30.0) as client:
            response = client.get(f"/v1/audits/{run_name}/vulnerabilities")
            if response.status_code >= 400:
                return []
            data = response.json()
            vulns = data.get("vulnerabilities") if isinstance(data, dict) else None
            return vulns if isinstance(vulns, list) else []

    def get_report(self, run_name: str) -> dict[str, Any]:
        with self._client(timeout=30.0) as client:
            response = client.get(f"/v1/audits/{run_name}/report")
            if response.status_code >= 400:
                return {"markdown": "", "sarif": ""}
            data = response.json()
            return data if isinstance(data, dict) else {"markdown": "", "sarif": ""}

    def get_export(self, run_name: str) -> dict[str, Any]:
        """Export post-audit (ZIP ou fichiers legacy) : markdown + vulnérabilités."""
        with self._client(timeout=60.0) as client:
            response = client.get(f"/v1/audits/{run_name}/export")
            if response.status_code >= 400:
                # Fallback soft : tenter les endpoints legacy séparés.
                return {
                    "markdown": self.get_report(run_name).get("markdown") or "",
                    "vulnerabilities": self.get_vulnerabilities(run_name),
                    "zip_name": None,
                    "source": "legacy_files",
                }
            data = response.json()
            if not isinstance(data, dict):
                return {
                    "markdown": "",
                    "vulnerabilities": [],
                    "zip_name": None,
                    "source": "legacy_files",
                }
            vulns = data.get("vulnerabilities")
            return {
                "markdown": data.get("markdown") or "",
                "vulnerabilities": vulns if isinstance(vulns, list) else [],
                "zip_name": data.get("zip_name"),
                "source": data.get("source") or "legacy_files",
                "sarif": data.get("sarif") or "",
            }

    def cancel_audit(self, run_name: str) -> bool:
        with self._client(timeout=15.0) as client:
            response = client.post(f"/v1/audits/{run_name}/cancel")
            if response.status_code >= 400:
                raise AgentServiceError(
                    f"Annulation run agent refusée : {response.status_code} {response.text}"
                )
            data = response.json()
            return bool(data.get("cancelled")) if isinstance(data, dict) else False


def get_dede_agent_client() -> DedeAgentClient:
    return DedeAgentClient()
