"""Point d'entrée FastAPI du microservice engine (scanners + IA)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import FastAPI

# application/ (parent de engine/) doit être sur le PYTHONPATH pour importer
# les packages scanners/ et ai/ sans duplication.
APP_ROOT = Path(__file__).resolve().parents[2]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))
ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from app.config import get_settings
from app.routers import ai as ai_router
from app.routers import scan as scan_router

settings = get_settings()
# Les modules ai/* lisent MISTRAL_API_KEY via os.getenv.
if settings.mistral_api_key and not os.environ.get("MISTRAL_API_KEY"):
    os.environ["MISTRAL_API_KEY"] = settings.mistral_api_key

app = FastAPI(
    title="ƉEƉE Engine",
    description="Microservice scanners + IA pour ƉEƉE",
    version="1.0.0",
)

app.include_router(scan_router.router)
app.include_router(ai_router.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "dede-engine"}
