#!/usr/bin/env bash
# Configure les secrets GitHub Actions pour l audit CI DeDeFIA.
#
# Prerequis :
#   - gh auth login (compte TresorAlad)
#   - Backend DeDeFIA deploye et accessible sur Internet
#   - Plateforme verifiee + jeton CI genere dans l interface
#
# Usage :
#   ./scripts/setup_github_ci_secrets.sh \
#     https://votre-api.example.com \
#     1 \
#     votre_jeton_ci
#
# Ou mode interactif :
#   ./scripts/setup_github_ci_secrets.sh

set -euo pipefail

REPO="${GITHUB_REPO:-TresorAlad/DeDeFIA}"

if ! command -v gh >/dev/null 2>&1; then
  echo "Erreur : installez GitHub CLI (gh) et lancez gh auth login"
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "Erreur : gh auth login requis"
  exit 1
fi

API_URL="${1:-}"
PLATFORM_ID="${2:-}"
CI_TOKEN="${3:-}"

if [ -z "$API_URL" ]; then
  read -r -p "URL publique de l API DeDeFIA (DEDE_API_URL) : " API_URL
fi
if [ -z "$PLATFORM_ID" ]; then
  read -r -p "ID de la plateforme (DEDE_PLATFORM_ID) : " PLATFORM_ID
fi
if [ -z "$CI_TOKEN" ]; then
  read -r -s -p "Jeton CI de la plateforme (DEDE_CI_TOKEN) : " CI_TOKEN
  echo
fi

API_URL="${API_URL%/}"

echo "Test de l API..."
if ! curl -sf "${API_URL}/health" >/dev/null; then
  echo "Attention : ${API_URL}/health ne repond pas. Verifiez l URL avant de continuer."
  read -r -p "Continuer quand meme ? (o/N) " confirm
  if [ "${confirm,,}" != "o" ]; then
    exit 1
  fi
fi

echo "Enregistrement des secrets sur ${REPO}..."
gh secret set DEDE_API_URL -R "$REPO" -b"$API_URL"
gh secret set DEDE_PLATFORM_ID -R "$REPO" -b"$PLATFORM_ID"
gh secret set DEDE_CI_TOKEN -R "$REPO" -b"$CI_TOKEN"

echo ""
echo "Secrets configures. Prochain push sur main declenchera l audit CI."
echo "Test manuel : gh workflow run dede-security-audit.yml -R ${REPO}"
