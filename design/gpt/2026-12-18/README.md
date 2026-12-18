# Propositions de GPT — 2026-12-18

Source : conversation ChatGPT « Critique et directions visuelles » (https://chatgpt.com/c/6b253bd0-ac50-83eb-a882-16ed0272a848), lancée avec `prompts/06_gpt_maquettes.md` et 6 captures de `design/captures/`.

## Critique des maquettes actuelles (résumé)
À garder : la palette sable, terracotta et vert agave ; Profe en personnage ; le sérieux des notes sur 20 et des 6 compétences ; le bilan d'appel, l'écran le plus réussi.
À changer :
1. L'appel ressemble à une visio miniature : trop de zones en concurrence. Profe doit être le point focal, avec les sous-titres juste dessous et les corrections en second plan.
2. Le tableau de bord met tout au même niveau. L'action principale, « Appeler Profe », doit dominer, puis la progression, puis ce qui demande de l'attention.
3. Le passage du beige au noir pour l'appel et l'examen est trop brutal, comme si on changeait d'application. Il faut une identité commune avec un mode sombre brun.
4. Trop de petites informations serrées, surtout sur mobile.
5. Les rayons, badges et encadrés ne sont pas tout à fait cohérents d'un composant à l'autre.

## Les trois directions (texte et tokens)
| Direction | Intention | Polices | Tokens |
|---|---|---|---|
| **Casa Editorial** (recommandée) | Un prof particulier dans un lieu calme et cultivé, style magazine culturel | Fraunces et Manrope | [tokens/casa-editorial.json](tokens/casa-editorial.json) |
| **Voz Viva** | Appel immersif centré sur la voix, vert forêt, avatar rond et ondes sonores | Plus Jakarta Sans et DM Sans | [tokens/voz-viva.json](tokens/voz-viva.json) |
| **Estudio** | Graphique et structuré, grille suisse, chiffres en police à chasse fixe | Space Grotesk, IBM Plex Sans et IBM Plex Mono | [tokens/estudio.json](tokens/estudio.json) |

Contrastes recalculés par le manager : texte sur fond de 13,7 à 16,0:1 ; texte secondaire de 5,1 à 10,4:1 ; texte des boutons d'accent de 5,8 à 8,8:1. AA est respecté dans les 6 thèmes.

Les 5 décisions recommandées par GPT :
1. Garder Profe en illustration plus expressive, avec 3 ou 4 poses.
2. L'appel en plein écran : Profe au centre, les sous-titres dessous, les corrections dans un panneau latéral (sous la conversation sur mobile), un micro toujours ouvert et jamais de bouton pour parler.
3. Moins de gamification décorative, plus de progression chiffrée.
4. Un bilan qui répond à trois questions : ce que j'ai réussi, ce que je dois corriger, ce que je travaille au prochain appel.
5. Une identité commune à tous les écrans.

## Images
- `structure-3-directions.png` : planche structurée des trois directions (appel, tableau de bord, bilan, en desktop et mobile), dessinée par du code. Elle est fidèle aux tokens.
- `structure-casa-editorial-ecrans-6-10.png` : les autres écrans en Casa Editorial (examen, bulletin d'examen, carnet, onboarding, parcours, révisions, scénarios, paramètres).
- `illustre-1-…`, `illustre-2-…` et `illustre-3-…` : trois planches illustrées par le générateur d'images. **Attention** : elles ne suivent pas les directions du texte, puisqu'elles inventent d'autres noms (Viva Latina, Horizonte, Café & Noche, Chaleur Humaine…). Elles servent d'inspiration pour l'ambiance et pour Profe, pas de référence. Deux erreurs s'y trouvent :
  - Certaines corrections sont à l'envers (« Fui al mercado → He ido al mercado »). En Amérique latine, c'est « Fui » qui est juste.
  - Le texte de certaines planches est illisible ou inventé.
