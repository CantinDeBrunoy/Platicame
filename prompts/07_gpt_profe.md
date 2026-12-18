# Prompt pour GPT : redessiner Profe, le personnage de l'appel

> À envoyer dans la conversation « Critique et directions visuelles », qui connaît déjà la direction Chaleur Humaine. Joindre `design/gpt/2026-12-18/chaleur-humaine/1-appel-desktop.png`.
> Étape 1 : trois propositions en images. L'utilisateur en choisit une. Étape 2 : le SVG découpé de celle qui a été choisie (prompt plus bas).

## Étape 1

Merci pour Chaleur Humaine, c'est la direction retenue et elle est maintenant codée dans l'application. Il reste un problème : **le personnage de Profe**, qui doit aussi changer de genre. Notre développeur l'a dessiné en SVG très géométrique (des cercles pour les cheveux, une ellipse pour le visage, des points pour les yeux), et l'utilisateur le trouve très moche. Par contre, **l'animation lui plaît** : Profe respire, cligne des yeux, hoche la tête quand il écoute, détourne le regard quand il réfléchit, bouge la bouche quand il parle et sourit quand il attend.

J'ai besoin que tu **redessines Profe**, dans l'esprit de l'image jointe (ton écran d'appel Chaleur Humaine).

**Qui est Profe :**
- **une femme** : prof d'espagnol d'Amérique latine, entre 40 et 50 ans. Sa voix de synthèse est une voix de femme mexicaine, et l'ancien dessin montrait un homme : il faut que l'image corresponde à la voix ;
- chaleureux, patient, un peu malicieux, jamais condescendant ;
- c'est **un personnage original** : il ne doit ressembler à aucune personne ni à aucun personnage existant ;
- pas de cliché (ni sombrero, ni poncho, ni moustache de caricature).

**Le style :**
- illustration 2D à plat, comme ton image : contours brun foncé, formes rondes, aplats chauds, ombres simples en 1 ou 2 tons ;
- lunettes rondes, cheveux bouclés ou ondulés (attachés ou non), pull ou gilet terracotta, sourire discret ;
- palette Chaleur Humaine : peau, cheveux et vêtements à choisir librement, mais en harmonie avec le fond #F7F0E4, l'accent #C4512B et le contour #30231C.

**Il doit pouvoir s'animer.** Il sera reconstruit en SVG avec des parties séparées :
- yeux avec paupières (clignement) ;
- regard qui se déplace (écoute : vers l'élève ; réflexion : en haut à droite) ;
- sourcils qui bougent ;
- 3 bouches : fermée neutre, sourire, ouverte pour parler ;
- tête qui s'incline légèrement ;
- buste qui respire.

Donc : **buste cadré de face ou de trois quarts léger**, visage bien lisible même à 120 px de haut sur mobile, sans mains devant le visage, et sans détail qui se perd en petit.

**Ce que je te demande :**
1. **Trois propositions différentes** de Profe, sur une seule planche. Varie l'âge apparent, la coiffure, la forme du visage, la couleur de peau et la tenue, mais garde le même style. Pour chacune, montre :
   - le buste en grand ;
   - les 4 expressions en petit : écoute, réflexion, parle, attend ;
   - la version en 120 px.
2. Une courte description de chaque proposition (3 lignes), et ta recommandation.

Ne dessine pas le salon : seulement le personnage, sur fond uni #F7F0E4.

## Étape 2 (choix de l'utilisateur : proposition 2, « la prof complice », exactement telle quelle)

On n'écrit pas de SVG à la main : la première version, dessinée ainsi, était laide. On garde l'illustration de GPT et on anime des images de même cadrage.

### 2a — le portrait de référence

L'utilisateur choisit la **proposition 2, la prof complice**, et la veut **exactement telle qu'elle est dessinée sur la planche** : même visage, même chignon, mêmes lunettes, même cardigan terracotta, même chemise crème, mêmes couleurs et même trait.

Génère-la **seule**, en grand :
- image carrée 1024 × 1024 ;
- buste de face, cadré comme sur la planche : le haut du chignon vers 6 % du haut, le bas du buste coupé au bord inférieur ;
- fond uni #F7F0E4, sans texte, sans cadre, sans ombre portée, sans aucun autre élément ;
- expression d'écoute : regard vers nous, bouche fermée, léger sourire ;
- pas de main.

### 2b — les variantes (une demande par variante, en partant de l'image 2a)

Reprends **exactement l'image précédente**, au pixel près pour tout le reste (même cadrage, même position de la tête, même fond), et change seulement :
1. **Clignement** : les yeux fermés (paupières baissées), rien d'autre ne bouge.
2. **Parle** : la bouche ouverte au milieu d'une syllabe (on voit un peu les dents du haut), les sourcils un peu levés.
3. **Attend** : un sourire plus large, bouche fermée, les yeux légèrement plissés de gentillesse.
4. **Réfléchit** : le regard tourné vers le haut à droite, un sourcil un peu levé, la bouche fermée de côté. Pas de main.
