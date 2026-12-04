#!/usr/bin/env bash
# Publie le site MkDocs sur la branche gh-pages (sans GitHub Actions).
# Prérequis : Pages configuré sur la branche gh-pages / racine.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv-docs/bin/mkdocs ]]; then
  python3 -m venv .venv-docs
  .venv-docs/bin/pip install -r requirements-docs.txt
fi

# --force : écrase gh-pages ; ne touche pas à main
NO_MKDOCS_2_WARNING=1 .venv-docs/bin/mkdocs gh-deploy --force --clean --message "docs: publish site"

echo
echo "Site : https://tresoralad.github.io/DeDeFIA/"
echo "Sur GitHub : Settings → Pages → Branch = gh-pages / (root)"
