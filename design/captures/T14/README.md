# Captures T14 : la nouvelle Profe dans l'application

Le front tourne en mode démo (`VITE_USE_MOCKS=true`). Les captures sont faites avec Chrome sans interface, piloté par le protocole DevTools. Pour chaque état, on attend que l'appel simulé y passe de lui-même, pour que l'étiquette d'état soit juste. Pour « parle », on prend une image où la bouche est ouverte.

**À regarder en premier :**
- `comparaison-original-vs-appli.png` : l'original de GPT à côté de Profe dans l'application, en bureau clair, en bureau sombre et sur mobile. Le dessin est le même.
- `animation-parle-puis-ecoute.webp` : 11 s, à ouvrir dans un navigateur. Profe parle pendant 4,5 s, puis écoute, avec deux clignements (vers 4,6 s et 8,3 s), la respiration et un léger hochement.
- `appel-bureau-clair-listening.png`, `appel-mobile-clair-listening.png` et `examen-bureau-speaking.png`.

**Toutes les captures :**
- **Écran d'appel**, en 1440 × 900 et en 375 × 812 (DPR 2), en clair et en sombre, pour les 4 états : `appel-{bureau|mobile}-{clair|sombre}-{listening|thinking|speaking|waiting_patiently}.png`.
- **Examen**, en thème sombre : `examen-intro-bureau.png`, `examen-bureau-listening.png`, `examen-bureau-speaking.png` et `examen-mobile.png`. Profe y apparaît en vignette ronde de 132 px.
- **Autres vignettes** :
  - `accueil-bienvenue-{bureau|mobile}.png` : vignette de 120 px, en état « parle » ;
  - `fin-appel-bureau.png` et `fin-examen-bureau.png` : l'état « réfléchit ».
- **Contrôles du détourage** :
  - `calques-sur-fond-sombre.png` : la base et les 4 calques, sur le brun du thème sombre ;
  - `clignement-dans-l-appli.png` : trois images autour d'un clignement.

Le décor (salon et bureau en SVG) est provisoire. Le 18/12, l'utilisateur a demandé de le refaire en image GPT : voir `prompts/08_gpt_decor.md`.
