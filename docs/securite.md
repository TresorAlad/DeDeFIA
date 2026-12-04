# Sécurité

## Principes

- Audits **non intrusifs** uniquement (pas d'exploitation offensive dans le produit)
- **Vérification de propriété** obligatoire avant audit (sauf mode démo)
- Cibles **publiques** uniquement — protection SSRF contre les réseaux privés / internes
- **JWT** avec expiration par inactivité
- **Cloisonnement** des données par organisation
- Secrets **hors dépôt** (`.env`, clés, certificats)

## Secrets et dépôt

Ne committez jamais :

- fichiers `.env` (sauf `*.example`)
- clés `.pem` / `.key`
- tokens `INTERNAL_SERVICE_TOKEN`, `DEDE_AGENT_TOKEN`, `JWT_SECRET`
- `datasources.yaml` Amass avec clés OSINT

Le fichier `DEDE_key.pem` local est déjà ignoré par `.gitignore`.

## Services internes

`engine` et `agent-service` doivent rester sur le réseau privé / localhost et être protégés par Bearer token.

## Signalement responsable

Si vous découvrez une vulnérabilité dans DeDeFIA, ouvrez une issue **privée** ou contactez les mainteneurs via GitHub sans publier d'exploit.
