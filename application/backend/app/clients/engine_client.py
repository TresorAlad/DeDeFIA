"""Client HTTP vers le microservice engine (scanners + IA)."""

from __future__ import annotations

from contextlib import contextmanager
import time
from typing import Any

import httpx

from app.config import get_settings


class EngineError(RuntimeError):
    """Erreur d'appel au microservice engine."""


class EngineCancelled(EngineError):
    """Le scan engine a été annulé."""


class EngineClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.engine_url.rstrip("/")
        self.token = settings.internal_service_token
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
            raise EngineError(f"Erreur de communication avec le microservice engine : {exc}") from exc

    def health(self) -> dict[str, Any]:
        with self._client(timeout=5.0) as client:
            response = client.get("/health")
            response.raise_for_status()
            return response.json()

    def start_scan(self, audit_id: int, domain: str, url: str, scan_profile: str = "standard") -> str:
        with self._client(timeout=30.0) as client:
            response = client.post(
                "/v1/scans",
                json={
                    "audit_id": audit_id,
                    "domain": domain,
                    "url": url,
                    "scan_profile": scan_profile,
                },
            )
            if response.status_code >= 400:
                raise EngineError(
                    f"Démarrage scan refusé : {response.status_code} {response.text}"
                )
            data = response.json()
            job_id = data.get("job_id")
            if not job_id:
                raise EngineError("Réponse engine sans job_id")
            return str(job_id)

    def get_scan(self, job_id: str) -> dict[str, Any]:
        with self._client(timeout=30.0) as client:
            response = client.get(f"/v1/scans/{job_id}")
            if response.status_code == 404:
                raise EngineError(f"Job introuvable : {job_id}")
            if response.status_code >= 400:
                raise EngineError(f"Statut scan : {response.status_code} {response.text}")
            data = response.json()
            if not isinstance(data, dict):
                raise EngineError("Réponse statut invalide")
            return data

    def wait_scan(
        self,
        job_id: str,
        *,
        poll_interval: float = 2.0,
        on_progress: Any | None = None,
        max_wait_seconds: float = 7200.0,
    ) -> dict[str, Any]:
        """Attend la fin du scan. Retourne raw_json. Lève EngineError si échec."""
        deadline = time.monotonic() + max_wait_seconds
        last_step: str | None = None
        last_detail: str | None = None

        while time.monotonic() < deadline:
            status_payload = self.get_scan(job_id)
            status = str(status_payload.get("status") or "")
            step = status_payload.get("progress_step")
            detail = status_payload.get("progress_detail")

            if on_progress and (step != last_step or detail != last_detail):
                if step == "failed":
                    on_progress("failed", detail)
                elif isinstance(step, str) and step:
                    on_progress(step, detail if isinstance(detail, str) else None)
                last_step = step if isinstance(step, str) else last_step
                last_detail = detail if isinstance(detail, str) else last_detail

            if status == "completed":
                raw = status_payload.get("raw_json")
                if not isinstance(raw, dict):
                    raise EngineError("Scan terminé sans raw_json")
                return raw

            if status == "cancelled":
                raise EngineCancelled("Scan annulé")

            if status == "failed":
                err = status_payload.get("error") or detail or "Scan échoué"
                raise EngineError(str(err))

            time.sleep(poll_interval)

        raise EngineError(f"Timeout d'attente du scan ({int(max_wait_seconds)} s)")

    def cancel_scan(self, audit_id: int) -> dict[str, Any]:
        with self._client(timeout=15.0) as client:
            response = client.post(f"/v1/scans/by-audit/{audit_id}/cancel")
            if response.status_code >= 400:
                raise EngineError(
                    f"Annulation scan refusée : {response.status_code} {response.text}"
                )
            data = response.json()
            return data if isinstance(data, dict) else {"cancelled": False}

    def score(self, scan_json: dict[str, Any]) -> dict[str, Any]:
        with self._client(timeout=60.0) as client:
            response = client.post("/v1/score", json={"scan_json": scan_json})
            if response.status_code >= 400:
                raise EngineError(f"Score refusé : {response.status_code} {response.text}")
            data = response.json()
            if not isinstance(data, dict):
                raise EngineError("Réponse score invalide")
            return data

    def analyze(self, scan_json: dict[str, Any]) -> dict[str, Any]:
        with self._client(timeout=120.0) as client:
            response = client.post("/v1/analyze", json={"scan_json": scan_json})
            if response.status_code >= 400:
                raise EngineError(f"Analyse refusée : {response.status_code} {response.text}")
            data = response.json()
            if not isinstance(data, dict):
                raise EngineError("Réponse analyse invalide")
            return data

    def chat(self, question: str, report_context: dict[str, Any]) -> str:
        with self._client(timeout=90.0) as client:
            response = client.post(
                "/v1/chat",
                json={"question": question, "report_context": report_context},
            )
            if response.status_code >= 400:
                raise EngineError(f"Chat refusé : {response.status_code} {response.text}")
            data = response.json()
            answer = data.get("answer") if isinstance(data, dict) else None
            if not isinstance(answer, str):
                raise EngineError("Réponse chat invalide")
            return answer

    def validate_host(self, hostname: str) -> tuple[bool, str | None]:
        with self._client(timeout=15.0) as client:
            response = client.post("/v1/validate-host", json={"hostname": hostname})
            if response.status_code >= 400:
                raise EngineError(
                    f"Validation hôte refusée : {response.status_code} {response.text}"
                )
            data = response.json()
            safe = bool(data.get("safe")) if isinstance(data, dict) else False
            reason = data.get("reason") if isinstance(data, dict) else None
            return safe, reason if isinstance(reason, str) else None


def get_engine_client() -> EngineClient:
    return EngineClient()
