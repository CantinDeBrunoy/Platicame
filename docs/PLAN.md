# Platícame — Plan du projet

## Vision
Un professeur d'espagnol par IA, **100 % en local**, avec lequel on apprend **en appel vocal mains libres**, comme au téléphone avec une vraie personne. Espagnol **d'Amérique latine**. Pour un apprenant francophone.

Le prof (« Profe ») :
- discute de tout avec toi ;
- s'adapte à ton niveau et le tire vers le haut ;
- reformule tes fautes sans casser le rythme ;
- te fait passer un examen de départ, te note et fait des bulletins ;
- organise des examens de passage de niveau ;
- se souvient de toi et de tes erreurs, et te les refait travailler en répétition espacée.

## Architecture

```
Navigateur (web/) ── WebRTC ──► Pipecat (app/voice/)
  écran d'appel                   ├─ Silero VAD + Smart Turn (fin de phrase, patience selon le niveau)
  sous-titres, corrections        ├─ faster-whisper (parole → texte)
                                  ├─ LLM Tuteur via Ollama (réponses en flux)
                                  ├─ Kokoro / Piper (texte → parole, phrase par phrase)
                                  └─ interruption, annulation d'écho côté navigateur
                     en parallèle : LLM Correcteur + LanguageTool → événements « correction »
                     après l'appel : LLM Évaluateur → notes, bilan, souvenirs
FastAPI (app/api/) ◄──► SQLite (profil, sessions, erreurs, vocabulaire, révisions)
```

## Les 5 rôles d'IA (prompts dans `prompts/`)

| Fichier | Rôle | Quand | Contrainte |
|---|---|---|---|
| `01_gpt_interface.md` | Cahier des charges de l'interface (écrit d'abord pour GPT ; c'est maintenant une session Claude qui code le front) | une fois | contrat d'API = frontière avec le backend |
| `06_gpt_maquettes.md` | Prompt pour GPT : propositions de directions visuelles et de maquettes, avec des tokens de thème | à chaque refonte du style | GPT ne code pas l'app |
| `02_examinador.md` | Examinateur (examen de départ et examens de passage) | examens | ne corrige pas, n'aide pas |
| `03_evaluador.md` | Évaluateur (notes, bilans, bulletins) | après l'appel | JSON strict, gros modèle possible |
| `04_tutor.md` | Tuteur (les appels) | temps réel | rapide, parole seulement |
| `05_corrector.md` | Correcteur | chaque phrase, en parallèle | JSON strict, catégories partagées |

## Système de notes
- 6 compétences notées sur 20 : compréhension orale, aisance, grammaire, vocabulaire, prononciation, interaction.
- Note d'un appel = performance par rapport au niveau visé : 12 = niveau maîtrisé, 16 = au-dessus.
- Moyenne pondérée **calculée en code** : grammaire 20 %, aisance 20 %, compréhension 20 %, vocabulaire 15 %, interaction 15 %, prononciation 10 %.
- Niveau CECR A1.1 → C2.2. Il ne monte **que par un examen de passage** :
  - débloqué quand la moyenne atteint au moins 14/20 sur les 5 derniers appels et que les compétences du niveau sont validées ;
  - réussi avec une moyenne d'au moins 12/20 et aucune compétence sous 8/20.
- Examen de départ : environ 20 minutes, 5 épreuves adaptatives (charla, comprensión, gramática, juego de rol, opinión).

## Stack
Python 3.11, FastAPI, Pipecat, Ollama, faster-whisper, Kokoro ou Piper, LanguageTool (Docker), SQLite. Front : React, TypeScript, Vite, Tailwind, shadcn/ui, Recharts, client WebRTC Pipecat ; codé par Claude, style dans un seul fichier de thème (tokens) pour appliquer les maquettes proposées par GPT.

## Feuille de route
1. **Mise au point du tuteur en texte** : choisir le modèle et régler les prompts.
2. **L'appel** : chaîne vocale complète. Objectif : 10 minutes fluides sans être coupé à tort.
3. **Correcteur en direct**, sous-titres, bilan quand on raccroche.
4. **Profil**, adaptation du niveau, répétition espacée, examen de départ.
5. **Scénarios et personnages latino-américains**, parcours de compétences, gamification.
6. **Bonus** : prononciation fine, avatar, version mobile.

## Méthode de travail
Protocole « Orchestration manager et sous-agents » (le document Claude du même nom). L'état de l'orchestration est dans `.manager/`, qui n'est pas suivi par git. Adaptations propres à Platícame :
1. **Les prompts sont vérifiés par des jeux de test** (`evals/`). Toute modification d'un prompt compte comme une *tâche importante*.
2. **Test humain obligatoire pour la voix** avant qu'une tâche vocale passe à `done`.
3. **Une seule tâche à la fois utilise la carte graphique** (tests de modèles, mesures de latence).
4. **Les types partagés sont gelés** après T01 : seul le manager peut les modifier.
