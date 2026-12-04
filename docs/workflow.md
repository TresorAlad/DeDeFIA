# Workflow complet

Ce guide décrit le parcours de bout en bout : de l'inscription au rapport, puis au suivi des corrections.

## Vue d'ensemble

```mermaid
flowchart TD
  signup[Inscription ou connexion]
  platform[Ajout plateforme]
  verify[Vérification propriété]
  launch[Lancement audit]
  engines{Moteur}
  scanners[Moteur scanners]
  agents[Moteur agents IA]
  score[Score et rapport]
  chat[Chatbot]
  follow[Suivi et diffs]

  signup --> platform --> verify --> launch
  launch --> engines
  engines -->|scanners| scanners
  engines -->|agents| agents
  scanners --> score
  agents --> score
  score --> chat
  score --> follow
```

## 1. Compte et espace de travail

1. Créez un compte ou connectez-vous.
2. Une organisation / workspace isole vos données.
3. Le guide interactif (OnboardingTour) accompagne la première visite du tableau de bord.

## 2. Enregistrer une plateforme

Ajoutez une plateforme avec :

- un **domaine** (ex. `exemple.com`)
- une **URL** de base (ex. `https://exemple.com`)

Seules les cibles **publiques** sont acceptées. Les adresses privées / internes sont refusées (protection SSRF).

## 3. Vérifier la propriété du domaine

Avant tout audit, DeDeFIA exige une preuve de propriété.

**Production** : publiez le fichier demandé sur :

```text
https://votre-domaine/.well-known/dede-verification.txt
```

Puis cliquez sur « Vérifier la propriété » dans l'interface.

**Développement** : avec `ALLOW_DEV_AUTO_VERIFY=true`, la vérification est instantanée.

!!! warning "Règle métier"
    Sans plateforme `verified`, aucun audit n'est lancé (hors mode démo).

## 4. Lancer un audit

Choisissez le moteur au lancement :

| Moteur | Comportement |
|--------|----------------|
| `scanners` | Pipeline déterministe : Amass → Nuclei → TLS → en-têtes → score → synthèse Mistral |
| `agents` | Équipe d'agents IA (dede-agent) avec graphe d'orchestration en direct |

Le backend crée un job **Redis / RQ**. Le worker appelle le microservice correspondant (`engine` ou `agent-service`).

## 5. Suivre la progression

Pendant l'exécution :

- l'UI affiche la progression du job ;
- pour le moteur `agents`, le **transcript / graphe** des agents est disponible en temps quasi réel ;
- à la fin, le rapport est persisté en base.

## 6. Consulter le rapport

Le rapport inclut typiquement :

- un **score global /100** et un niveau de risque ;
- des catégories et findings structurés ;
- des **recommandations** et un plan de correction ;
- un **export PDF** ;
- un badge public SVG (si activé).

Vous pouvez relancer une analyse LLM (`reanalyze`) sans nouveau scan lorsque les données brutes sont déjà stockées.

## 7. Interroger le rapport (chatbot)

L'assistant conversationnel (Mistral) répond en français avec *function calling* :

- score et synthèse ;
- liste / détail des vulnérabilités ;
- recommandation par index.

## 8. Suivi dans le temps

- comparer deux audits (**diff**) ;
- suivre l'état des corrections ;
- automatiser via **audits planifiés** ou **gate CI** (API).

## Récapitulatif technique

| Étape | Composant |
|-------|-----------|
| Auth JWT | `backend` |
| Plateformes + vérif | `backend` |
| File d'attente | Redis + RQ (`worker`) |
| Scanners + IA | `engine` (:8001) |
| Agents IA | `agent-service` (:8002) |
| UI | `frontend` (React) |

Pour le détail des modules, voir [Architecture](architecture.md).
