"""Examen de départ et examens de passage de niveau (T08).

- `session` : l'orchestrateur (`ExamSession`), sans voix ; voir sa docstring pour l'interface ;
- `report` : du résultat (`ExamResult`) au bulletin (`ExamReport`) via `grade_exam` de T04 ;
- `staircase` : escalier adaptatif du niveau estimé ;
- `judge` : juge de l'escalier (règles en code + appel LLM court en JSON) ;
- `bank` : banque d'histoires de la compréhension (`data/comprension/`) ;
- `prompt` : assemblage des textes à partir de `prompts/02_examinador.md`.
"""

from app.exam.report import grade_exam_result
from app.exam.session import ExamConfig, ExamResult, ExamSession, ExamTurn

__all__ = ["ExamConfig", "ExamResult", "ExamSession", "ExamTurn", "grade_exam_result"]
