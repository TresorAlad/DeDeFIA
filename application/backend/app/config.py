from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/dede"
    redis_url: str = "redis://127.0.0.1:6379/0"
    mistral_api_key: str = ""
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    # Session utilisateur : expiration après N minutes d'inactivité.
    # Le middleware prolonge le jeton à chaque requête authentifiée (fenêtre glissante).
    access_token_expire_minutes: int = 15
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Profil d'exécution. L'auto-vérification de propriété n'est autorisée
    # qu'en "development" (jamais en production).
    environment: str = "production"
    # Bascule de démo locale uniquement : valider une plateforme sans preuve
    # de propriété. Ignorée si environment != development.
    allow_dev_auto_verify: bool = False
    # Mode test : POST /auth/demo-login crée un compte démo sans mot de passe
    # (bouton « Connexion démo » sur la page de connexion).
    allow_dev_auto_login: bool = False
    demo_user_email: str = "demo@dede.local"
    # Emails de l'équipe ƉEƉE autorisés à contourner la preuve de propriété
    # (séparés par des virgules). Source de vérité du bypass en production.
    team_ownership_bypass_emails: str = ""
    # Microservice engine (scanners + IA).
    engine_url: str = "http://127.0.0.1:8001"
    internal_service_token: str = "dev-engine-token-change-me"
    # Microservice agent-service (dede-agent multi-agents).
    dede_agent_url: str = "http://127.0.0.1:8002"
    dede_agent_token: str = "dev-agent-token-change-me"
    # Liste des moteurs d'audit autorisés ("scanners", "agents").
    audit_engines: str = "scanners,agents"
    # Planification des audits (intervalle en minutes entre deux vérifications).
    scheduler_interval_minutes: int = 5
    scheduler_enabled: bool = False
    retention_days: int = 365
    frontend_base_url: str = "https://dede.techmentors.dev"
    # URL publique de l'API (badge SVG, CI). Par défaut : frontend + /api.
    api_public_url: str = ""
    # SMTP (optionnel) : alertes e-mail après audit.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    email_from: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def audit_engines_list(self) -> list[str]:
        return [e.strip() for e in self.audit_engines.split(",") if e.strip()]

    @property
    def is_development(self) -> bool:
        return self.environment.strip().lower() in {"development", "dev", "local"}

    @property
    def team_bypass_email_set(self) -> set[str]:
        return {
            email.strip().lower()
            for email in self.team_ownership_bypass_emails.split(",")
            if email.strip()
        }

    @property
    def auto_verify_enabled(self) -> bool:
        """Auto-vérification de propriété : strictement réservée au développement local."""
        return self.is_development and self.allow_dev_auto_verify

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.smtp_host.strip() and self.email_from.strip())

    @property
    def resolved_api_public_url(self) -> str:
        if self.api_public_url.strip():
            return self.api_public_url.rstrip("/")
        return f"{self.frontend_base_url.rstrip('/')}/api"


@lru_cache
def get_settings() -> Settings:
    return Settings()
