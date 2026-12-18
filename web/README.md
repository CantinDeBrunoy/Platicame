# Platícame — front web

Interface de Platícame : React 18 + TypeScript + Vite, Tailwind 4, composants façon shadcn/ui, Recharts.
Textes en français ; Profe parle espagnol d'Amérique latine.

## Lancer

Node 24 et npm 11.

```sh
cd web
npm ci
npm run dev          # http://127.0.0.1:5173
```

Le serveur de dev relaie `/api` vers le backend (`http://127.0.0.1:8000`, ou la variable `PLATICAME_BACKEND`).
Il n'écoute que sur la machine (`127.0.0.1`) ; pour l'ouvrir au réseau local, le demander explicitement avec
`PLATICAME_WEB_HOST=0.0.0.0`.
Pour voir de vraies données, lancer le backend depuis la racine du dépôt :

```sh
python scripts/seed_demo.py              # base de démonstration (Camille, B1)
uvicorn app.api.main:app --port 8000
```

## Mode démo

Si le backend ne répond pas à `GET /api/health`, le front passe tout seul en mode démo : données simulées d'une
apprenante fictive (Camille, B1.1), signalées par la pastille « Mode démo · données simulées ».
`VITE_USE_MOCKS=true` (voir `.env.example`) force ce mode.

Sans voix disponible (route `POST /api/offer` absente, micro refusé, connexion WebRTC impossible), l'appel et l'examen
sont joués par un simulateur scripté ; l'écran l'indique (« Appel simulé »).

## Commandes

| Commande            | Rôle                                       |
| ------------------- | ------------------------------------------ |
| `npm run dev`       | serveur de développement                   |
| `npm run build`     | vérification des types puis build de prod  |
| `npm run preview`   | sert le build (avec le même relais `/api`) |
| `npm run lint`      | ESLint (React, hooks, accessibilité)       |
| `npm run typecheck` | TypeScript sans émission                   |
| `npm test`          | Vitest + Testing Library                   |
| `npm run format`    | Prettier sur `src/`                        |

## Changer le style

Tout le style passe par un seul fichier : [`src/theme/theme.css`](src/theme/theme.css). Il définit les jetons
(couleurs, rayons, ombres, polices) du thème clair « sable » et du thème sombre « noche », puis les expose à Tailwind
(`@theme inline`). Les composants n'utilisent aucune couleur en dur : modifier un jeton suffit.

Direction actuelle : « Chaleur Humaine » (`design/gpt/2026-12-18/tokens/chaleur-humaine.json`). Polices Fraunces
(titres) et Manrope (texte, chiffres tabulaires), embarquées par `@fontsource`. L'accent terracotta `--accent` sert aux
boutons, icônes et grands textes ; les petits textes terracotta utilisent `--accent-strong` (contraste ≥ 4,5:1). Le
mode sombre « noche » est un brun chaud, utilisé par l'examen.

## Organisation

- `src/api/` : types du contrat, client REST, mode démo (`mocks/`), hooks de chargement.
- `src/call/` : `useCall()` (WebRTC + protocole RTVI de Pipecat vers `POST /api/offer`), simulateur d'appel, scénarios.
- `src/screens/` : les 10 écrans ; `src/layout/` : coque (barre latérale, navigation mobile) ; `src/ui/` : composants.
- `src/lib/` : règles partagées (niveau d'une compétence à 12/20, bandes de notes, libellés, dates).
- `captures/` : captures de chaque écran, bureau (1440 px) et mobile (375 px), en mode démo.
