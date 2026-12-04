---
hide:
  - navigation
  - toc
---

# DeDeFIA

**Diagnostic et Évaluation de la Défense Exposée**

Plateforme open source d'audit cybersécurité web : scans automatiques, agents IA orchestrés et rapports actionnables en français. Conçue pour les organisations qui n'ont pas d'équipe SOC dédiée.

[Démarrer](demarrage.md){ .md-button .md-button--primary }
[Documentation](workflow.md){ .md-button }
[GitHub](https://github.com/TresorAlad/DeDeFIA){ .md-button }

---

## Ce que fait DeDeFIA

DeDeFIA remplace un scanner isolé par un parcours complet :

1. Enregistrement d'une plateforme web et **vérification de propriété** du domaine
2. Audit automatisé via l'un de deux moteurs (**agents IA** ou **scanners**)
3. **Score de sécurité**, priorisation des risques et plan de correction
4. **Assistant conversationnel** pour interroger le rapport

Les audits portent exclusivement sur des cibles publiques dont la propriété a été prouvée. Aucune exploitation offensive n'est réalisée.

---

## Fonctionnalités

<div class="grid cards" markdown>

-   :material-radar: **Audit**

    ---

    Découverte de surface (Amass), vulnérabilités (Nuclei), TLS (sslyze), en-têtes HTTP

-   :material-robot: **Agents IA**

    ---

    Orchestration multi-agents avec graphe d'activité en direct

-   :material-file-chart: **Rapport**

    ---

    Score /100, catégories, recommandations détaillées, export PDF

-   :material-chart-timeline-variant: **Suivi**

    ---

    Diff entre audits, suivi des corrections, badge public SVG

-   :material-cog-sync: **Automatisation**

    ---

    Audits planifiés, gate CI via API

-   :material-chat: **Assistant**

    ---

    Chatbot Mistral avec function calling sur le rapport

</div>

---

## Stack

| Composant | Technologie |
|-----------|-------------|
| Frontend | React 18, Vite 5, Tailwind CSS 3 |
| API | FastAPI, JWT, SQLAlchemy |
| Jobs | Redis, RQ |
| Scanners | Amass, Nuclei, sslyze |
| IA | Mistral (`mistral-small-latest`), Claude via dede-agent |
| Base de données | PostgreSQL (SQLite en mode démo Docker) |

---

## Licence

Projet open source sous licence **[MIT](https://github.com/TresorAlad/DeDeFIA/blob/main/LICENSE)**.

Le bouton **GitHub** en haut à droite de cette page mène au dépôt source.
