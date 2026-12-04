# Installation

Guide d'installation manuelle (sans Docker Compose complet). Pour le démarrage recommandé, voir [Démarrage rapide](demarrage.md).

## Prérequis

| Composant | Exigence |
|-----------|----------|
| Python | 3.12 recommandé |
| Node.js | 20+ |
| Golang (Go) | Pour Amass et Nuclei |
| Redis | File de jobs RQ |
| PostgreSQL | Neon ou instance locale (SQLite possible en démo) |
| Mistral AI | Clé API |
| Anthropic | Optionnel (moteur agents) |

## Scanners (Amass, Nuclei)

### Go et PATH

```bash
sudo apt-get update
sudo apt-get install -y golang-go unzip
echo 'export PATH="$HOME/go/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

### Amass

```bash
CGO_ENABLED=0 go install -v github.com/owasp-amass/amass/v5/cmd/amass@main
amass -version
```

### Nuclei

```bash
go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
nuclei -version
nuclei -update-templates
```

### Vérification

```bash
which amass nuclei
export PYTHONPATH=application
python3 -c "from scanners.tools import find_binary; print(find_binary('amass'), find_binary('nuclei'))"
```

## Backend et worker

```bash
cd application/backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r ../scanners/requirements.txt
pip install -r ../ai/requirements.txt
cp .env.example .env
```

Éditez `.env` (voir [API & configuration](api.md)).

API :

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Worker (autre terminal) :

```bash
rq worker --url redis://127.0.0.1:6379/0 audits
```

Redis :

```bash
docker compose up -d redis
```

## Microservices

```bash
# Engine (scanners + IA)
cd application/engine
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -r ../scanners/requirements.txt -r ../ai/requirements.txt
cp .env.example .env
PYTHONPATH=..:. uvicorn app.main:app --host 127.0.0.1 --port 8001
```

```bash
# Agent-service
cd application/agent-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8002
```

## Frontend

```bash
cd frontend
npm install
cp .env.example .env
# VITE_API_URL=http://127.0.0.1:8000
npm run dev
```

Détails UI : [Frontend](frontend.md).
