# Application DeDeFIA

Cœur métier de la plateforme **DeDeFIA** (Diagnostic et Évaluation de la Défense Exposée) : API FastAPI, pipeline d'audit open source et analyse IA (Mistral).

Le frontend React se trouve à la racine du dépôt (`frontend/`). Ce document explique comment installer et lancer `application/` sur votre machine.

## Sommaire

1. [Architecture](#1-architecture)
2. [Modules](#2-modules)
3. [Prérequis](#3-prérequis)
4. [Installation des scanners (Amass, Nuclei)](#4-installation-des-scanners-amass-nuclei)
5. [Installation de l'application](#5-installation-de-lapplication)
6. [Configuration](#6-configuration)
7. [Lancement](#7-lancement)
8. [Vérifications rapides](#8-vérifications-rapides)
9. [API](#9-api)
10. [Sécurité et conventions](#10-sécurité-et-conventions)
11. [Dépannage](#11-dépannage)

---

## 1. Architecture

### Arborescence

```
application/
├── backend/        # API FastAPI, auth JWT, Redis/RQ, worker
├── engine/         # Microservice scanners + IA (HTTP interne)
├── agent-service/  # Microservice dede-agent : audit multi-agents IA + graphe d'orchestration
├── scanners/       # Amass, Nuclei, sslyze, en-têtes HTTP, scoring (utilisé par engine)
├── ai/             # Client Mistral, analyse, chatbot (utilisé par engine)
├── .gitignore
└── README.md
```

### Flux d'un audit

Le front choisit le **moteur d'audit** au lancement :

- `scanners` (défaut) : microservice `engine/` (Amass, Nuclei, SSL, en-têtes + Mistral) ;
- `agents` : microservice `agent-service/` (équipe d'agents IA dede-agent) avec **graphe d'orchestration** des agents en direct dans le rapport.

```
Frontend (React)
       │  HTTPS + JWT + choix du moteur (engine)
       ▼
  backend/ (FastAPI)
       │  job Redis Queue
       ▼
  worker.py  ──HTTP──►  engine/ (port 8001)        ──ou──  agent-service/ (port 8002)
                           ├── scanners/orchestrator               │  spawn du CLI dede-agent
                           ├── scanners/scoring                    ├── transcript (agents + events)
                           └── ai/report_analyzer                  ├── vulnérabilités
                       ◄── raw_json / score / analyse              └── rapport markdown / SARIF
       └── persistance rapport en base
```

| Étape | Action |
|-------|--------|
| 1 | Ajout d'une plateforme et vérification de propriété |
| 2 | Lancement d'audit : choix du moteur (`engine`), création d'un job RQ |
| 3 | Worker : appelle le microservice choisi (scan async, score, analyse) |
| 4 | Consultation du rapport — graphe d'orchestration des agents si `agents` — et chatbot |

Le backend n'importe plus `scanners` ni `ai` directement : tout passe par les microservices `ENGINE_URL` / `DEDE_AGENT_URL` + jetons Bearer partagés.

---

## 2. Modules

### 2.1 Backend (`backend/`)

Responsabilités : authentification JWT, CRUD plateformes, vérification de propriété, lancement et suivi des audits, rapports JSON/PDF, chatbot, exécution asynchrone via le worker RQ.

```
backend/
├── app/
│   ├── main.py              # Point d'entrée FastAPI
│   ├── config.py            # Settings (.env)
│   ├── db.py                # SQLAlchemy async (Neon / PostgreSQL)
│   ├── models.py            # User, Platform, Audit, ScanResult, Score
│   ├── schemas.py           # Contrats Pydantic
│   ├── auth.py              # JWT et mots de passe
│   ├── queue.py             # File Redis (sérialiseur JSON)
│   ├── worker.py            # Pipeline : scanners → score → IA
│   ├── progress.py          # Progression pour l'UI
│   ├── routers/             # auth, platforms, audits, reports, chatbot
│   └── services/pdf_report.py
├── requirements.txt
└── .env.example
```

### 2.2 Scanners (`scanners/`)

Analyses non intrusives sur une cible dont la propriété a été vérifiée. Production d'un JSON unifié pour le scoring et l'IA.

| Fichier | Rôle |
|---------|------|
| `orchestrator.py` | Enchaînement complet (`run_all`) |
| `subdomain_discovery.py` | Découverte de surface |
| `amass_runner.py` | Wrapper Amass |
| `nuclei_runner.py` | Wrapper Nuclei |
| `ssl_analyzer.py` | Analyse TLS (sslyze) |
| `http_headers.py` | En-têtes de sécurité HTTP |
| `ssrf_guard.py` | Refus des cibles privées / internes |
| `scoring.py` | Score de sécurité |
| `tools.py` | Localisation des binaires |
| `amass/` | Config et listes Amass (secrets exclus du dépôt) |
| `data/` | Wordlists |

Si un binaire est absent, le module émet un finding `tool_unavailable` sans interrompre tout l'audit.

### 2.3 IA (`ai/`)

| Fichier | Rôle |
|---------|------|
| `mistral_client.py` | Client API (`mistral-small-latest`) |
| `report_analyzer.py` | Synthèse post-audit (JSON structuré) |
| `chatbot.py` | Dialogue sur le rapport (function calling) |
| `prompts/explain_findings.md` | Prompt système |
| `requirements.txt` | Dépendance `mistralai` |

Sans `MISTRAL_API_KEY`, l'analyse bascule en mode dégradé : résultats scanners disponibles, sans texte LLM.

### 2.4 Agent-service (`agent-service/`)

Microservice HTTP interne qui expose le moteur **dede-agent** (audit par agents IA multi-agents). Il supervise le lancement du CLI `dede` dans son venv, suit les runs, et projette le **graphe d'orchestration des agents** via la projection partagée `dede.interface.viewer.transcript` (même code que le TUI).

```
agent-service/
├── app/
│   ├── main.py       # FastAPI : /v1/audits, /transcript, /vulnerabilities, /report, /cancel
│   ├── runner.py     # Spawn/suivi du CLI dede-agent, cache transcript, annulation
│   ├── config.py     # DEDE_AGENT_PYTHON, DEDE_WORKSPACE, jeton
│   ├── auth.py       # Bearer token partagé avec le backend
│   └── schemas.py
├── requirements.txt
└── .env.example
```

| Endpoint | Rôle |
|----------|------|
| `POST /v1/audits` | Lance un run dede-agent `{target, scan_mode, run_name?}` → `{run_name, pid}` |
| `GET /v1/audits` | Liste des runs (statut, cible, nb d'agents) |
| `GET /v1/audits/{run}` | Statut du run (`run.json` + `finished`) |
| `GET /v1/audits/{run}/transcript` | **Graphe d'orchestration** `{agents, events}` (cache 2 s) |
| `GET /v1/audits/{run}/vulnerabilities` | Vulnérabilités détectées |
| `GET /v1/audits/{run}/report` | Rapport markdown + SARIF |
| `POST /v1/audits/{run}/cancel` | Arrête le process (SIGTERM au groupe) |

> ⚠️ Le service n'écoute que sur `127.0.0.1` — ne jamais l'exposer publiquement (il lance des audits offensifs).

---

## 3. Prérequis

| Composant | Exigence |
|-----------|----------|
| Python | 3.12 recommandé |
| Golang (Go) | Requis pour installer Amass et Nuclei (`go install`) |
| Node.js | 20+ (pour le frontend) |
| Docker | Redis local |
| PostgreSQL | Neon ou instance locale |
| Mistral AI | Clé API (analyse et chatbot) |
| Réseau | Accès sortant vers les cibles publiques |

---

## 4. Installation des scanners (Amass, Nuclei)

Les wrappers Python n'embarquent pas les binaires. Installez-les sur votre machine.

### 4.1 Go et PATH

```bash
sudo apt-get update
sudo apt-get install -y golang-go unzip
go version

echo 'export PATH="$HOME/go/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

### 4.2 Amass (OWASP Amass v5)

```bash
CGO_ENABLED=0 go install -v github.com/owasp-amass/amass/v5/cmd/amass@main
amass -version
```

Documentation : [owasp-amass.github.io/docs](https://owasp-amass.github.io/docs/)

Optionnel : copier `scanners/amass/datasources.yaml.example` vers `datasources.yaml` pour des clés OSINT. Ne pas committer ce fichier.

### 4.3 Nuclei (ProjectDiscovery)

```bash
go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
nuclei -version
nuclei -update-templates
```

Sans Go : télécharger le binaire Linux depuis les [releases Nuclei](https://github.com/projectdiscovery/nuclei/releases), puis le placer dans `/usr/local/bin` ou `~/go/bin`.

### 4.4 Vérification

```bash
which amass
which nuclei

# Depuis la racine du dépôt
export PYTHONPATH=application
python3 -c "from scanners.tools import find_binary; print(find_binary('amass'), find_binary('nuclei'))"
```

---

## 5. Installation de l'application

Toutes les commandes partent de la **racine du dépôt** (`dede/`), sauf indication contraire.

### 5.1 Redis

```bash
docker compose up -d redis
```

### 5.2 Environnement Python

```bash
cd application/backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r ../scanners/requirements.txt
pip install -r ../ai/requirements.txt
cp .env.example .env
```

Éditez ensuite `application/backend/.env` (voir [Configuration](#6-configuration)).

### 5.3 Frontend (optionnel pour tester l'UI)

```bash
cd frontend
npm install
cp .env.example .env
# VITE_API_URL=http://127.0.0.1:8000
```

---

## 6. Configuration

Fichier : `application/backend/.env` (modèle : `.env.example`).

| Variable | Description | Exemple local |
|----------|-------------|---------------|
| `DATABASE_URL` | PostgreSQL async | `postgresql+asyncpg://...` |
| `REDIS_URL` | Redis pour RQ | `redis://127.0.0.1:6379/0` |
| `MISTRAL_API_KEY` | Clé Mistral | votre clé |
| `JWT_SECRET` | Secret JWT | une chaîne longue aléatoire |
| `JWT_ALGORITHM` | Algorithme JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Expiration après inactivité | `15` |
| `CORS_ORIGINS` | Origines front autorisées | `http://localhost:5173,http://127.0.0.1:5173` |
| `ALLOW_DEV_AUTO_VERIFY` | Vérif auto pour le développement | `true` en local |
| `ENGINE_URL` | Microservice scanners (port 8001) | `http://127.0.0.1:8001` |
| `INTERNAL_SERVICE_TOKEN` | Jeton partagé avec `engine/` | à changer |
| `DEDE_AGENT_URL` | Microservice agents (port 8002) | `http://127.0.0.1:8002` |
| `DEDE_AGENT_TOKEN` | Jeton partagé avec `agent-service/` | à changer |
| `AUDIT_ENGINES` | Moteurs autorisés au lancement | `scanners,agents` |

### Mode développement

| Valeur | Comportement |
|--------|----------------|
| `ALLOW_DEV_AUTO_VERIFY=true` | Le bouton « Vérifier la propriété » valide immédiatement |
| `ALLOW_DEV_AUTO_VERIFY=false` | Fichier `/.well-known/dede-verification.txt` obligatoire |

Ce réglage n'affecte pas Amass ni Nuclei. Les scanners s'exécutent dès que la plateforme est `verified`.

---

## 7. Lancement

Ouvrez **trois terminaux**.

### Terminal 1 - API

```bash
cd application/backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API : http://127.0.0.1:8000  
Santé : http://127.0.0.1:8000/health

### Terminal 2 - Microservice engine (scanners)

```bash
cd application/engine
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8001
```

### Terminal 2bis - Microservice agent-service (agents IA)

```bash
cd application/agent-service
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # éditer DEDE_AGENT_PYTHON et DEDE_WORKSPACE
uvicorn app.main:app --host 127.0.0.1 --port 8002
```

### Terminal 3 - Worker RQ

```bash
cd application/backend
source .venv/bin/activate
export PYTHONPATH=..:.
rq worker audits --url redis://127.0.0.1:6379/0 --serializer rq.serializers.JSONSerializer
```

Amass et Nuclei doivent être installés pour les audits `scanners`. Le venv dede-agent (via `DEDE_AGENT_PYTHON`) doit être présent pour les audits `agents`.

### Terminal 4 - Frontend

```bash
cd frontend
npm run dev
```

Interface : http://127.0.0.1:5173

---

## 8. Vérifications rapides

```bash
# Depuis la racine du dépôt
export PYTHONPATH=application

# Pipeline scanners
python3 -c "from scanners.orchestrator import run_all; print(run_all('exemple.com', 'https://exemple.com'))"

# Analyse IA
export MISTRAL_API_KEY=...
python3 -c "from ai.report_analyzer import analyze; print(analyze({'nuclei': [], 'headers': [], 'ssl': {'findings': []}, 'amass': []}))"
```

---

## 9. API

| Méthode | Chemin | Description |
|---------|--------|-------------|
| `POST` | `/auth/signup`, `/auth/login` | Compte utilisateur |
| `GET` `POST` `PATCH` `DELETE` | `/platforms` | Gestion des cibles |
| `POST` | `/platforms/{id}/verify` | Preuve de propriété |
| `POST` | `/audits/platform/{id}` | Lancer un audit (`body: {engine: "scanners" \| "agents"}`) |
| `GET` | `/audits` | Liste des audits (avec moteur) |
| `GET` | `/reports/{audit_id}` | Rapport JSON |
| `GET` | `/reports/{audit_id}/pdf` | Rapport PDF |
| `POST` | `/chatbot/{audit_id}` | Question sur le rapport |
| `GET` | `/health` | Santé du service |

---

## 10. Sécurité et conventions

- Ne jamais committer `.env`, clés PEM, ni `scanners/amass/datasources.yaml`.
- Audits limités aux hôtes publics et aux plateformes vérifiées.
- `ssrf_guard` : résolution DNS avec timeout, refus des IP privées.
- Imports : `ai.*` et `scanners.*` depuis `application/` ; API sous le package `app.*`.
- Nouveau scanner : brancher dans `orchestrator.run_all`, normaliser les findings, mettre à jour `scoring.py` et le prompt IA si besoin.

Voir aussi `application/.gitignore`.

---

## 11. Dépannage

| Symptôme | Cause probable | Action |
|----------|----------------|--------|
| `ModuleNotFoundError: scanners` ou `ai` | `PYTHONPATH` incomplet | Depuis `backend/` : `export PYTHONPATH=..:.` |
| Audit bloqué en `queued` | Worker ou Redis arrêté | Relancer Redis et le worker RQ |
| `tool_unavailable` Amass / Nuclei | Binaire hors `PATH` | Refaire l'étape 4 ; vérifier `which amass` / `which nuclei` |
| Analyse IA vide | Clé absente | Renseigner `MISTRAL_API_KEY` dans `.env` |
| Vérification de propriété échoue | Mode strict sans fichier | Mettre `ALLOW_DEV_AUTO_VERIFY=true` en local, ou publier le jeton |
| Erreur CORS | Origine non listée | Ajouter `http://127.0.0.1:5173` dans `CORS_ORIGINS` |
| Audit `agents` échoue avec « Dede-agent : ... » | Service ou venv indisponible | Vérifier `agent-service/` (port 8002), `DEDE_AGENT_PYTHON`, `DEDE_AGENT_TOKEN` |
| Graphe d'orchestration vide | Run en cours sans agents encore | Normal au démarrage : les agents apparaissent au fil du run (poll 2 s) |
| `Régénérer` désactivé sur un audit agents | Comportement voulu | L'analyse est produite par les agents IA, pas par Mistral |

---

## Documents liés

| Ressource | Chemin |
|-----------|--------|
| README du dépôt | [`../README.md`](../README.md) |
| Frontend | [`../frontend/`](../frontend/) |
| Compose Redis | [`../docker-compose.yml`](../docker-compose.yml) |
| Exemple d'environnement | [`backend/.env.example`](backend/.env.example) |
