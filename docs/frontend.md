# Frontend

Interface React de la plateforme DeDeFIA.

## Stack

| Technologie | Rôle |
|-------------|------|
| React 18 | Interface utilisateur |
| Vite 5 | Serveur de développement et build |
| React Router 7 | Navigation SPA |
| Tailwind CSS 3 | Styles |
| Material Symbols | Icônes (police auto-hébergée) |

## Installation

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Variable principale : `VITE_API_URL` (ex. `http://127.0.0.1:8000`).

En Docker, nginx reverse-proxy `/api` vers le backend : l'URL relative suffit.

## Arborescence

```
frontend/
├── scripts/build-icon-font.mjs
├── src/
│   ├── api/           # Client HTTP + session JWT
│   ├── components/
│   ├── hooks/
│   ├── pages/
│   ├── App.jsx
│   └── main.jsx
├── package.json
└── vite.config.js
```

## Pages typiques

- Authentification (inscription / connexion)
- Dashboard et onboarding
- Plateformes et vérification
- Audits (lancement, progression)
- Rapport (score, findings, graphe agents)
- Chatbot
- Pages légales publiques

## Build production

```bash
cd frontend
npm ci
npm run build
```
