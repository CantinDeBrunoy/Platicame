---
name: passation
description: Arrêter proprement tous les chantiers de Platícame en fin de journée (sessions arrêtées à un point propre, état et HANDOFF à jour, main poussée), ou reprendre le lendemain en successeur à partir de .manager/HANDOFF.md. À utiliser quand l'utilisateur dit d'arrêter (« on arrête », « on reprend demain »), quand le contexte du manager atteint 60 %, ou au démarrage si .manager/HANDOFF.md existe.
---

# Passation : arrêt propre et reprise

Argument : `arret` ou `reprise`. Si `.manager/HANDOFF.md` existe au démarrage, c'est une `reprise`.

## Arrêt propre
Ne t'arrête jamais de ta propre initiative pour la journée : attends le mot de l'utilisateur (ou le seuil de 60 % de contexte, sans compacter).

1. Ne lance plus aucune tâche ni relecture.
2. Liste les sessions de tâches (`list_sessions` avec `linked: true`). À chacune qui travaille, envoie (SendMessage) :
   « Message du manager : on arrête pour aujourd'hui. Arrête-toi au prochain point propre, sans commencer de nouveau travail : commite ton travail en cours sur agent/<id> (préfixe « WIP: » s'il est incomplet), libère le verrou `.manager\gpu.lock` si tu l'as, arrête les serveurs ou processus que tu as lancés, et mets ton rapport à jour (Statut : partiel, avec un « Reste à faire » précis et ordonné). Réponds en 5 lignes maximum. »
3. Attends leurs réponses (elles arrivent d'elles-mêmes ; ne sonde pas). Recopie leurs rapports dans `.manager/reports/`.
4. Arrête les processus que toi, le manager, as lancés (onglets de terminal, serveurs). Laisse Ollama tourner.
5. Si `.manager/gpu.lock` existe encore alors qu'aucune session ne travaille, supprime-le et note-le.
6. N'archive aucune session : elles reprendront demain avec leur contexte.
7. Mets à jour `.manager/STATE.md` (statut, branche, dernier commit et session de chaque tâche) et `.manager/DECISIONS.md` (décisions et approches abandonnées du jour).
8. Écris `.manager/HANDOFF.md` :
   ```
   # HANDOFF — <date et heure>
   Manager n° : <n> (session <id>)
   Objectif global : <une phrase>
   Où on en est : <3 à 5 lignes>
   En cours : <id tâche> — <session local_…> — <état, dernier commit>
   Prochaines actions (dans l'ordre) :
   1. <action>
   Pièges connus : <liste>
   Ne pas refaire : <approches rejetées, voir DECISIONS.md>
   Questions ouvertes pour l'utilisateur : <liste>
   À vérifier en priorité au démarrage : <liste>
   ```
9. Checklist, corrige tout point non coché :
   - [ ] STATE décrit chaque tâche (statut, branche, copie de travail, session).
   - [ ] DECISIONS contient les décisions et abandons du jour.
   - [ ] Aucune tâche `done` sans vérification passée et relecture OK.
   - [ ] Chaque session encore ouverte est listée avec son état.
   - [ ] Les informations qui reviennent ont été proposées pour `CLAUDE.md` (sans le modifier sans accord).
   - [ ] HANDOFF a des prochaines actions concrètes et ordonnées.
10. `git push origin main` (seulement main). Rappelle que `.manager/` n'existe que dans ce dossier, pas sur GitHub.
11. Réponds : « Passation prête : .manager/HANDOFF.md », avec 3 lignes sur l'état. Puis arrête-toi.

## Reprise
1. Lis `.manager/HANDOFF.md`, puis `STATE.md` et `DECISIONS.md`. Ne lis les rapports qu'en cas de besoin.
2. Vérifie l'état réel : `git log --oneline -20`, `git branch`, `git worktree list`, les tests avec le venv du manager, `list_sessions` avec `linked: true`, et la présence de `.manager/gpu.lock`.
3. Liste les écarts entre les fichiers et la réalité (une tâche `done` non fusionnée, une session disparue, un verrou orphelin). Corrige STATE et signale les écarts à l'utilisateur.
4. Résume en 5 lignes maximum l'objectif et les 3 prochaines actions.
5. Relance les tâches partielles : un message à leur session (« Message du manager : on reprend. Fais `git merge main` si main a bougé, relis ton rapport et continue ton Reste à faire. ») ; si la session n'existe plus, utilise la skill lancer-tache avec un brief qui part de la branche agent/<id>.
6. Déplace `HANDOFF.md` vers `.manager/handoffs/HANDOFF-<date>.md`.
7. Continue sans attendre, sauf si un écart bloque.
