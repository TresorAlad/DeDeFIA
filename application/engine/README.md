# Engine ƉEƉE

Microservice HTTP interne : scanners (Amass, Nuclei, sslyze, en-têtes) + IA (Mistral).

## Lancement local

```bash
cd application/engine
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -r ../scanners/requirements.txt -r ../ai/requirements.txt
cp .env.example .env   # INTERNAL_SERVICE_TOKEN partagé avec le backend
PYTHONPATH=..:. uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Santé : `GET http://127.0.0.1:8001/health` (sans auth).

Les autres routes `/v1/*` exigent `Authorization: Bearer <INTERNAL_SERVICE_TOKEN>`.
