# Intégrer Cancionero dans Platícame : plan et propositions

19/12/2026. Rédigé par le manager à partir des réponses de la session référente Cancionero (code de `Documents\projets\Cancionero`, commit ce8412d). Rien n'est encore codé, et rien ne démarre avant le choix de l'utilisateur et la fusion de T09.

## Ce qu'est Cancionero aujourd'hui
- **Ce qu'on y fait :** l'élève lit une chanson, ligne par ligne, avec la traduction française à la demande et un 🔊 par ligne. Il peut aussi la suivre en **karaoké** plein écran. Surtout, **il touche un mot et ce mot part en révision**, un geste simple et réussi. La révision elle-même est pauvre : une pile de cartes, sans répétition espacée. Il n'y a ni quiz, ni texte à trous, ni score.
- **Pile technique :** Expo, React Native et TypeScript, livrés en PWA sur Vercel, et utilisés surtout sur iPhone. Pas de backend : tout est stocké sur le téléphone (AsyncStorage). Pas de tests.
- **Contenu :**
  - 3 chansons originales, écrites pour l'app ;
  - les chansons que l'élève importe depuis **LRCLIB**, avec des paroles synchronisées ;
  - des traductions faites par **MyMemory**, en ligne, souvent fausses pour un mot isolé ;
  - **aucun audio** : le 🔊 passe par la voix du téléphone, réglée en espagnol d'Espagne, et le karaoké avance sur un minuteur.
- **Droits :** les paroles importées sont protégées. On peut les garder pour un usage personnel, sur la machine de l'élève, mais pas les livrer dans l'app ni les servir à d'autres sans licence. Les 3 chansons originales ne posent aucun problème.

Les deux fronts ne sont pas compatibles : React Native d'un côté, React DOM avec Tailwind de l'autre. « Intégrer » veut donc dire **reprendre la logique et les données, et réécrire les écrans** dans le style de Platícame. Ce qui se reprend tel quel :
- `lrclib.ts` (recherche, dédoublonnage, lecture du format LRC) ;
- le type `Song` ;
- le calcul du défilement du karaoké ;
- les 3 chansons.

## Ce que Platícame apporte en plus
- **Traduction :** gemma, en local et en contexte (la phrase entière), à la place de MyMemory.
- **Révisions :** de la vraie répétition espacée (FSRS), avec le mot ramené à sa forme de base (« llamo » devient « llamar ») et la ligne de la chanson gardée comme exemple.
- **Prononciation :** la voix de Profe (Piper, espagnol du Mexique) et Whisper pour écouter l'élève répéter une ligne.
- **Le lien avec le programme :** les mots d'une chanson qui figurent déjà dans le vocabulaire des 32 unités peuvent être reliés à ces unités.

## Trois propositions

### A. « Une chanson avec Profe » (la plus légère)
L'élève colle ou cherche une chanson. Profe en fait le sujet d'un appel : elle explique 2 ou 3 lignes, fait répéter un vers et discute du thème. Les mots travaillés vont dans les révisions FSRS. Il n'y a pas de nouvel écran de lecture.
- **Travail :** 1 tâche (import des paroles, mode d'appel « canción », prompt et jeu de test).
- **Limite :** on perd ce qui plaît dans Cancionero (lire, toucher un mot, karaoké).

### B. Un module « Canciones » dans Platícame (recommandé)
Il reprend tout A, et y ajoute :
- **Écrans « Chanson » et « Karaoké »** réécrits dans le style Chaleur Humaine. Le 🔊 lit une ligne avec la voix de Profe, et la traduction est faite en local.
- **Toucher un mot** l'envoie dans les révisions FSRS de Platícame, avec sa forme de base, la ligne d'exemple et le lien vers l'unité si le mot y figure.
- **Chansons dans le Parcours :** elles deviennent une activité facultative, et le programme peut proposer une chanson dont le vocabulaire recoupe l'unité en cours.
- **Les 3 chansons originales** sont reprises et corrigées pour l'Amérique latine (la ligne des euros, la voix).
- **Travail :** 3 tâches et un test humain (voir le découpage plus bas).

### C. Le module B, puis un vrai contenu pédagogique (plus tard)
- un niveau CEFR et un pays pour chaque chanson ;
- des exercices générés (trous, compréhension) et notés par qwen3 ;
- des chansons originales écrites pour chaque unité, d'Amérique latine et sans souci de droits ;
- Cancionero retiré, si le module le remplace bien.

**À éviter :** un simple lien d'une app à l'autre, puisqu'il n'y aurait aucune progression commune, et embarquer l'app Expo telle quelle.

## Découpage de B en tâches (après la fusion de T09)
| Tâche | Contenu | Dépend de | En parallèle avec |
|---|---|---|---|
| T16 Chansons, backend | Migration SQLite (chansons, lignes, mots touchés), import LRCLIB côté backend, traduction gemma avec cache, routes `/api/songs`, les 3 chansons originales adaptées | T09 | T17 |
| T17 Chansons, écrans | Écrans Chanson et Karaoké en React et Tailwind (sur données simulées au début), geste « toucher un mot », 🔊 avec la voix de Profe | T09 | T16 |
| T18 Chansons, Profe et programme | Mot touché vers FSRS (forme de base, contexte, unité), mode d'appel « canción » dans `plan_next_call` et le prompt du tuteur, jeu de test chiffré | T16, T17 | — |
| Test humain | Importer une chanson, la lire, toucher 5 mots, faire un appel « canción », retrouver les mots en révision | T18 | — |

## Questions pour l'utilisateur
1. **A, B ou C ?** Je recommande B, puis C plus tard.
2. **Le téléphone.** Cancionero s'utilise sur iPhone, alors que Platícame tourne sur le PC. Faut-il pouvoir ouvrir le module Chansons depuis le téléphone, sur le wifi de la maison ? C'est faisable pour lire et réviser. Pour les **appels vocaux** depuis le téléphone, il faut une adresse en HTTPS : le navigateur refuse sinon le micro. C'est faisable, mais c'est une tâche en soi.
3. **Internet.** L'import LRCLIB demande internet : ce serait la seule exception au « 100 % local ». D'accord ?
4. **L'avenir de Cancionero.** Il reste à côté tel quel, comme PWA sur le téléphone, ou il est remplacé par le module une fois celui-ci au point ?

## Décisions de l'utilisateur (19/12)
1. **Proposition B** : le module « Canciones », avec les tâches T16 à T18 et un test humain, après la fusion de T09.
2. **Le module s'ouvre aussi sur l'iPhone**, par le wifi de la maison. Le front de Platícame doit être servi sur le réseau local, et rester lisible et utilisable au doigt sur un iPhone : lecture, karaoké, toucher un mot, révisions. Pour cela, T17 conçoit ses écrans d'abord pour le mobile, et une tâche T19 sert l'application sur le réseau local, avec l'installation en PWA sur l'écran d'accueil. Les **appels vocaux depuis l'iPhone** exigent une adresse en HTTPS pour le micro : ils font partie de T19 s'ils sont faisables simplement (certificat local), sinon ils seront une tâche à part.
3. **Internet** est permis pour la recherche de paroles sur LRCLIB, et pour rien d'autre.
4. À terme, **le module remplace Cancionero**.

## Écouter la vraie chanson avec Spotify (demande de l'utilisateur, 19/12)
L'utilisateur veut écouter la vraie musique, et il a **Spotify Premium**. Une tâche **T20, Lecture Spotify**, est ajoutée après T17. Elle fait les choses suivantes :
- **Connexion du compte, une seule fois** : par OAuth avec PKCE, sans secret stocké, en demandant seulement les droits de lecture et de pilotage de la lecture. Le jeton de rafraîchissement reste sur le PC, dans la base locale.
- **Pilotage par Spotify Connect** : Platícame lance la chanson sur l'appareil Spotify de l'élève (l'app Spotify de l'iPhone, ou le PC), avec lecture, pause et retour au début d'une ligne. Il lit la position de lecture pour faire avancer le karaoké. Le lecteur intégré au navigateur (« Web Playback SDK ») ne marche pas sur le Safari de l'iPhone, d'où le passage par l'app Spotify.
- **Synchronisation** : les paroles LRCLIB avec horodatage sont calées sur la position de Spotify, recalée une fois par seconde, avec une interpolation entre deux lectures.
- **Correspondance** : à l'import, on cherche la chanson sur Spotify (titre et artiste), et l'élève confirme si plusieurs résultats correspondent.
- **Sans Spotify** (pas connecté, pas Premium, hors ligne), le karaoké garde le minuteur actuel.

**À faire par l'utilisateur, le moment venu :**
- créer une « app » sur le tableau de bord développeur de Spotify, qui donne un identifiant client à coller dans les réglages de Platícame ;
- se connecter une fois avec son compte.
Claude ne crée pas l'app et ne saisit aucun identifiant.

**Points à vérifier par T20 avant de coder :**
- l'adresse de retour OAuth autorisée par Spotify (adresse locale 127.0.0.1 ou HTTPS), ce qui concerne aussi T19 pour l'iPhone ;
- les conditions d'utilisation de Spotify pour un usage personnel avec les paroles affichées à côté.

Maquette (19/12) : https://claude.ai/artifact/VkH6Php3gDMtagrdaezfTP. Elle a 4 écrans iPhone : la liste des chansons dans le Parcours, la chanson où lon
## Dans les deux sens : une chanson qui crée son unité (demande de l'utilisateur, 19/12)
Le module ne se contente pas de proposer une chanson qui colle à l'unité en cours (de l'unité vers la chanson). **Une chanson importée peut aussi faire naître une petite unité** autour de son thème (de la chanson vers l'unité). Exemple de l'utilisateur : *Sin pijama* amène le vocabulaire de la chambre et de la nuit (la cama, la almohada, la cobija, la recámara, dormirse, despertarse, la madrugada…).

C'est faisable avec ce qu'on a déjà, tout en local. Une tâche **T21, Unité née d'une chanson**, après T18, le fait en 5 étapes :
1. **Repérer le thème et le vocabulaire** : à l'import, gemma lit les paroles (qui restent sur le PC). Il en tire le thème, 15 à 30 mots utiles ramenés à leur forme de base, les structures de grammaire présentes et une estimation du niveau. Le vocabulaire est complété au-delà des seuls mots de la chanson, pour que le thème soit couvert. Les mots qui existent déjà dans les 32 unités y sont reliés, sans être dupliqués.
2. **Proposer l'unité à l'élève** sous forme d'aperçu (titre, « je sais… », mots, jeu de rôle, mission). L'élève valide, retire des mots ou annule : rien n'est créé sans son accord.
3. **Générer l'unité** au même format que les unités du programme (`data/curriculum/*.json` : `theme_es`, `can_do_fr`, `vocabulary`, `roleplays`, `mission`…). Elle est marquée `kind: "song"`, rangée dans la base (table `curriculum_units`, et non dans les fichiers du dépôt) et rattachée au sous-niveau de l'élève. Les **mêmes validateurs** que pour le programme s'appliquent : identifiants, pas de formes d'Espagne, voseo seulement à partir de A2.2, accents et pays cohérents. Une unité refusée est régénérée une fois, sinon elle est abandonnée avec un message clair.
4. **Une unité facultative** : elle s'ajoute au Parcours sans bloquer la progression. `plan_next_call` peut la proposer comme leçon, jeu de rôle ou mission, et les mots touchés dans la chanson y entrent directement.
5. **Garde-fous** :
   - l'unité ne recopie pas les paroles, à part une ligne citée comme exemple ;
   - le contenu reste adapté à un cours, même si la chanson est osée : le thème est pris au sens propre (la chambre, la nuit, les vêtements) ;
   - au plus une unité générée par chanson ;
   - un jeu de test avec un seuil chiffré : 10 chansons de test (des textes originaux), où au moins 8 unités sur 10 passent les validateurs du premier coup, avec au moins 70 % de mots jugés « utiles au thème » par qwen.

La maquette montre cet écran, l'écran 5 : « Une unité née d'une chanson ».
