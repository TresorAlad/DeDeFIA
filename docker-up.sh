#!/usr/bin/env bash
# =============================================================================
# DEDE CORE — démarre toute la stack en une commande.
#
#   ./docker-up.sh
#
# Crée .env depuis .env.docker.example si absent, puis lance :
# redis + backend + worker + engine + frontend.
#
# NOTE : dede-agent est DÉPLOYÉ SÉPARÉMENT (hors de cette stack) et connecté
# au core via DEDE_AGENT_URL / DEDE_AGENT_TOKEN (voir README-docker.md).
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "→ Création de .env depuis .env.docker.example"
  cp .env.docker.example .env
  echo "  ⚠️  Pensez à renseigner MISTRAL_API_KEY (optionnel) et à vérifier"
  echo "      DEDE_AGENT_URL (adresse de votre instance dede-agent dédiée)."
fi

echo "→ Build & démarrage de la stack (docker compose up -d --build)…"
docker compose up -d --build "$@"

echo
echo "✅ Stack lancée :"
echo "   Front (dashboard agent paradigm) : http://localhost:5173"
echo "   API backend                      : http://localhost:8000/health"
echo "   Engine scanners                  : http://localhost:8001/health"

agent_url="$(grep -m1 '^DEDE_AGENT_URL=' .env 2>/dev/null | cut -d= -f2-)"
agent_url="${agent_url:-http://host.docker.internal:8002}"
echo
echo "   dede-agent (déployé séparément)  : $agent_url"
echo "                                     (configuré dans .env → DEDE_AGENT_URL)"
echo
echo "Mode test par défaut : connexion démo + vérification auto de propriété."
echo "LLM/budget/skip-auth de dede-agent : à configurer côté instance dédiée."
echo
echo "Logs : docker compose logs -f backend   |   docker compose ps"
