from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    redis_url: str = "redis://127.0.0.1:6379/0"
    internal_service_token: str = "dev-engine-token-change-me"
    mistral_api_key: str = ""
    engine_host: str = "127.0.0.1"
    engine_port: int = 8001
    # TTL Redis des jobs de scan (résultats + progression).
    scan_job_ttl_seconds: int = 60 * 60 * 6


@lru_cache
def get_settings() -> Settings:
    return Settings()
