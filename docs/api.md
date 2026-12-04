# API et configuration

## Points d'entrée

| URL | Description |
|-----|-------------|
| `http://127.0.0.1:8000` | API FastAPI |
| `http://127.0.0.1:8000/health` | Santé |
| `http://127.0.0.1:8000/docs` | OpenAPI interactive (si exposée) |

Les routes métier couvrent notamment : auth, organisations / workspaces, plateformes, audits, rapports (JSON / PDF), chatbot, webhooks, gate CI, badges publics SVG.

## Configuration backend

Fichier : `application/backend/.env` (modèle : `.env.example`).

| Variable | Description | Exemple local |
|----------|-------------|----------------|
| `DATABASE_URL` | PostgreSQL async | `postgresql+asyncpg://...` |
| `REDIS_URL` | Redis pour RQ | `redis://127.0.0.1:6379/0` |
| `MISTRAL_API_KEY` | Clé Mistral | votre clé |
| `JWT_SECRET` | Secret JWT | chaîne longue aléatoire |
| `JWT_ALGORITHM` | Algorithme JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Expiration après inactivité | `15` |
| `CORS_ORIGINS` | Origines front autorisées | `http://localhost:5173` |
| `ALLOW_DEV_AUTO_VERIFY` | Vérif auto (dev) | `true` en local |
| `ENGINE_URL` | Microservice scanners | `http://127.0.0.1:8001` |
| `INTERNAL_SERVICE_TOKEN` | Jeton partagé avec `engine/` | à changer |
| `DEDE_AGENT_URL` | Microservice agents | `http://127.0.0.1:8002` |
| `DEDE_AGENT_TOKEN` | Jeton partagé avec `agent-service/` | à changer |
| `AUDIT_ENGINES` | Moteurs autorisés | `scanners,agents` |

## Mode développement

| Valeur | Comportement |
|--------|----------------|
| `ALLOW_DEV_AUTO_VERIFY=true` | Vérification de propriété immédiate |
| `ALLOW_DEV_AUTO_VERIFY=false` | Fichier `/.well-known/dede-verification.txt` obligatoire |

Ce réglage n'affecte pas Amass ni Nuclei : les scanners s'exécutent dès que la plateforme est `verified`.

## Auth

- JWT avec expiration par inactivité (15 minutes par défaut)
- Cloisonnement des données par organisation
- Ne committez jamais `JWT_SECRET` ni les clés API
