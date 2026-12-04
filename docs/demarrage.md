# Démarrage rapide

Mettez DeDeFIA en route en quelques minutes avec Docker.

## Prérequis

- Docker et Docker Compose
- Une clé API [Mistral](https://console.mistral.ai/) (analyse et chatbot)
- Optionnel : clé Anthropic pour le moteur agents

## Lancer la stack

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

## Mode démo

Dans `.env` :

| Variable | Effet |
|----------|-------|
| `ALLOW_DEV_AUTO_LOGIN=true` | Connexion démo sans mot de passe |
| `ALLOW_DEV_AUTO_VERIFY=true` | Vérification de propriété instantanée |
| `DEDE_SKIP_AUTH=1` | Bypass autorisation côté dede-agent |

## Suite

- Parcourir le [workflow complet](workflow.md)
- Déployer ou brancher [Docker / dede-agent](docker.md)
- Installer sans Docker : [Installation](installation.md)
