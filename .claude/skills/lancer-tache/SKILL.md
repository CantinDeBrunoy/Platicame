---
name: lancer-tache
description: Lancer une tâche T<id> du projet Platícame selon le protocole manager / sous-agents — écrire le brief, vérifier que ses fichiers ne recoupent aucune tâche en cours, démarrer la session dans sa propre copie de travail sur agent/<id>, et l'inscrire dans .manager/STATE.md. À utiliser pour chaque nouvelle tâche, ou plusieurs à la fois quand elles sont indépendantes.
---

# Lancer une tâche

Arguments : l'id (ex. `T08`), le titre, et ce que la tâche doit produire. Tu es le manager : tu écris le brief et tu délègues, tu n'exécutes pas la tâche.

## 1. Vérifier les préalables
- Les tâches dont elle dépend sont `done` dans `.manager/STATE.md` et fusionnées dans `main`, et `main` est poussée.
- Ses fichiers ne recoupent ceux d'aucune tâche `in_progress` ou `review`. Sinon, attends ou découpe autrement.
- Note le commit de départ : `git rev-parse --short main`.

## 2. Écrire le brief
Crée `.manager/briefs/<id>.md` :

```
# Brief <id> — <titre>
Objectif : <résultat attendu, en une phrase>
Pourquoi : <contexte, 1 à 3 lignes>
Branche : agent/<id>
Fichiers concernés : <liste>
Ne pas toucher : <fichiers, modules ; toujours app/shared/types.py, gelé>
Contraintes : <conventions, dépendances, verrou de la carte graphique si besoin, accord de l'utilisateur pour tout téléchargement>
Critères d'acceptation :
- <critère vérifiable>
Vérification : <commandes exactes>
```

Si la tâche touche le comportement d'une IA, ajoute un jeu de test avec un seuil chiffré. Si elle touche la voix, ajoute le test humain obligatoire.

## 3. Démarrer la session
Prompt = « Tu es un sous-agent développeur. Exécute la tâche <id> ci-dessous, et rien d'autre. » + le brief complet + le contenu de `.manager/briefs/COMMUN.md`, avec `<id>` et le commit de départ remplacés. La copie de travail ne contient pas `.manager/` : tout doit être dans le prompt.

Appel `start_session` :
- `initiation` : `user_asked` si l'utilisateur a demandé de lancer cette tâche (ou le lot) ; sinon `own_initiative` (une carte qu'il démarrera lui-même) ;
- `context: "fresh"`, `use_worktree: true`, `branch_name: "agent-<id>"`, `name: "t<nn>-<mot>"` ;
- `background` (80 caractères minimum) : « Platícame : prof d'espagnol d'Amérique latine par IA, 100 % local (Ollama, Whisper, Pipecat), en appel vocal, avec examen de départ, notes et bulletins. Un manager délègue les tâches à des sessions, chacune dans sa copie de travail sur agent/<id>, puis fait relire et fusionne. » + ce qui est déjà fusionné et ce qui tourne en parallèle ;
- `model` : `claude-sonnet-5-5` pour une petite tâche mécanique, sinon rien.

Plusieurs tâches à la fois : `mark_chapter` d'abord, puis, juste avant chaque appel, une ligne de titre en gras et une phrase.

## 4. Noter
Dans STATE : ligne de la tâche en `in_progress`, branche `agent/<id>`, « copie de travail de la session », id de session `local_…`. Ajoute-la à « Prochaines étapes » si elle débloque d'autres tâches.

Dis à l'utilisateur, en une ligne par tâche, ce qui est lancé (avec le lien vers la session) et ce qui le sollicitera (téléchargements, test humain).
