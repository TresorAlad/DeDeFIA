# Agent-service ƉEƉE

Microservice HTTP interne qui expose le moteur **dede-agent** (audit par agents
IA multi-agents) au backend ƉEƉE. Il supervise le lancement du CLI `dede` dans
son venv, suit les runs, et projette le **graphe d'orchestration des agents**
(transcript) via la même projection que le TUI et le viewer web.

## Rôle dans l'architecture

```
Backend FastAPI (:8000)
   │  Bearer token partagé
   ▼
Agent-service (:8002)  ── spawn ──►  CLI dede-agent (venv)
                                        │
                                        ▼
                                    dede_runs/<run_name>/
                                     ├─ run.json
                                     ├─ vulnerabilities.json
                                     ├─ penetration_test_report.md
                                     ├─ findings.sarif
                                     ├─ *.zip (export : MD racine + dossier vulnérabilités)
                                     └─ .state/agents.{json,db}
```

Le backend ne spawn plus rien et ne lit plus le filesystem : il consomme ce
service en HTTP (client `app/clients/dede_agent_client.py`).

## Lancement

```bash
cd application/agent-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # éditer INTERNAL_SERVICE_TOKEN, DEDE_AGENT_PYTHON, DEDE_WORKSPACE
python -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

Santé : `GET http://127.0.0.1:8002/health` (sans auth).

Les routes `/v1/*` exigent `Authorization: Bearer <INTERNAL_SERVICE_TOKEN>`.

## Endpoints

| Méthode | Route | Description |
|---|---|---|
| POST | `/v1/audits` | Lance un audit dede-agent `{audit_id?, target, scan_mode, auth_token?, run_name?}` → `{run_name, pid}` |
| GET | `/v1/audits` | Liste des runs (statut, cible, nb d'agents) |
| GET | `/v1/audits/{run_name}` | Statut du run (`run.json` + drapeau `finished`) |
| GET | `/v1/audits/{run_name}/transcript` | **Graphe d'orchestration** : `{agents, events}` |
| GET | `/v1/audits/{run_name}/vulnerabilities` | Liste des vulnérabilités |
| GET | `/v1/audits/{run_name}/report` | `{markdown, sarif}` |
| GET | `/v1/audits/{run_name}/export` | Export ZIP ou legacy : `{markdown, vulnerabilities, zip_name, source}` |
| POST | `/v1/audits/{run_name}/cancel` | Tue le process du run (SIGTERM au groupe) |
| GET | `/health` | Santé (sans auth) |

## Configuration

| Variable | Défaut | Rôle |
|---|---|---|
| `INTERNAL_SERVICE_TOKEN` | — | Jeton Bearer partagé avec le backend |
| `DEDE_AGENT_PYTHON` | `~/.local/share/dede-agent/venv/bin/python` | Interpréteur du venv dede-agent |
| `DEDE_WORKSPACE` | racine du projet (parent de `dede_runs/`) | Répertoire de travail du CLI |
| `AGENT_SERVICE_HOST` / `AGENT_SERVICE_PORT` | `127.0.0.1` / `8002` | Écoute |

> ⚠️ Ne jamais exposer ce service publiquement : il lance des audits offensifs.
> Il écoute sur `127.0.0.1` et n'est accessible que par le backend (et le
> reverse proxy interne éventuel).
