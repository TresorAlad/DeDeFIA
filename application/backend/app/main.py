import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import jwt
from sqlalchemy import text

from app.auth import create_access_token
from app.config import get_settings
from app.db import Base, engine, is_sqlite
from app.routers import audits, auth, chatbot, platforms, reports, statistiques, workspaces


async def _ensure_sqlite_column(conn, table: str, column: str, ddl: str) -> None:
    """Ajoute une colonne manquante sur une base SQLite existante."""
    try:
        rows = await conn.execute(text(f"PRAGMA table_info({table})"))
        columns = {row[1] for row in rows.fetchall()}
        if column not in columns:
            await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
    except Exception as exc:  # noqa: BLE001
        print(f"[DEDE] Migration SQLite ignorée ({table}.{column}): {exc}")


async def _db_keepalive(interval: int = 60) -> None:
    """Ping périodique pour empêcher la mise en veille du compute Neon (offre
    serverless) et garder au moins une connexion du pool chaude."""
    while True:
        try:
            await asyncio.sleep(interval)
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except asyncio.CancelledError:
            break
        except Exception:  # noqa: BLE001
            continue


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Création des tables au démarrage
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if not is_sqlite:
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS progress_json JSONB")
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS public_token VARCHAR(64)")
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS engine VARCHAR(20) DEFAULT 'scanners'")
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS agent_run_name VARCHAR(64)")
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS agent_graph JSONB")
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS trigger VARCHAR(20) DEFAULT 'manual'")
                )
                await conn.execute(
                    text("ALTER TABLE users ADD COLUMN IF NOT EXISTS email_alerts_enabled BOOLEAN DEFAULT TRUE")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS schedule_enabled BOOLEAN DEFAULT FALSE")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS schedule_interval VARCHAR(20)")
                )
                await conn.execute(
                    text(
                        "ALTER TABLE platforms ADD COLUMN IF NOT EXISTS schedule_engine VARCHAR(20) DEFAULT 'scanners'"
                    )
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS next_scheduled_at TIMESTAMPTZ")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS alerts_enabled BOOLEAN DEFAULT TRUE")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS ci_token VARCHAR(64)")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS ci_min_score INTEGER DEFAULT 70")
                )
                await conn.execute(
                    text(
                        "ALTER TABLE platforms ADD COLUMN IF NOT EXISTS ci_block_critical BOOLEAN DEFAULT TRUE"
                    )
                )
                await conn.execute(
                    text(
                        "ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS correction_tracking_json JSONB"
                    )
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS scan_profile VARCHAR(20) DEFAULT 'standard'")
                )
                await conn.execute(
                    text("ALTER TABLE audits ADD COLUMN IF NOT EXISTS retention_expires_at TIMESTAMPTZ")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS baseline_audit_id INTEGER")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS webhook_url VARCHAR(512)")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS webhook_secret VARCHAR(255)")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS alert_score_threshold INTEGER")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS data_residency_zone VARCHAR(8)")
                )
                await conn.execute(
                    text("ALTER TABLE platforms ADD COLUMN IF NOT EXISTS workspace_id INTEGER")
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS workspaces (
                            id SERIAL PRIMARY KEY,
                            name VARCHAR(255) NOT NULL,
                            created_by_id INTEGER REFERENCES users(id),
                            created_at TIMESTAMPTZ DEFAULT NOW()
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS workspace_members (
                            id SERIAL PRIMARY KEY,
                            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            role VARCHAR(32) NOT NULL DEFAULT 'reader',
                            joined_at TIMESTAMPTZ DEFAULT NOW(),
                            UNIQUE(workspace_id, user_id)
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS workspace_invites (
                            id SERIAL PRIMARY KEY,
                            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                            email VARCHAR(255) NOT NULL,
                            role VARCHAR(32) NOT NULL DEFAULT 'reader',
                            token VARCHAR(64) NOT NULL UNIQUE,
                            invited_by_id INTEGER NOT NULL REFERENCES users(id),
                            expires_at TIMESTAMPTZ NOT NULL,
                            accepted_at TIMESTAMPTZ,
                            created_at TIMESTAMPTZ DEFAULT NOW()
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS user_privileges (
                            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                            bypass_ownership_verification BOOLEAN,
                            created_at TIMESTAMPTZ DEFAULT NOW(),
                            updated_at TIMESTAMPTZ DEFAULT NOW()
                        )
                        """
                    )
                )
            else:
                # SQLite : migration incrémentale via PRAGMA table_info.
                await _ensure_sqlite_column(conn, "audits", "engine", "VARCHAR(20) DEFAULT 'scanners'")
                await _ensure_sqlite_column(conn, "audits", "agent_run_name", "VARCHAR(64)")
                await _ensure_sqlite_column(conn, "audits", "agent_graph", "JSON")
                await _ensure_sqlite_column(conn, "audits", "trigger", "VARCHAR(20) DEFAULT 'manual'")
                await _ensure_sqlite_column(conn, "users", "email_alerts_enabled", "BOOLEAN DEFAULT 1")
                await _ensure_sqlite_column(conn, "platforms", "schedule_enabled", "BOOLEAN DEFAULT 0")
                await _ensure_sqlite_column(conn, "platforms", "schedule_interval", "VARCHAR(20)")
                await _ensure_sqlite_column(
                    conn, "platforms", "schedule_engine", "VARCHAR(20) DEFAULT 'scanners'"
                )
                await _ensure_sqlite_column(conn, "platforms", "next_scheduled_at", "DATETIME")
                await _ensure_sqlite_column(conn, "platforms", "alerts_enabled", "BOOLEAN DEFAULT 1")
                await _ensure_sqlite_column(conn, "platforms", "ci_token", "VARCHAR(64)")
                await _ensure_sqlite_column(conn, "platforms", "ci_min_score", "INTEGER DEFAULT 70")
                await _ensure_sqlite_column(conn, "platforms", "ci_block_critical", "BOOLEAN DEFAULT 1")
                await _ensure_sqlite_column(conn, "audits", "scan_profile", "VARCHAR(20) DEFAULT 'standard'")
                await _ensure_sqlite_column(conn, "audits", "retention_expires_at", "DATETIME")
                await _ensure_sqlite_column(conn, "platforms", "baseline_audit_id", "INTEGER")
                await _ensure_sqlite_column(conn, "platforms", "webhook_url", "VARCHAR(512)")
                await _ensure_sqlite_column(conn, "platforms", "webhook_secret", "VARCHAR(255)")
                await _ensure_sqlite_column(conn, "platforms", "alert_score_threshold", "INTEGER")
                await _ensure_sqlite_column(conn, "platforms", "data_residency_zone", "VARCHAR(8)")
                await _ensure_sqlite_column(conn, "platforms", "workspace_id", "INTEGER")
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS workspaces (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            name VARCHAR(255) NOT NULL,
                            created_by_id INTEGER REFERENCES users(id),
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS workspace_members (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            role VARCHAR(32) NOT NULL DEFAULT 'reader',
                            joined_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE(workspace_id, user_id)
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS workspace_invites (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                            email VARCHAR(255) NOT NULL,
                            role VARCHAR(32) NOT NULL DEFAULT 'reader',
                            token VARCHAR(64) NOT NULL UNIQUE,
                            invited_by_id INTEGER NOT NULL REFERENCES users(id),
                            expires_at DATETIME NOT NULL,
                            accepted_at DATETIME,
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                    )
                )
                await _ensure_sqlite_column(
                    conn, "scan_results", "correction_tracking_json", "JSON"
                )
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS user_privileges (
                            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                            bypass_ownership_verification BOOLEAN,
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                    )
                )
    except Exception as exc:  # noqa: BLE001
        print(f"[DEDE] Avertissement DB au démarrage: {exc}")

    settings = get_settings()
    if settings.allow_dev_auto_verify and not settings.is_development:
        print(
            "[DEDE] ALERTE: ALLOW_DEV_AUTO_VERIFY est ignoré hors development "
            f"(environment={settings.environment!r})."
        )

    # Aligne les privilèges bypass sur TEAM_OWNERSHIP_BYPASS_EMAILS.
    if settings.team_bypass_email_set:
        try:
            from app.db import SessionLocal
            from app.privileges import sync_team_bypass_privileges

            async with SessionLocal() as db:
                stats = await sync_team_bypass_privileges(db)
            print(
                "[DEDE] Privilèges équipe synchronisés "
                f"(accordés={stats['granted']}, retirés={stats['revoked']}, "
                f"plateformes remises en attente={stats['platforms_reset']})."
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[DEDE] Synchronisation des privilèges équipe échouée: {exc}")

    try:
        from app.db import SessionLocal
        from app.services.workspace_bootstrap import migrate_legacy_workspaces

        async with SessionLocal() as db:
            ws_stats = await migrate_legacy_workspaces(db)
        print(
            "[DEDE] Workspaces migrés "
            f"(créés={ws_stats['workspaces_created']}, plateformes liées={ws_stats['platforms_linked']})."
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[DEDE] Migration workspaces échouée: {exc}")

    keepalive_task = None
    scheduler_task = None
    if not is_sqlite and os.getenv("DB_KEEPALIVE", "true").lower() in ("1", "true", "yes"):
        keepalive_task = asyncio.create_task(_db_keepalive())

    if os.getenv("SCHEDULER_ENABLED", "true").lower() in ("1", "true", "yes"):
        from app.services.scheduler import scheduler_loop

        scheduler_task = asyncio.create_task(scheduler_loop())

    yield

    if scheduler_task is not None:
        scheduler_task.cancel()
    if keepalive_task is not None:
        keepalive_task.cancel()


settings = get_settings()
app = FastAPI(
    title="ƉEƉE Cyber Defense API",
    description="API d'audit et d'amélioration de la cybersécurité assistée par IA",
    version="1.0.0",
    lifespan=lifespan,
)

# Origines exactes (.env) + motifs courants (Vercel preview, sous-domaines).
_CORS_ORIGIN_REGEX = (
    r"https://([a-z0-9-]+\.)*techmentors\.dev"
    r"|https://([a-z0-9-]+\.)*vercel\.app"
    r"|http://(localhost|127\.0\.0\.1):\d+"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=_CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Access-Token"],
)


@app.middleware("http")
async def sliding_session(request: Request, call_next):
    """Prolonge la session à chaque requête authentifiée réussie."""
    response = await call_next(request)
    if response.status_code >= 400:
        return response

    auth_header = request.headers.get("Authorization") or ""
    if not auth_header.startswith("Bearer "):
        return response

    token = auth_header[7:].strip()
    if not token:
        return response

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError:
        return response

    email = payload.get("sub")
    if not email:
        return response

    uid = payload.get("uid")
    response.headers["X-Access-Token"] = create_access_token(
        email,
        uid=uid if isinstance(uid, int) else None,
    )
    return response


app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(platforms.router)
app.include_router(audits.router)
app.include_router(reports.router)
app.include_router(statistiques.router)
app.include_router(chatbot.router)


@app.get("/health")
@app.head("/health")
async def health():
    return {"status": "ok", "service": "dede-api", "version": "1.0.0"}

