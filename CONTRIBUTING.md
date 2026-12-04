# Contribuer à DeDeFIA

Merci de votre intérêt pour DeDeFIA. Ce guide décrit comment proposer des améliorations de façon claire et sûre.

## Avant de commencer

1. Lisez la [documentation](https://tresoralad.github.io/DeDeFIA/).
2. Vérifiez les issues ouvertes pour éviter les doublons.
3. Pour un changement large (API, sécurité, architecture), ouvrez d'abord une issue de discussion.

## Environnement de développement

```bash
git clone https://github.com/TresorAlad/DeDeFIA.git
cd DeDeFIA
cp .env.docker.example .env
./docker-up.sh
```

Ou installation manuelle : voir [Installation](https://tresoralad.github.io/DeDeFIA/installation/).

## Règles de contribution

- **Pas d'exploitation offensive** : les audits restent non intrusifs et limités aux cibles dont la propriété est prouvée.
- **Pas de secrets** dans les commits (`.env`, clés API, certificats, tokens).
- **Français** pour la documentation utilisateur et les messages destinés aux clients.
- **Tests** : ajoutez ou mettez à jour les tests concernés (backend, scanners, agent-service, frontend build).

## Processus de pull request

1. Créez une branche depuis `main` (`feat/...`, `fix/...`, `docs/...`).
2. Commits clairs et ciblés.
3. Vérifiez localement (build frontend, tests Python concernés).
4. Décrivez le problème, la solution et la façon de tester dans la PR.

> GitHub Actions n'est pas utilisé sur ce dépôt : pas de CI distante, publication docs via `./scripts/deploy-docs.sh`.

## Documentation du site

Le site public est généré avec MkDocs Material depuis le dossier `docs/` :

```bash
pip install -r requirements-docs.txt
mkdocs serve
```

Publication du site (sans GitHub Actions) :

```bash
./scripts/deploy-docs.sh
```

Cela pousse la branche `gh-pages`. Sur le dépôt : **Settings → Pages → Deploy from a branch → `gh-pages` / root**.
