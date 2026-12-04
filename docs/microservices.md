# Microservices

## Engine (`application/engine/`)

Microservice HTTP interne : scanners (Amass, Nuclei, sslyze, en-têtes) + IA (Mistral).

### Lancement local

```bash
cd application/engine
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -r ../scanners/requirements.txt -r ../ai/requirements.txt
cp .env.example .env
PYTHONPATH=..:. uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Santé : `GET http://127.0.0.1:8001/health` (sans auth).

Les routes `/v1/*` exigent `Authorization: Bearer <INTERNAL_SERVICE_TOKEN>`.

### Pipeline scanners

| Module | Rôle |
|--------|------|
| `orchestrator.py` | Enchaînement complet (`run_all`) |
| `subdomain_discovery.py` / Amass | Surface d'attaque |
| `nuclei_runner.py` | Vulnérabilités |
| `ssl_analyzer.py` | TLS |
| `http_headers.py` | En-têtes de sécurité |
| `ssrf_guard.py` | Refus des cibles privées |
| `scoring.py` | Score de sécurité |

---

## Agent-service (`application/agent-service/`)

Expose le moteur **dede-agent** (audit multi-agents) au backend. Supervise le CLI `dede`, suit les runs et projette le graphe d'orchestration.

```
Backend FastAPI (:8000)
   │  Bearer token partagé
   ▼
Agent-service (:8002)  ── spawn ──►  CLI dede-agent
```

### Lancement

```bash
cd application/agent-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8002
```

### Endpoints principaux

| Méthode | Route | Description |
|---------|-------|-------------|
| POST | `/v1/audits` | Lance un run |
| GET | `/v1/audits` | Liste des runs |
| GET | `/v1/audits/{run}` | Statut |
| GET | `/v1/audits/{run}/transcript` | Graphe d'orchestration |
| GET | `/v1/audits/{run}/vulnerabilities` | Vulnérabilités |
| GET | `/v1/audits/{run}/report` | Rapport markdown + SARIF |
| POST | `/v1/audits/{run}/cancel` | Annulation |

!!! danger "Sécurité"
    Le service écoute en interne uniquement. Ne jamais l'exposer publiquement.
