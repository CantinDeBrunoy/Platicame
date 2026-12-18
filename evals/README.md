# Jeux de test des prompts (`evals/`)

Chaque modification d'un prompt de `prompts/` doit être vérifiée sur ces jeux de test (voir docs/PLAN.md, « Méthode de travail »). Ils sont lancés contre un vrai modèle Ollama, donc **hors** de la suite `pytest` habituelle.

## `evals/corrector/` — le correcteur (T03)

Fichiers **JSONL** (UTF-8, un objet JSON par ligne). Une ligne = une intervention de l'élève :

```json
{"phrase": "Ayer yo soy muy cansado.", "contexte": "Profe: ¿Qué tal tu día de ayer?", "nivel": "B1.1", "erreurs_attendues": [{"original": "yo soy muy cansado", "correction": "estaba muy cansado", "category": "ser_estar"}]}
```

| Clé | Type | Sens |
|---|---|---|
| `phrase` | texte | la phrase transcrite de l'élève (`{{frase}}`) |
| `contexte` | texte | les 2 ou 3 derniers échanges (`{{contexto}}`), éventuellement vide |
| `nivel` | sous-niveau CECR | ex. `B1.1` (`{{nivel}}`) |
| `erreurs_attendues` | liste | erreurs que le correcteur doit trouver ; liste vide = aucune erreur attendue (test des faux positifs) |
| `erreurs_attendues[].original` | texte | fragment fautif, tel qu'il apparaît dans `phrase` |
| `erreurs_attendues[].correction` | texte | une correction acceptable |
| `erreurs_attendues[].category` | code | une des 21 catégories de `prompts/05_corrector.md` |

Lancement : `python evals/run_corrector.py --model gemma3:12b` (Ollama et LanguageTool lancés, voir `scripts/languagetool.ps1`). Résumés et détails dans `evals/corrector/results/`.

**Scores optimistes.** Le prompt v4 du correcteur et le lexique du garde-fou des formes d'Espagne (`app/corrector/spain.py`) ont été réglés sur `dataset.jsonl` lui-même. Ses scores surestiment donc la qualité sur des phrases nouvelles. Pour les prochains réglages, il faudra une partie mise de côté (environ 30 phrases, écrites par quelqu'un d'autre que la personne qui règle le prompt), utilisée seulement pour la mesure finale.

## `evals/evaluador/` — l'évaluateur (T04)

Un fichier **JSON** par transcription, avec les notes de référence par compétence et la tolérance admise :

```json
{
  "tipo_sesion": "conversacion",
  "nivel_objetivo": "B1.1",
  "nivel_actual": "B1.1",
  "transcripcion": [{"speaker": "teacher", "text": "..."}, {"speaker": "user", "text": "..."}],
  "errores": [],
  "metricas": {"palabras_usuario": 420, "palabras_por_minuto": 85},
  "notas_referencia": {"listening": 12, "fluency": 11, "grammar": 10.5, "vocabulary": 12, "pronunciation": 12, "interaction": 13},
  "tolerancia": 1.5
}
```

`notas_referencia` donne la note sur 20 attendue pour chacune des 6 compétences (`SkillId`) ; l'évaluation est réussie si chaque note produite est à ± `tolerancia` de la référence. Les autres clés reprennent les variables du prompt de `prompts/03_evaluador.md`.
