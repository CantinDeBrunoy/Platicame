# Prompt à coller dans GPT — Propositions de maquettes pour « Platícame »

> Usage : nouvelle conversation ChatGPT. Coller le texte ci-dessous, puis joindre les captures des maquettes actuelles (`design/captures/01-appel-desktop.png`, `01-appel-mobile.png`, `02-tableau-de-bord.png`, `03-bilan-appel.png`, `04-bulletin.png`, `05-examen.png`). GPT ne code pas l'application : le code est fait ailleurs, à partir d'un fichier de thème (tokens). On lui demande des **directions visuelles** et des **maquettes**, plus les tokens qui permettent de les appliquer.

---

Tu es directeur artistique et designer d'interface senior (produit grand public, éducation, applications vocales). J'ai besoin de toi pour proposer **d'autres directions visuelles** pour une application, meilleures que les maquettes actuelles que je te joins.

## Le produit
**Platícame** est un professeur d'espagnol d'Amérique latine incarné par une IA, « Profe », qui tourne entièrement en local sur l'ordinateur de l'élève. Le cœur de l'app est un **appel vocal mains libres**, comme un vrai coup de téléphone avec un prof chaleureux (pas de bouton « appuyer pour parler »). Autour de l'appel : un **examen de départ** oral d'environ 20 minutes qui place l'élève sur l'échelle CECR (A1.1 à C2.2), des **notes sur 20** dans 6 compétences (compréhension, aisance, grammaire, vocabulaire, prononciation, interaction), un **bilan** après chaque appel, un **carnet de notes**, des **bulletins**, des **examens de passage** de niveau, des **révisions espacées** des erreurs, des **scénarios** de jeu de rôle (marché à Oaxaca, entretien d'embauche à Bogotá…) et un **parcours de compétences**.
Public : adultes francophones qui veulent vraiment parler, pas collectionner des points. L'interface est en **français** ; tout ce que dit Profe est en **espagnol d'Amérique latine**.

## Les maquettes actuelles (jointes)
Palette sobre inspirée de l'Amérique latine (terracotta, sable, vert agave, accent jaune maïs), Profe en personnage illustré, mode clair pour l'app et sombre pour l'appel et l'examen. Dis-moi franchement ce qui fonctionne et ce qui ne fonctionne pas, puis va plus loin.

## Ce que je te demande
1. **Critique** des maquettes jointes : 5 à 8 points précis (hiérarchie, lisibilité, émotion, cohérence, accessibilité).
2. **Trois directions visuelles nettement différentes**, chacune avec :
   - un nom et une intention en une phrase (l'émotion visée pendant un appel) ;
   - la palette complète en hexadécimal, en mode clair ET sombre (fond, surfaces, texte principal et secondaire, bordures, accent, succès, alerte, erreur, et les couleurs des niveaux A1 à C2 et des notes : < 8, 8–12, 12–16, ≥ 16), avec des contrastes AA vérifiés ;
   - typographies (titres, texte, chiffres des notes) disponibles en open source, avec leurs graisses ;
   - rayons, ombres, espacements, style des icônes, style de Profe (illustration, avatar, forme abstraite…) et des animations de l'appel (écoute, réfléchit, parle, attend patiemment) ;
   - à éviter absolument : clichés (sombreros, cactus, piñatas, drapeaux), imitation d'une application ou d'une marque existante.
3. Pour **chaque direction**, des **maquettes en image** de ces écrans, en desktop (1440 px) et mobile (390 px) :
   - l'**écran d'appel** pendant que Profe parle, avec sous-titres et panneau des corrections (le plus important) ;
   - le **tableau de bord** (niveau actuel, progression vers le niveau suivant, moyenne des 5 derniers appels, examen de passage débloqué ou non, révisions du jour, bouton « Appeler Profe ») ;
   - le **bilan d'appel** (note du jour sur 20, radar des 6 compétences, 3 erreurs principales avec correction, vocabulaire nouveau, commentaire de Profe en français).
4. Pour la direction que **tu recommandes**, les autres écrans en image : examen de départ en cours (5 épreuves, minuteur, sans aide), bulletin d'examen, carnet de notes, onboarding, parcours de compétences, révisions, scénarios, paramètres.
5. Pour **chaque direction**, un bloc de **tokens** prêt à coller, au format JSON ci-dessous, sans commentaire :
```json
{
  "name": "…",
  "fonts": { "display": "…", "body": "…", "numeric": "…" },
  "radius": { "sm": "…", "md": "…", "lg": "…", "pill": "…" },
  "shadow": { "sm": "…", "md": "…", "lg": "…" },
  "light": { "bg": "#…", "surface": "#…", "surface2": "#…", "text": "#…", "text2": "#…", "border": "#…", "accent": "#…", "accentText": "#…", "success": "#…", "warning": "#…", "danger": "#…" },
  "dark":  { "bg": "#…", "surface": "#…", "surface2": "#…", "text": "#…", "text2": "#…", "border": "#…", "accent": "#…", "accentText": "#…", "success": "#…", "warning": "#…", "danger": "#…" },
  "levels": { "A1": "#…", "A2": "#…", "B1": "#…", "B2": "#…", "C1": "#…", "C2": "#…" },
  "grades": { "low": "#…", "mid": "#…", "good": "#…", "top": "#…" }
}
```

## Contraintes
- Lisible et calme pendant un appel de 10 minutes ; aucune surcharge ; gros éléments tactiles sur mobile.
- Tout s'affiche hors ligne : polices open source téléchargeables, pas de service externe.
- Données d'exemple réalistes : un apprenant francophone fictif de niveau B1.1 (jamais de nom de personne réelle), notes comme 12,5/20, erreurs typiques d'un francophone (« *Estoy de acuerdo a ti* » corrigé en « *Estoy de acuerdo contigo* », « *He ido al mercado ayer* » corrigé en « *Fui al mercado ayer* »), espagnol d'Amérique latine (ustedes, carro, celular, computadora ; jamais vosotros).

Commence par la critique et les trois directions (texte et tokens), puis génère les maquettes, direction par direction.
