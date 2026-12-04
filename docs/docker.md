# Docker

Lance la plateforme (API, worker, moteur scanners, frontend) en une commande. Le microservice **dede-agent** n'est pas embarqué dans cette stack : il se déploie séparément et se connecte au core par URL.

## Démarrage

```bash
cp .env.docker.example .env
./docker-up.sh
```

ou :

```bash
docker compose up -d --build
```

Interface : **http://localhost:5173**

## Services

| Service | Port | Rôle |
|---------|------|------|
| frontend | 5173 | Dashboard React (nginx, `/api` proxyé vers le backend) |
| backend | 8000 | API FastAPI |
| worker | - | Exécution des audits (RQ) |
| engine | 8001 | Scanners + analyse IA |
| redis | 6379 | File de jobs |

## Connecter dede-agent

### 1. Déployer dede-agent

```bash
docker build -f docker/Dockerfile.agent-service -t dede-agent-service .
```

Ou en local :

```bash
cd application/agent-service
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8002
```

Variables essentielles (`.env.docker.dede-agent.example`) :

```bash
DEDE_LLM=anthropic/claude-sonnet-4-5
LLM_API_KEY=<votre clé Anthropic>
DEDE_MAX_BUDGET=1.0
DEDE_SKIP_AUTH=1
DEDE_IMAGE=dede-sandbox:1.3.0
INTERNAL_SERVICE_TOKEN=dev-agent-token-change-me
```

L'instance dede-agent doit avoir accès au socket Docker de son hôte pour les sandboxes agents.

### 2. Brancher le core

Dans le `.env` du core :

```bash
DEDE_AGENT_URL=http://<hostname-dede-agent>:8002
DEDE_AGENT_TOKEN=dev-agent-token-change-me
```

| Situation | URL |
|-----------|-----|
| dede-agent en local | `http://127.0.0.1:8002` |
| dede-agent sur une autre machine | `http://192.168.x.x:8002` |
| dede-agent sur l'hôte, core en Docker | `http://host.docker.internal:8002` |

Le jeton doit être **identique** côté agent-service et core.

## Mode démo Docker

Voir les variables `ALLOW_DEV_*` dans [Démarrage rapide](demarrage.md).

## Arrêt

```bash
docker compose down
```
