# Platícame — premières maquettes (T11)

Direction visuelle de l'interface, à valider puis à donner à GPT comme référence (voir `prompts/01_gpt_interface.md`).

- **Canevas Claude design (privé)** : https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C
- **Maquettes HTML autonomes**, sans réseau ni dépendance : `design/maquettes/` (ouvrir directement dans un navigateur ; elles sont responsives, essayez 1440 px et 375 px).
- **Captures PNG** : `design/captures/` (desktop et mobile pour chaque écran).
- **Sources** : `design/_source/` (voir « Régénérer » en bas).

## Écrans

| # | Écran | Planche du canevas | Fichier local | Captures |
|---|---|---|---|---|
| 1 | Appel — desktop, état « parle » : Profe dessiné dans son salon, sous-titres en bulles, cartes de correction, boutons en relief | [Main](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Main) | `01-appel-desktop.html` | `01-appel-desktop.png` |
| 1 | Appel — mobile, état « attend patiemment », dernière correction sous les bulles | [Appel-mobile](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Appel-mobile) | `01-appel-mobile.html` | `01-appel-mobile.png` |
| 1 | Appel — les 4 poses de Profe (écoute, réfléchit, parle, attend patiemment) | [Appel-etats](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Appel-etats) | `01-appel-etats.html` | `01-appel-etats(-mobile).png` |
| 2 | Tableau de bord | [Tableau-de-bord](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Tableau-de-bord) | `02-tableau-de-bord.html` | `02-tableau-de-bord(-mobile).png` |
| 3 | Bilan d'appel | [Bilan-appel](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Bilan-appel) | `03-bilan-appel.html` | `03-bilan-appel(-mobile).png` |
| 4 | Carnet de notes — onglet Notes | [Carnet-notes](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Carnet-notes) | `04-carnet-notes.html` | `04-carnet-notes(-mobile).png` |
| 4 | Bulletin de la semaine (onglet Bulletins) | [Bulletin](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Bulletin) | `04-bulletin.html` | `04-bulletin(-mobile).png` |
| 5 | Examen de départ — en cours (épreuve Comprensión) | [Examen](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Examen) | `05-examen.html` | `05-examen(-mobile).png` |
| 5 | Bulletin d'examen | [Bulletin-examen](https://claude.ai/artifact/5yJcctT9qT3jo91vu7y29C#artboard-Bulletin-examen) | `05-bulletin-examen.html` | `05-bulletin-examen(-mobile).png` |

**Écran d'appel « personnage ».** L'utilisateur a demandé un appel avec les finitions d'un appel vidéo d'application d'apprentissage : il remplace la première version (avatar « P » sur fond sombre, toujours dans l'historique git). Profe est un personnage original, dessiné en SVG (cheveux bouclés, lunettes rondes, pull terracotta) dans un salon aux couleurs de la palette : fenêtre, agaves, étagère. Il est animé en CSS selon l'état. Les sous-titres sont des bulles posées sur la scène, les corrections des cartes en relief, et la barre du bas des boutons « 3D » autour d'un gros bouton micro. Le tout en *Nunito* (arrondie). Rien n'est repris d'une application existante : ni personnage, ni marque, ni couleur, ni police. L'examen montre le même personnage en portrait rond, sur son fond sombre.

Pas encore maquettés : onboarding, parcours de compétences, révisions, scénarios, paramètres (écrans 6 à 10 du brief).

## Choix visuels

**Ambiance.** Sobre et chaleureuse, comme un appel avec un vrai prof. L'écran d'appel est une scène illustrée en mode clair, plein écran et sans navigation ; l'examen est en mode sombre « noche » ; le reste est en mode clair « sable ». Pas de cliché (ni sombrero ni piñata), pas d'emoji, pas de logo : le nom « Platícame » est écrit en toutes lettres, avec le « í » en terracotta.

### Palette — mode clair « sable »

| Rôle | Hex |
|---|---|
| Fond de page | `#F4ECDF` |
| Surface (cartes, barre latérale) | `#FBF7F0` |
| Surface surélevée | `#FFFFFF` |
| Bordures | `#E8DBC6` (renforcée `#D6C3A6`) |
| Texte | `#2A1F1A` |
| Texte secondaire | `#66544A` (6,1:1 sur le fond) |
| Texte discret | `#8A7A6E` (seulement en 12 px et plus, hors texte essentiel) |
| Terracotta (action principale) | `#B4502D` ; foncé `#8F3B1E` ; teinte `#F6E0D5` |
| Vert agave (ta voix, réussite, bouton Réviser) | `#2F6E55` ; foncé `#1F5F3F` ; teinte `#DCEBE2` |
| Jaune maïs (accent : patience, compteurs, mission) | `#E3AE2F` ; teinte `#FAEBC4` |
| Turquoise (catégories d'erreurs, valeurs techniques) | `#1A6E75` ; teinte `#D7ECEC` |
| Rouge raccrocher | `#C0281F` |
| Surlignage d'erreur | fond `#F9D9C9`, texte `#7A2E14`, soulignement ondulé terracotta |

### Palette — mode sombre « noche »

| Rôle | Hex |
|---|---|
| Fond | `#17120F` |
| Surface | `#211A16` |
| Surface surélevée | `#2E2520` |
| Bordures | `#43372F` |
| Texte / secondaire / discret | `#F4EADD` / `#BFAE9F` / `#9E8D80` |
| Terracotta clair (voix de Profe, accent) | `#E27A52` |
| Agave clair (ta voix) | `#7BC09B` |
| Maïs (patience) | `#F0C44E` |
| Turquoise clair | `#6FC3C8` |
| Surlignage d'erreur | fond `#5A2A18`, texte `#FFD9C7` |

### Niveaux CECR — même couleur partout (badges, parcours, examens)

| A1 | A2 | B1 | B2 | C1 | C2 |
|---|---|---|---|---|---|
| `#D9A441`, texte `#2A1F1A` | `#C27A2C`, texte `#2A1F1A` | `#B4502D`, texte blanc | `#8A4466`, texte blanc | `#1E7380`, texte blanc | `#2E4A7A`, texte blanc |

Une rampe chaude → froide, de clarté décroissante : on distingue les niveaux même sans percevoir les teintes, et elle ne se confond pas avec les couleurs des notes. Le sous-niveau s'affiche dans le badge du niveau (« B1.1 »).

**Règle unique pour le niveau d'une compétence** (accueil, bulletins, bulletin d'examen, parcours) : le niveau affiché à côté d'une note de compétence est le niveau visé (celui de l'apprenant, ex. B1) si la note est d'au moins 12/20 (niveau visé atteint), sinon le niveau inférieur (ex. A2). Exemples avec un apprenant B1 : 13,5 → B1, 12,0 → B1, 11,9 → A2, 9,4 → A2. Cette règle est la même que celle des notes (« 12 = niveau maîtrisé »). Le niveau global de l'apprenant (« B1.1 ») ne change, lui, que par un examen de passage.

### Notes sur 20 — pastilles (fond / texte)

| < 8 | 8 – 11,9 | 12 – 15,9 | ≥ 16 |
|---|---|---|---|
| `#FBE3E0` / `#A3211A` | `#FCEBD7` / `#9A5410` | `#E1F0E5` / `#2F7148` | `#1F5F3F` / blanc + petite étoile |

En mode sombre : `#4A1E1A`/`#FFB4AB`, `#47301A`/`#FFC98F`, `#1E3A2A`/`#9AD9B0`, `#9AD9B0`/`#10241A`. Les notes s'écrivent avec une virgule (« 13,4 ») en chiffres tabulaires. Les jauges des notes utilisent les mêmes couleurs, en plein : `#D9822B`, `#3F8F5E`, `#1F5F3F`. Tendances : ↑ `#2F7148`, ↓ `#A3211A`, → `#8A7A6E`.

### Typographies

- **Titres** : *Bricolage Grotesque* (600, 700, 800), une grotesque avec du caractère, chaleureuse sans être folklorique. Grands chiffres des notes, logotype.
- **Texte** : *Inter* (400 à 700), chiffres tabulaires pour les notes, les durées et les minuteurs.
- Les deux sont des Google Fonts, chargées dans le canevas. Les fichiers locaux n'utilisent pas le réseau : ils retombent sur Segoe UI ou la police système, donc les captures PNG montrent cette police de repli.
- **Écran d'appel** : *Nunito* (600 à 900), arrondie, pour tout l'écran et la planche des poses de Profe. Repli Segoe UI hors ligne.
- Échelle : titre de page 30 px (25 px en mobile), titre de carte 20 px, texte 15 px, libellés en petites capitales 12 px espacées de 0,08 em. Bulles de sous-titres d'appel : 20 px en desktop, 17 px en mobile.

### Formes et composants clés

- Rayons : 8 / 14 / 22 px (cartes 22 px), boutons en pilule, zones cliquables de 44 px minimum.
- **Personnage de Profe** (`_source/src/_profe.svg` et `_profe.css`, partagés par l'appel et la planche des poses) : scène SVG 800×600 recadrée au centre, pose choisie par `data-state` (événement `state`) :
  - `listening` : tête penchée, petits hochements, sourire ; anneau vert agave autour du micro, qui suit ta voix ;
  - `thinking` : regard en l'air, un sourcil levé, bouche en « o », bulle blanche à trois points ; pastille « Profe réfléchit… » turquoise ;
  - `speaking` : bouche qui s'ouvre au rythme de la voix, tête qui balance ; pastille « Profe parle » terracotta ;
  - `waiting_patiently` : sourire, respiration très lente, anneau du micro jaune maïs, pastille « Prends ton temps » et rappel « Pas de pression », sans aucun minuteur.
  Clignement des yeux toutes les 4,5 s dans tous les états. Les animations s'arrêtent avec `prefers-reduced-motion`.
- **Sous-titres** : bulles blanches (Profe, étiquette terracotta, à gauche) et vert agave (Toi, à droite), rayon 22 px, ombre pleine de 4 px. Le mot en cours de Profe est surligné en maïs, la fin pas encore prononcée est en `#B9A897`. Ta phrase s'écrit avec un curseur, et ta faute est surlignée en `#F9D9C9` avec un soulignement ondulé terracotta.
- **Carte de correction** (`ErrorItem`) : carte blanche en relief (bordure 2 px `#E8DBC6`, ombre pleine 0 4px), catégorie en pastille turquoise, erreur surlignée → correction en vert avec une coche → explication en français. La plus récente est bordée de terracotta clair `#E27A52`. En mobile, seule la plus récente est affichée, sous les bulles.
- **Barre d'appel** : boutons en relief de 56 px (ombre pleine 0 4px, enfoncés de 4 px au clic, actifs en vert agave clair via `aria-pressed`) : Aide en français, Sous-titres, Corrections. Au centre, gros bouton micro rond de 76 px vert agave. Raccrocher est rouge `#C0281F` avec une ombre `#8E1C15`. En mobile, les boutons s'empilent icône sur libellé court (Aide, Texte, Fautes, Fin).
- **Examen** : Profe en portrait rond de 168 px (130 px en mobile), recadré sur le visage à partir du même personnage, pose « parle », bordé de `#2E2520` avec des anneaux terracotta. Frise de 5 segments (Charla, Comprensión, Gramática, Juego de rol, Opinión) avec minuteur de l'épreuve. Pas de panneau de corrections ni de bouton d'aide. Sous-titres masqués pendant Comprensión, avec un bouton « Afficher quand même ».
- **Navigation** : barre latérale de 244 px en desktop, barre du bas à 6 onglets en mobile (libellés courts : Carnet, Réglages). Le nombre de révisions dues est affiché dans une pastille maïs.
- **Bulletin** : feuille blanc cassé avec un filet épais sous l'en-tête, vrai tableau (compétence, coefficient, moyenne, niveau, évolution), appréciation sur fond sable, objectif encadré en pointillés.
- **Radar des 6 compétences** : polygone terracotta à 18 % d'opacité, plus un hexagone en pointillés agave pour le seuil 12/20 (niveau maîtrisé).

## Données affichées et contrat d'API

Toutes les données viennent des champs du contrat (`prompts/01_gpt_interface.md`, `app/shared/types.py`) :

- tableau de bord : `Profile` (`globalLevel`, `progressToNext`, `skills[].grade20/level/trend`, `streakDays`, `xp`, `dueReviews`, `dailyMission`, `nextExam.targetLevel/unlocked/conditions[]`) ;
- appel : `LiveEvent` (`state`, `transcript`, `correction.error`, `latency`) ;
- bilan : `SessionReport` (`grade20`, `targetLevel`, `durationSec`, `skills`, `teacherCommentFr`, `topErrors`, `allErrors`, `newVocab`, `transcript[].errorIds`, `xpGained`, `mission`) ;
- carnet de notes : liste de `SessionReport` ;
- bulletin : `ReportCard` (`label`, `startDate`, `endDate`, `sessionsCount`, `totalMinutes`, `averageGrade20`, `skills`, `appreciationFr`, `objectiveFr`, `strengthsFr`, `weaknessesFr`) ;
- examen : `exam_section` (`section`, `remainingSec`) ; bulletin d'examen : `ExamReport` (`resultLevel`, `sections[].grade20/commentFr`, `strengthsFr`, `weaknessesFr`, `studyPlanFr`).

Les catégories d'erreurs affichées correspondent à `ErrorCategory` (`ser_estar`, `preterito_perfecto`, `subjuntivo`…), avec un libellé lisible. Les moyennes sont recalculées avec les coefficients du plan (compréhension, aisance et grammaire 20 % ; vocabulaire et interaction 15 % ; prononciation 10 %).

Point à trancher : `nextExam.targetLevel` est un `CefrLevel` (« B2 »), alors que la barre de progression vise le sous-niveau suivant (« B1.2 »). La maquette affiche les deux tels quels.

## Paragraphe à coller dans GPT

> Pour le style visuel, reprends exactement cette direction (maquettes de référence fournies) : ambiance chaleureuse et sobre, inspirée de l'Amérique latine sans cliché. Mode clair « sable » : fond `#F4ECDF`, cartes `#FBF7F0` avec une bordure `#E8DBC6` et un rayon de 22 px, texte `#2A1F1A`, texte secondaire `#66544A`. Action principale terracotta `#B4502D` (foncé `#8F3B1E`, teinte `#F6E0D5`), vert agave `#2F6E55` pour la voix de l'apprenant et la réussite, jaune maïs `#E3AE2F` comme accent (patience, compteurs), turquoise `#1A6E75` pour les catégories d'erreurs, rouge `#C0281F` réservé au bouton Raccrocher. L'examen est en mode sombre « noche » : fond `#17120F`, surfaces `#211A16` et `#2E2520`, bordures `#43372F`, texte `#F4EADD` et `#BFAE9F`, terracotta clair `#E27A52`, agave clair `#7BC09B`, maïs `#F0C44E`. Niveaux CECR, partout la même couleur : A1 `#D9A441` et A2 `#C27A2C` (texte sombre), B1 `#B4502D`, B2 `#8A4466`, C1 `#1E7380`, C2 `#2E4A7A` (texte blanc). Niveau affiché pour une compétence : le niveau visé si la note est d'au moins 12/20, sinon le niveau inférieur (apprenant B1 : 12,0 → B1, 11,9 → A2) ; le niveau global ne change que par un examen de passage. Notes sur 20 en pastilles : < 8 fond `#FBE3E0` texte `#A3211A` ; 8–11,9 `#FCEBD7`/`#9A5410` ; 12–15,9 `#E1F0E5`/`#2F7148` ; ≥ 16 fond `#1F5F3F` texte blanc avec une petite étoile ; virgule décimale et chiffres tabulaires. Typographies : Bricolage Grotesque (600–800) pour les titres et les grands chiffres ; Inter pour le texte ; Nunito (600–900) pour tout l'écran d'appel (via @fontsource). Écran d'appel : une scène illustrée en mode clair, dans un grand cadre arrondi (rayon 32 px, ombre pleine de 6 px). Profe y est un personnage original dessiné en SVG (cheveux bouclés noirs, lunettes rondes, peau mate, pull terracotta), dans un salon aux couleurs de la palette (fenêtre avec agaves et soleil maïs, étagère de livres). Ne reprends aucun personnage, aucune couleur ni aucune police d'une application existante. Sa pose suit l'état : écoute = tête penchée, hochements, sourire ; réfléchit = regard en l'air, sourcil levé, bulle à trois points ; parle = bouche animée, tête qui balance ; attend patiemment = sourire, respiration lente, « Prends ton temps », sans minuteur. Clignement des yeux régulier. Respecte prefers-reduced-motion. Sous-titres en bulles posées sur la scène : Profe en blanc à gauche, moi en vert agave clair à droite. Le mot en cours est surligné en maïs, et ma faute est surlignée avec un soulignement ondulé terracotta. Cartes de correction en relief (bordure 2 px, ombre pleine de 4 px) : pastille de catégorie turquoise, erreur surlignée (`#F9D9C9`) → correction en vert avec une coche → explication en français. Barre d'appel en boutons « 3D » de 56 px (ombre pleine de 4 px, enfoncés au clic), gros bouton micro rond vert agave au centre avec un anneau de niveau (vert quand Profe écoute, maïs quand il attend), Raccrocher en rouge. Pendant l'examen (mode sombre), le même personnage apparaît en portrait rond recadré sur le visage, entouré d'anneaux terracotta quand il parle. Navigation : barre latérale de 244 px en desktop, barre du bas à 6 onglets en mobile. Boutons en pilule, zones cliquables d'au moins 44 px, aucun emoji (icônes au trait, par exemple lucide-react), aucun dégradé décoratif.

## Régénérer

Les fichiers de `design/maquettes/` sont générés à partir de `design/_source/src/` (une source par écran, plus `base.css` pour le système commun) :

```
python design/_source/gen_carnet.py                 # tableau du carnet (moyennes calculées)
CANVAS_OUT=<dossier> python design/_source/build.py <racine du dépôt> [slug…]
bash design/_source/shot.sh <racine> <slug> <largeur> <hauteur> <nom-capture> [dossier de travail]   # capture via Chrome sans interface
# dossier de travail par défaut : $TMPDIR/platicame-shot (ou /tmp) ; autre Chrome : variable CHROME
```

`build.py` écrit aussi les planches `.dc.html` du canevas dans `<dossier>/project/`.
