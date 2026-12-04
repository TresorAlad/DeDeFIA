# Architecture

## Schéma global

```
Navigateur (React)
       │  HTTPS + JWT
       ▼
  backend/ (:8000)
       │  Redis / RQ
       ▼
   worker ──► engine/ (:8001)          scanners + IA
          └──► agent-service/ (:8002)  agents IA
```

Le backend n'importe plus `scanners` ni `ai` directement en production : tout passe par `ENGINE_URL` / `DEDE_AGENT_URL` et des jetons Bearer partagés.

## Structure du dépôt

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
├── docs/                  Documentation du site GitHub Pages
├── docker-compose.yml
├── docker-up.sh
└── mkdocs.yml
```

## Deux moteurs d'audit

### Moteur `scanners` (défaut)

Microservice `engine/` :

1. Découverte de surface (Amass)
2. Vulnérabilités (Nuclei)
3. TLS (sslyze)
4. En-têtes HTTP
5. Scoring
6. Synthèse Mistral (rapport client FR)

Si un binaire est absent, le module émet un finding `tool_unavailable` sans interrompre tout l'audit.

### Moteur `agents`

Microservice `agent-service/` :

1. Spawn du CLI **dede-agent**
2. Suivi du run (statut, vulnérabilités, rapport markdown / SARIF)
3. Projection du **graphe d'orchestration** (`transcript`)
4. Transcription éventuelle via Mistral pour le rapport client FR

!!! danger "Exposition"
    `agent-service` et `engine` sont des services **internes**. Ne les exposez pas publiquement.

## Modules backend

| Zone | Rôle |
|------|------|
| `routers/` | auth, platforms, audits, reports, chatbot, webhooks, CI gate, badges |
| `worker.py` | Pipeline asynchrone des audits |
| `auth.py` | JWT et mots de passe |
| `services/pdf_report.py` | Export PDF |

## Flux d'un audit

| Étape | Action |
|-------|--------|
| 1 | Ajout d'une plateforme et vérification de propriété |
| 2 | Lancement d'audit : choix du moteur, création d'un job RQ |
| 3 | Worker : appelle le microservice choisi |
| 4 | Persistance du rapport ; graphe agents si `agents` ; chatbot |

Voir aussi [Microservices](microservices.md) et [Modèles IA](modele-ia.md).
