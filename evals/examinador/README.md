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
