"""Escalier adaptatif du niveau estimé (examen de départ).

Règle : on monte d'un cran (un sous-niveau) quand l'élève réussit nettement (`por_encima`),
on redescend d'un cran sur un échec net (`por_debajo`), on ne bouge pas sinon. Bornes :
A1.1 et C2.2. Le niveau estimé FINAL est lissé : moyenne (arrondie) des niveaux atteints après
les `SMOOTHING_WINDOW` derniers verdicts qui ont compté, pour ne pas dépendre du tout dernier
cran quand l'escalier oscille entre deux sous-niveaux.
"""

from dataclasses import dataclass, field
from typing import Literal

from app.grading.scoring import SUB_LEVELS, index_to_level, level_to_index

Verdict = Literal["por_encima", "al_nivel", "por_debajo", "sin_datos"]

FLOOR = SUB_LEVELS[0]  # A1.1
CEILING = SUB_LEVELS[-1]  # C2.2
SMOOTHING_WINDOW = 6

_STEPS: dict[Verdict, int] = {"por_encima": 1, "al_nivel": 0, "por_debajo": -1, "sin_datos": 0}


@dataclass
class StepRecord:
    """Une mise à jour de l'escalier : verdict, niveau avant, niveau après, origine."""

    verdict: Verdict
    before: str
    after: str
    turn_index: int | None = None  # indice de la réplique de l'élève jugée
    source: str = "juez"  # « juez », « codigo », « comprension », « silencio »
    reason: str = ""


@dataclass
class Staircase:
    """Niveau estimé courant et historique des crans."""

    level: str = "A2.1"
    history: list[StepRecord] = field(default_factory=list)

    def __post_init__(self) -> None:
        level_to_index(self.level)  # validation du sous-niveau de départ

    def apply(
        self,
        verdict: Verdict,
        *,
        turn_index: int | None = None,
        source: str = "juez",
        reason: str = "",
    ) -> str:
        """Applique un verdict et renvoie le nouveau niveau (borné à A1.1–C2.2)."""
        before = self.level
        index = min(len(SUB_LEVELS), max(1, level_to_index(before) + _STEPS[verdict]))
        self.level = SUB_LEVELS[index - 1]
        self.history.append(StepRecord(verdict, before, self.level, turn_index, source, reason))
        return self.level

    def final_level(self, window: int = SMOOTHING_WINDOW) -> str:
        """Niveau estimé final, lissé sur les derniers verdicts informatifs (pas `sin_datos`)."""
        informative = [r.after for r in self.history if r.verdict != "sin_datos"]
        if not informative:
            return self.level
        last = informative[-window:]
        return index_to_level(sum(level_to_index(lvl) for lvl in last) / len(last))
