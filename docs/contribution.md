# Contribuer

DeDeFIA est un projet open source sous licence MIT.

## Comment contribuer

1. Lisez le [workflow](workflow.md) et l'[architecture](architecture.md).
2. Forkez le dépôt et créez une branche (`feat/...`, `fix/...`, `docs/...`).
3. Respectez les règles : pas de secrets, pas d'exploitation offensive, docs utilisateur en français.
4. Ouvrez une pull request avec description du problème, de la solution et du plan de test.

Guide détaillé : [CONTRIBUTING.md](https://github.com/TresorAlad/DeDeFIA/blob/main/CONTRIBUTING.md) à la racine du dépôt.

## Documentation du site

```bash
pip install -r requirements-docs.txt
mkdocs serve
```

Puis ouvrez http://127.0.0.1:8000 — le contenu vit dans `docs/`, la config dans `mkdocs.yml`.

Publication du site :

```bash
./scripts/deploy-docs.sh
```

Configurez **Settings → Pages → branche `gh-pages` (root)**.  
URL : **https://tresoralad.github.io/DeDeFIA/**

Pas de GitHub Actions sur ce dépôt (évite les échecs liés au compte).
