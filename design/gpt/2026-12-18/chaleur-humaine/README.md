# Chaleur Humaine — direction retenue (2026-12-18)

Choix de l'utilisateur, d'après la planche `../illustre-2-chaleur-humaine-epure-aventure.png` (colonne 1). GPT a ensuite donné les tokens complets et 6 planches de cette direction.

**Référence des couleurs : [../tokens/chaleur-humaine.json](../tokens/chaleur-humaine.json)**, et non les palettes recopiées sur les images (le générateur d'images y a remis les couleurs de Casa Editorial).

## L'esprit (d'après GPT)
- Profe est un personnage illustré en 2D : contours brun foncé, formes rondes, aplats chauds, ombres simples. Il porte des lunettes rondes, des cheveux bouclés, un pull terracotta et a un sourire discret.
- Quatre états :
  - écoute : tête un peu inclinée, respiration lente ;
  - réfléchit : regard détourné, air concentré, sans indicateur de chargement ;
  - parle : bouche animée et légères variations de posture ;
  - attend : sourire léger, aucune animation qui presse l'élève.
- Le décor est un salon : étagères en bois, livres, plantes, fenêtre lumineuse. Il donne de la personnalité à Profe sans concurrencer son visage.
- Les motifs végétaux sont discrets (grandes feuilles, agave). Les dégradés sont presque absents, avec au plus de douces transitions de lumière.
- Les icônes ont un trait brun foncé ou vert agave et des formes arrondies.
- Le mode sombre est brun chaud, jamais noir, pour l'appel et l'examen. L'examen de la planche 6 est en vert sombre : préférer le brun de la planche 4.
- Polices : Fraunces 600/700 pour les titres, Manrope 400 à 800 pour le texte et les notes, avec des chiffres tabulaires.

## Images
- `1-appel-desktop.png` : l'écran d'appel seul. C'est la référence principale.
- `4-planche.png` et `6-planche.png` : les 6 écrans (appel desktop et mobile, tableau de bord, bilan, examen de départ, carnet et bulletin).
- `2-planche.png`, `3-planche.png` et `5-planche.png` : des variantes de la même planche.

## Contrastes recalculés (manager)
- **Texte :**
  - Texte principal sur fond : 13,4:1 en clair, 15,6:1 en sombre.
  - Texte secondaire : 6,1:1 en clair, 9,8:1 en sombre.
  - Succès, alerte et erreur sur fond : au moins 4,9:1.
- **Boutons :** blanc sur terracotta, 4,61:1 ; brun sur orange en sombre, 6,09:1.
- **Points d'attention :**
  - L'accent `#C4512B` sur fond clair ne fait que 4,07:1 : il faut le réserver aux boutons, icônes et grands textes (18,66 px en gras ou plus), jamais à du petit texte.
  - Avec du texte blanc, les niveaux A1, A2 et B2 font moins de 4,5:1 : badge en grand gras, ou texte foncé sur une teinte claire du niveau.
- **Erreurs de langue des images :** les corrections affichées sont dans le bon sens (« He ido al mercado ayer → Fui al mercado ayer »). Seule exception : une ligne du carnet de la planche 4 montre « Fui al mercado ayer » comme une erreur, ce qui n'est pas un modèle à suivre.
