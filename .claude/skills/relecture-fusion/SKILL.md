---
name: relecture-fusion
description: Cycle du manager Platícame quand une tâche T<id> rend son rapport — récupérer le rapport, faire relire par un agent indépendant, demander les corrections ou fusionner agent/<id> dans main, tester, pousser, mettre à jour .manager/STATE.md et faire le ménage. À utiliser dès qu'une session de tâche annonce qu'elle a fini, ou qu'elle a fini ses corrections.
---

# Relecture puis fusion d'une tâche

Argument : l'id de la tâche (ex. `T03`). Tu es le manager : tu ne corriges pas le code toi-même, et une session ne valide jamais son propre travail.

## Repères
- Dépôt principal : première ligne de `git worktree list` (branche `main`). Toutes les commandes git du manager s'y lancent.
- Brief : `.manager/briefs/<id>.md` et règles communes `.manager/briefs/COMMUN.md`.
- Les sessions ne peuvent pas écrire dans le dépôt principal : leur rapport est dans le dossier de notes partagées noté dans `.manager/STATE.md`. La copie de travail de la session est dans `.claude/worktrees/` (voir `git worktree list`).
- Venv du manager : `C:\Users\canti\AppData\Local\Temp\platicame-venvs\main` (s'il n'existe pas : `python -m venv` puis `<venv>\Scripts\python -m pip install -e ".[dev]"` depuis le dépôt principal ; relancer l'installation si une tâche a ajouté une dépendance).

## 1. Récupérer le rapport
Copie `<notes>\<id>.md` vers `.manager/reports/<id>.md`. Ne lis le rapport complet que si le résumé de la session signale une incertitude, un échec ou un statut `partiel`.

## 2. Faire relire
Choisis le diff :
- première relecture : `git diff main...agent/<id>` ;
- relecture de corrections : `git diff <dernier commit relu>..agent/<id>` (le dernier commit relu est noté dans STATE).

Lance un agent de relecture (outil Agent, `general-purpose` ; modèle `sonnet` pour une petite série de corrections) avec ce texte, rempli :

```
Tu es relecteur. Tu n'as pas écrit ce code. Ne modifie aucun fichier, ne commite rien, ne change de branche nulle part.
Dépôt principal (main) : <chemin>
Branche relue : agent/<id>, extraite dans <chemin de la copie de travail>
Entrées : le brief (lis <dépôt>\.manager\briefs\<id>.md et COMMUN.md) et le diff `<commande de diff>`.
Environnement : Windows, chemins longs désactivés. Venv neuf dans un chemin court : `python -m venv C:\Users\canti\AppData\Local\Temp\platicame-venvs\rev<id>`, puis `<venv>\Scripts\python -m pip install -e ".[dev]"` depuis la racine de la copie de travail.
1. Lance `python -m pytest -q` (sans PLATICAME_DB_PATH) puis `python -m ruff check .`
2. Vérifie chaque critère d'acceptation, un par un.
3. Cherche les régressions, les cas limites <cas propres à la tâche> et les fichiers modifiés hors périmètre (app/shared/types.py est gelé).
Réponds : VERDICT OK | KO, puis la liste des problèmes (fichier:ligne, gravité, correction proposée). 25 lignes maximum.
```

Passe la tâche à `review` dans STATE.

## 3. Selon le verdict
- **KO, ou des problèmes de gravité moyenne :** envoie à la session de la tâche (SendMessage, `to` = son id `local_…`) la liste numérotée des corrections, avec : « sur la même branche agent/<id>, en nouveaux commits ; fais d'abord `git merge main` si main a bougé ; un test par point ; relance pytest et ruff ; complète ton rapport au même endroit ; réponds en 5 lignes maximum avec les nouveaux commits ». Note dans STATE : `in_progress (corrections demandées : …)` et le dernier commit relu. Recommence à l'étape 1 quand elle répond.
- **OK :** passe à l'étape 4. Les points mineurs restants sont notés dans STATE (ou envoyés en corrections si la session est encore utile).

## 4. Fusionner (une seule branche à la fois)
```
git merge --no-ff agent/<id> -m "Fusionne <id> : <titre>

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
<venv>\Scripts\python -m pytest -q
<venv>\Scripts\python -m ruff check .
```
Si les tests échouent après la fusion : ne pousse pas, préviens l'utilisateur et renvoie le problème à la session.
Sinon : `git push origin main`. Ne pousse jamais les branches `agent/*`.

## 5. Clore
- STATE : `done (fusion <hash>, relecture OK)`, et tout changement d'API à connaître pour l'intégration.
- Supprime la branche inutile créée par l'app (`claude/agent-<id>-*`) avec `git branch -D`.
- Archiver la session : **seulement avec l'accord de l'utilisateur** (outil archive_session). Après l'archivage : `git worktree prune`, `git worktree remove <copie>` si elle reste, puis `git branch -d agent/<id>`.
- Dis à l'utilisateur, en une ou deux lignes, ce qui est fusionné et ce qui reste.
