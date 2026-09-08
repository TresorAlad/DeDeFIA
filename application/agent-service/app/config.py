"""Configuration du microservice agent-service (moteur dede-agent multi-agents)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_workspace() -> str:
    """Racine du projet où se trouve `dede_runs/` (répertoire de travail du CLI)."""
    cwd = Path.cwd()
    for candidate in (cwd, cwd.parent, cwd.parent.parent, Path.home() / "dede-agent"):
        if (candidate / "dede_runs").is_dir():
            return str(candidate)
    return str(cwd)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    host: str = Field(default="127.0.0.1", alias="AGENT_SERVICE_HOST")
    port: int = Field(default=8002, alias="AGENT_SERVICE_PORT")
    # Jeton partagé avec le backend (auth inter-services).
    internal_service_token: str = Field(
        default="dev-agent-token-change-me",
        alias="INTERNAL_SERVICE_TOKEN",
    )
    # Interpréteur Python du venv dede-agent (CLI + projection du transcript).
    agent_python: str = Field(
        default=os.path.expanduser("~/.local/share/dede-agent/venv/bin/python"),
        alias="DEDE_AGENT_PYTHON",
    )
    # Répertoire de travail du CLI : contient dede_runs/.
    workspace: str = Field(default_factory=_default_workspace, alias="DEDE_WORKSPACE")
    # Temps max d'attente d'un run en secondes (défaut 2 h).
    max_wait_seconds: int = Field(default=7200, alias="MAX_WAIT_SECONDS")
    # Intervalle de polling par défaut conseillé au backend (secondes).
    poll_interval: float = Field(default=3.0, alias="POLL_INTERVAL")
    # Plafond budgétaire par run (USD), transmis à dede-agent via --max-budget-usd.
    # Configurable dans le .env via DEDE_MAX_BUDGET (défaut : 1 $).
    max_budget_usd: float | None = Field(default=1.0, alias="DEDE_MAX_BUDGET")
    # Mode test : DEDE_SKIP_AUTH=1 est propagé au CLI dede-agent, qui n'exige
    # alors aucune preuve d'autorisation sur la cible scannée.
    skip_auth: bool = Field(default=False, alias="DEDE_SKIP_AUTH")
    # Image sandbox dédiée aux agents. Définie explicitement pour que le CLI
    # l'utilise toujours (indépendamment de l'environnement du shell hôte).
    dede_image: str = Field(default="dede-sandbox:1.3.0", alias="DEDE_IMAGE")

    @property
    def runs_dir(self) -> Path:
        return Path(self.workspace) / "dede_runs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
