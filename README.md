# DeDeFIA

**Diagnostic et Évaluation de la Défense Exposée**

Plateforme open source d'audit cybersécurité web qui combine scans automatiques, agents IA orchestrés et rapports actionnables en français. Conçue pour les organisations qui n'ont pas d'équipe SOC dédiée.

[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-teal)](https://tresoralad.github.io/DeDeFIA/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Site & documentation :** [tresoralad.github.io/DeDeFIA](https://tresoralad.github.io/DeDeFIA/)  
**Dépôt :** [github.com/TresorAlad/DeDeFIA](https://github.com/TresorAlad/DeDeFIA)

---

## Présentation

DeDeFIA (ƉEƉE) remplace la logique d'un scanner isolé par un parcours complet :

1. Enregistrement d'une plateforme web et vérification de propriété du domaine
2. Audit automatisé via l'un de deux moteurs (agents IA ou scanners)
3. Score de sécurité, priorisation des risques et plan de correction
4. Assistant conversationnel pour interroger le rapport

Les audits portent exclusivement sur des cibles publiques dont la propriété a été prouvée. Aucune exploitation offensive n'est réalisée.

---

## Fonctionnalités

| Domaine | Capacités |
|---------|-----------|
| **Audit** | Découverte de surface (Amass), vulnérabilités (Nuclei), TLS (sslyze), en-têtes HTTP |
| **Agents IA** | Orchestration multi-agents avec graphe d'activité en direct |
| **Rapport** | Score /100, catégories, recommandations détaillées, export PDF |
| **Suivi** | Diff entre audits, suivi des corrections, badge public SVG |
| **Automatisation** | Audits planifiés, gate CI (API déployée) |
| **Assistant** | Chatbot Mistral avec function calling sur le rapport |

---

## Stack technique

| Composant | Technologie |
|-----------|-------------|
| Frontend | React 18, Vite 5, Tailwind CSS 3 |
| API | FastAPI, JWT, SQLAlchemy |
| Jobs | Redis, RQ |
| Scanners | Amass, Nuclei, sslyze |
| IA | Mistral (`mistral-small-latest`), Claude via dede-agent |
| Base de données | PostgreSQL (SQLite en mode démo Docker) |

---

## Architecture

Deux moteurs d'audit sont disponibles au lancement :

- **`agents`** : équipe d'agents IA (microservice `agent-service`) avec graphe d'orchestration en direct
- **`scanners`** : pipeline déterministe (microservice `engine`) + synthèse Mistral

```
Navigateur (React)
       │  HTTPS + JWT
       ▼
  backend/ (:8000)
       │  Redis / RQ
       ▼
   worker ──► engine/ (:8001)        scanners + IA
          └──► agent-service/ (:8002)   agents IA
```

### Structure du dépôt

```
DeDeFIA/
├── frontend/              Interface React
├── application/
│   ├── backend/           API principale et worker RQ
│   ├── engine/            Microservice scanners + IA
│   ├── agent-service/     Microservice agents IA
│   ├── scanners/          Pipeline Amass, Nuclei, SSL, en-têtes
│   └── ai/                Client Mistral, analyse, chatbot
├── docker/                Dockerfiles
├── docker-compose.yml
├── docker-up.sh
└── docs/
```

Le microservice **dede-agent** peut être déployé séparément et connecté via `DEDE_AGENT_URL` / `DEDE_AGENT_TOKEN`. Voir [README-docker.md](README-docker.md).

---

## Prérequis

- **Docker** (démarrage recommandé)
- ou **Node.js 20+**, **Python 3.12**, **Redis**
- Clé API **Mistral** (analyse et chatbot)
- Clé API **Anthropic** (moteur agents, optionnel)
- Binaires **Amass** et **Nuclei** (scans complets en local, voir [application/README.md](application/README.md))

---

## Démarrage rapide (Docker)

```bash
git clone https://github.com/TresorAlad/DeDeFIA.git
cd DeDeFIA
cp .env.docker.example .env
./docker-up.sh
```

Interface : **http://localhost:5173**

| Service | Port | Rôle |
|---------|------|------|
| frontend | 5173 | Dashboard React |
| backend | 8000 | API FastAPI |
| engine | 8001 | Scanners + analyse IA |
| redis | 6379 | File de jobs |

### Mode démo (développement)

Variables dans `.env` :

| Variable | Effet |
|----------|-------|
| `ALLOW_DEV_AUTO_LOGIN=true` | Connexion démo sans mot de passe |
| `ALLOW_DEV_AUTO_VERIFY=true` | Vérification de propriété instantanée |
| `DEDE_SKIP_AUTH=1` | Bypass autorisation côté dede-agent |

---

## Installation manuelle

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

### Backend et worker

```bash
cd application/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Worker (autre terminal) :

```bash
rq worker --url redis://127.0.0.1:6379/0 audits
```

### Microservices

```bash
cd application/engine && uvicorn app.main:app --port 8001
cd application/agent-service && uvicorn app.main:app --port 8002
```

Documentation détaillée : [application/README.md](application/README.md)

---

## Parcours utilisateur

1. Inscription ou connexion
2. Ajout d'une plateforme (domaine + URL)
3. Vérification de propriété (`/.well-known/dede-verification.txt`)
4. Lancement de l'audit (choix du moteur)
5. Consultation du rapport : score, vulnérabilités, recommandations, chatbot

Un guide interactif (OnboardingTour) accompagne la première utilisation du tableau de bord.

---

## Sécurité

- Vérification de propriété obligatoire avant audit (sauf mode démo)
- JWT avec expiration par inactivité (15 minutes)
- Cloisonnement des données par organisation
- Protection SSRF (refus des cibles privées et internes)
- Audits non intrusifs uniquement
- Secrets exclus du dépôt (`.env`, clés, certificats)

---

## Documentation

Documentation complète (workflow, architecture, installation, API, IA) :

**https://tresoralad.github.io/DeDeFIA/**

| Document | Description |
|----------|-------------|
| [Site docs](https://tresoralad.github.io/DeDeFIA/) | Accueil, workflow, guides |
| [README-docker.md](README-docker.md) | Stack Docker et connexion dede-agent |
| [application/README.md](application/README.md) | API, scanners, configuration |
| [frontend/README.md](frontend/README.md) | Interface React |
| [application/agent-service/README.md](application/agent-service/README.md) | Microservice agents IA |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Guide de contribution |

Pour prévisualiser / publier le site :

```bash
python3 -m venv .venv-docs
.venv-docs/bin/pip install -r requirements-docs.txt
.venv-docs/bin/mkdocs serve          # local
./scripts/deploy-docs.sh             # pousse la branche gh-pages
```

Sur GitHub : **Settings → Pages → Deploy from a branch → `gh-pages` / root**.

---

## Licence

Distribué sous licence [MIT](LICENSE).
