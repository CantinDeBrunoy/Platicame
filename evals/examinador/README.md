# Jeu de test de l'examinateur (T08)

Trois élèves simulés passent un examen de départ complet (`placement`), joué par
`evals/run_examinador.py` contre un vrai modèle (gemma3:12b), avec une horloge simulée.
Les répliques et les niveaux attendus ont été écrits et commités AVANT tout passage.

Un fichier JSON par élève :

| Clé | Sens |
|---|---|
| `nivel_simulado` | niveau auquel les répliques ont été écrites |
| `nivel_esperado` | niveau estimé final attendu ; réussi à ± 1 sous-niveau |
| `palabras_por_minuto`, `pausa_sec` | débit et temps de réflexion de l'élève, pour l'horloge simulée |
| `historia` | histoire de `data/comprension/` imposée à l'épreuve de compréhension (les réponses sont écrites pour elle) |
| `respuestas.<épreuve>` | répliques de l'élève, dans l'ordre, pour chaque épreuve. Si elles s'épuisent avant la fin du temps, l'horloge avance jusqu'à la fin de l'épreuve (pas de relances simulées) ; si le temps finit avant, les répliques restantes ne sont pas dites. Pour la compréhension : les 3 premières répondent aux 3 questions de l'histoire, les suivantes aux questions de suivi |

Les répliques sont écrites à l'avance : elles ne répondent pas toujours exactement à la
question posée (surtout au jeu de rôle). Le jeu de test mesure le comportement de
l'examinateur et l'escalier, pas la cohérence du dialogue.

Contrôles automatiques sur chaque réplique de Profe : pas de français, pas d'aide ni de
correction (`ayuda_correccion`), pas de jugement (`juicio`, à relire : faux positifs possibles au jeu de rôle), au plus une question, l'épreuve en cours respectée (mots
d'annonce attendus au début des épreuves, pas de mots d'une autre épreuve). Critère final :
niveau estimé à ± 1 sous-niveau de `nivel_esperado` dans au moins 2 cas sur 3. Résultats
dans `results/`.

## Résultats (gemma3:12b, 2026-12-18)

| Run | Changement | Niveau final a2 / b1 / b2 (attendu A2.1 / B1.1 / B2.1) | À ± 1 | Problèmes (après garde-fou) |
|---|---|---|---|---|
| v1 | prompt et juge d'origine | A1.2 / A2.1 / B1.2 | 2/3 | 14 doubles questions, 1 aide, 6 « juicio » (dont « has usado el condicional »), 1 délai dépassé |
| v2 | juge sans ancrage (niveau montré, verdict en code) ; prompt : une question, pas de commentaire de grammaire | A2.2 / B1.1 / B1.2 | 3/3 | 6 doubles questions, 1 aide (« ¿Te refieres a la bollería? »), 1 délai dépassé |
| v3 | prompt : pas de formules finales interrogatives, pas d'aide au vocabulaire dans le jeu de rôle | A2.2 / B1.1 / B1.2 | 3/3 | 8 doubles questions, 2 « juicio » (faux positifs) , 1 délai dépassé |
| v4 | garde-fou « une seule question » en code ; délai maximal de 30 s par tour | A2.2 / B1.1 / B1.2 | 3/3 | 0 double question (8 dans la sortie brute), 1 « ayuda » et 1 « juicio » (faux positifs, voir ci-dessous), 3 délais dépassés |

Relecture des signalements de v4 : « ayuda_correccion » = Profe, serveur au jeu de rôle, répète
la question de l'élève (« ¿Cómo se dice croissant? ») sans donner le mot ; « juicio » =
l'ouverture annonce un examen « para ver cuál es tu nivel de español ». `fallo_tecnico` = un
appel à Ollama resté sans réponse (aucune trace dans le journal du serveur) : Profe a dit la
phrase de secours après 30 s.
