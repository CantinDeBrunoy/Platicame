"""Choix du contenu de l'appel suivant (`plan_next_call`) et mise à jour après un appel noté
(`record_call`). Règles : docs/PROGRAMME.md, section 3.

Les deux fonctions sont pures : mêmes entrées, même résultat, aucun tirage au hasard, aucun
accès à la base. Le programme (`Curriculum`) est passé en paramètre ; par défaut, celui de
`data/curriculum/`.

Règle de choix, dans l'ordre (la première qui s'applique gagne) :
1. l'élève a choisi (`CallChoice`) → on fait ce qu'il a choisi ;
2. une unité validée a sa révision due et aucun des 3 derniers appels n'était une révision
   d'unité → révision de l'unité la plus en retard (au plus 1 appel sur 4) ;
3. sinon l'unité en cours avance : leçon, jeux de rôle, mission (voir `_unit_step`) ;
4. plus aucune unité ouverte (examen de passage à passer, ou fin du programme) → révision
   de l'unité dont l'échéance est la plus proche ;
5. aucune unité validée avec une carte (élève placé au-delà des données, en C1 par ex.) →
   révision d'une unité acquise, la moins récemment jouée ;
6. dernier recours (programme vide) → conversation libre.

`plan_next_call` ne lève jamais d'exception pour un état valide : seul un choix impossible
de l'élève (`CallChoice`) en lève une.

Jamais deux fois de suite le même jeu de rôle quand c'est le programme qui propose.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Literal

import fsrs
from pydantic import BaseModel, ConfigDict

from app.curriculum.models import Curriculum, Mission, Roleplay, Unit, VocabEntry
from app.curriculum.state import CallKind, CallRecord, LearnerState, UnitCard, UnitProgress
from app.curriculum.validation import load_curriculum
from app.shared.types import CefrLevel, VocabItem
from app.srs import pick_for_call, repasos
from app.srs.cards import to_utc

# Seuils (notes sur 20, celles déjà calculées par app/grading).
MASTERED = 12.0  # niveau maîtrisé : ouvre et réussit la mission
STRUGGLING = 10.0  # sous ce seuil deux fois de suite : leçon de reprise
REVIEW_GOOD = 14.0  # révision d'unité réussie (GOOD) ; entre 10 et 14 : HARD ; sous 10 : AGAIN
MIN_ROLEPLAYS_BEFORE_MISSION = 2
ROLEPLAY_GUARD = 6  # après 6 jeux de rôle, la mission est proposée quand même
REVIEW_SPACING = 3  # pas de révision d'unité si l'un des 3 derniers appels en était une
MAX_TARGET_WORDS = 10

CEFR_ORDER: tuple[CefrLevel, ...] = ("A1", "A2", "B1", "B2", "C1", "C2")

TutorMode = Literal["skill", "roleplay", "free"]
NO_MISSION = "ninguna"
NO_VOCABULARY = "nada en particular"

_STEP_LABELS_FR: dict[CallKind, str] = {
    "lesson": "Leçon",
    "roleplay": "Jeu de rôle",
    "mission": "Mission",
    "unit_review": "Révision d'unité",
    "free": "Conversation libre",
}


class PlanModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CallChoice(PlanModel):
    """Choix de l'élève sur l'écran Parcours.

    - `unit_id` seul : travailler cette unité (ouverte : elle reprend où elle en était ;
      validée : révision d'unité) ;
    - `roleplay_id` : jouer ce jeu de rôle ou cette scène de l'unité ;
    - `replay_mission` : rejouer la mission (unité validée, ou mission déjà ouverte).
    """

    unit_id: str
    roleplay_id: str | None = None
    replay_mission: bool = False


class CallPlan(PlanModel):
    """Contenu d'un appel du programme, prêt pour le tuteur (prompts/04_tutor.md)."""

    kind: CallKind
    # bloc du tuteur : `skill` pour la leçon, `free` pour la conversation libre de dernier
    # recours, `roleplay` sinon
    tutor_mode: TutorMode
    unit_id: str  # vide pour la conversation libre (`kind == "free"`)
    unit_code: str
    unit_title_fr: str
    sub_level: str
    step_fr: str  # ex. « Jeu de rôle 2/3 », « Mission », « Scène 1/3 »
    reason_fr: str  # pourquoi cet appel (affichable, utile au débogage)
    roleplay: Roleplay | Mission | None = None
    duration_min: int
    vocabulary: tuple[VocabEntry, ...] = ()  # vocabulaire visé
    vocabulario: str  # {{vocabulario}} (variable ajoutée au prompt en T09)
    review_keys: tuple[str, ...] = ()  # SrsCard.key des cartes glissées dans {{repasos}}
    repasos: str  # {{repasos}}
    mision: str  # {{mision}}
    tema: str  # {{tema}}
    chosen: bool = False
    exam_ready: bool = False  # toutes les unités du niveau CECR actuel sont validées

    # Variables propres au mode, pour `TutorProfile.extra` (app/voice/tutor_prompt.py) :
    # tema et vocabulario, plus competencia… (leçon) ou nombre_personaje… (jeu de rôle).
    tutor_extra: dict[str, str]


class CallUpdate(PlanModel):
    """Résultat de `record_call`."""

    state: LearnerState
    record: CallRecord
    unit_validated: bool = False  # l'unité vient d'être validée par sa mission
    new_vocab: tuple[VocabItem, ...] = ()  # mots essentiels à mettre en cartes FSRS


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def level_open(unit: Unit, cefr_level: CefrLevel) -> bool:
    """Le niveau CECR de l'unité est atteint (sinon il faut l'examen de passage)."""
    return CEFR_ORDER.index(unit.cefr) <= CEFR_ORDER.index(cefr_level)


def is_open(curriculum: Curriculum, state: LearnerState, unit: Unit) -> bool:
    """Unité jouable et pas encore validée : niveau atteint, prérequis validés."""
    return (
        not state.is_validated(unit.id)
        and level_open(unit, state.cefr_level)
        and all(state.is_validated(p) for p in unit.prerequisites)
    )


def unit_calls(state: LearnerState, unit_id: str) -> list[CallRecord]:
    """Appels d'apprentissage d'une unité (leçons, jeux de rôle, missions), dans l'ordre."""
    return [c for c in state.history if c.unit_id == unit_id and c.kind != "unit_review"]


def current_unit(curriculum: Curriculum, state: LearnerState) -> Unit | None:
    """Unité en cours : la première ouverte déjà commencée, sinon la première ouverte."""
    open_units = [u for u in curriculum.units if is_open(curriculum, state, u)]
    started = [u for u in open_units if unit_calls(state, u.id)]
    if started:
        return started[0]
    return open_units[0] if open_units else None


def exam_ready(curriculum: Curriculum, state: LearnerState) -> bool:
    """Toutes les unités (projets compris) du niveau CECR actuel sont validées.

    C'est la condition « Compétences du parcours validées » de `exam_unlock`
    (app/grading/scoring.py).
    """
    units = [u for u in curriculum.units if u.cefr == state.cefr_level]
    return bool(units) and all(state.is_validated(u.id) for u in units)


def unit_mastery(curriculum: Curriculum, state: LearnerState, unit_id: str) -> float:
    """Maîtrise 0..1 pour le parcours : leçon 20 %, chaque jeu de rôle ≥ 12/20 + 20 %
    (jusqu'à 60 %), unité validée 100 %. Pour un projet : chaque scène jouée + 20 %."""
    if state.is_validated(unit_id):
        return 1.0
    unit = curriculum.unit(unit_id)
    calls = unit_calls(state, unit_id)
    if unit.kind == "project":
        played = {c.roleplay_id for c in calls if c.kind == "roleplay"}
        return min(0.2 * len(played), 0.6)
    mastery = 0.2 if any(c.kind == "lesson" for c in calls) else 0.0
    good = sum(1 for c in calls if c.kind == "roleplay" and c.grade20 >= MASTERED)
    return min(mastery + 0.2 * good, 0.8)


def _rating(grade20: float) -> fsrs.Rating:
    if grade20 >= REVIEW_GOOD:
        return fsrs.Rating.Good
    if grade20 >= STRUGGLING:
        return fsrs.Rating.Hard
    return fsrs.Rating.Again


def _last_roleplay_id(state: LearnerState) -> str | None:
    return state.history[-1].roleplay_id if state.history else None


def _play_counts(state: LearnerState) -> dict[str, int]:
    counts: dict[str, int] = {}
    for call in state.history:
        if call.roleplay_id:
            counts[call.roleplay_id] = counts.get(call.roleplay_id, 0) + 1
    return counts


def _rotate(candidates: Sequence[Roleplay], state: LearnerState) -> Roleplay:
    """Le moins joué, dans l'ordre de la liste, mais jamais celui de l'appel précédent."""
    last = _last_roleplay_id(state)
    allowed = [rp for rp in candidates if rp.id != last] or list(candidates)
    counts = _play_counts(state)
    return min(allowed, key=lambda rp: (counts.get(rp.id, 0), candidates.index(rp)))


# ---------------------------------------------------------------------------
# Étape d'une unité en cours
# ---------------------------------------------------------------------------


class _Step(PlanModel):
    kind: CallKind
    roleplay: Roleplay | Mission | None = None
    step_fr: str
    reason_fr: str


def _mission_step(unit: Unit, reason: str) -> _Step:
    return _Step(kind="mission", roleplay=unit.mission, step_fr="Mission", reason_fr=reason)


def _roleplay_step(unit: Unit, state: LearnerState, reason: str) -> _Step:
    rp = _rotate(unit.roleplays, state)
    index = unit.roleplays.index(rp) + 1
    label = "Scène" if unit.kind == "project" else "Jeu de rôle"
    return _Step(
        kind="roleplay",
        roleplay=rp,
        step_fr=f"{label} {index}/{len(unit.roleplays)}",
        reason_fr=reason,
    )


def _failed_mission_step(unit: Unit, state: LearnerState, calls: list[CallRecord]) -> _Step | None:
    """Projet, après une mission ratée : une scène, puis une nouvelle tentative."""
    missions = [i for i, c in enumerate(calls) if c.kind == "mission"]
    if not missions:
        return None
    if missions[-1] == len(calls) - 1:
        return _roleplay_step(unit, state, "Mission pas encore réussie : un jeu de rôle d'abord.")
    return _mission_step(unit, "Nouvelle tentative de la mission.")


def _project_step(unit: Unit, state: LearnerState, calls: list[CallRecord]) -> _Step:
    """Projet : les 3 scènes dans l'ordre ; une scène sous 10/20 est rejouée une fois, après
    la scène suivante (la dernière ne l'est pas : la mission la reprend) ; puis la mission."""
    retry = _failed_mission_step(unit, state, calls)
    if retry is not None:
        return retry
    last = _last_roleplay_id(state)
    plays: dict[str, list[float]] = {}
    for call in calls:
        if call.kind == "roleplay" and call.roleplay_id:
            plays.setdefault(call.roleplay_id, []).append(call.grade20)
    scenes = unit.roleplays
    for index, scene in enumerate(scenes[:-1]):
        grades = plays.get(scene.id, [])
        next_played = scenes[index + 1].id in plays
        if len(grades) == 1 and grades[0] < STRUGGLING and next_played and scene.id != last:
            return _Step(
                kind="roleplay",
                roleplay=scene,
                step_fr=f"Scène {index + 1}/{len(scenes)}",
                reason_fr="Scène rejouée : la première fois était sous 10/20.",
            )
    for index, scene in enumerate(scenes):
        if scene.id not in plays:
            return _Step(
                kind="roleplay",
                roleplay=scene,
                step_fr=f"Scène {index + 1}/{len(scenes)}",
                reason_fr="Scène suivante du projet.",
            )
    return _mission_step(unit, "Les trois scènes sont jouées : place à la mission finale.")


def _struggling(calls: list[CallRecord]) -> bool:
    """Les deux derniers appels de l'unité sont sous 10/20, sans leçon entre eux."""
    last_two = calls[-2:]
    return (
        len(last_two) == 2
        and all(c.grade20 < STRUGGLING for c in last_two)
        and not any(c.kind == "lesson" for c in last_two)
    )


_REPRISE = _Step(
    kind="lesson",
    step_fr="Leçon de reprise",
    reason_fr="Deux appels sous 10/20 : on reprend la leçon, plus lentement.",
)


def _unit_step(unit: Unit, state: LearnerState) -> _Step:
    """Étape suivante d'une unité ouverte (non validée).

    Dans l'ordre :
    1. pas encore de leçon → leçon ;
    2. mission ratée au dernier appel → leçon de reprise si c'est la 2e mission ratée depuis
       la dernière leçon, sinon un jeu de rôle ;
    3. mission ratée plus tôt (depuis la dernière leçon) → leçon de reprise si les deux
       derniers appels sont sous 10/20, sinon nouvelle tentative de la mission ;
    4. garde-fou : 6 jeux de rôle faits et le dernier appel est un jeu de rôle → mission
       (avant la leçon de reprise) ;
    5. deux derniers appels sous 10/20 → leçon de reprise ;
    6. au moins 2 jeux de rôle et moyenne des deux derniers appels ≥ 12/20 → mission ;
    7. sinon un jeu de rôle.
    Un élève qui rate tout tourne donc entre leçon de reprise, jeu de rôle et mission, sans
    jamais enchaîner mission ratée, jeu de rôle, mission ratée…
    """
    calls = unit_calls(state, unit.id)
    if unit.kind == "project":
        return _project_step(unit, state, calls)

    lessons = [i for i, c in enumerate(calls) if c.kind == "lesson"]
    if not lessons:
        return _Step(
            kind="lesson",
            step_fr="Leçon",
            reason_fr="Nouvelle unité : on commence par la leçon.",
        )
    since_lesson = calls[lessons[-1] + 1 :]
    failed_missions = sum(1 for c in since_lesson if c.kind == "mission")
    if since_lesson and since_lesson[-1].kind == "mission":
        if failed_missions >= 2:
            return _Step(
                kind="lesson",
                step_fr="Leçon de reprise",
                reason_fr="Deux missions ratées : on reprend la leçon, plus lentement.",
            )
        return _roleplay_step(unit, state, "Mission pas encore réussie : un jeu de rôle d'abord.")
    if failed_missions:
        if _struggling(calls):
            return _REPRISE
        return _mission_step(unit, "Nouvelle tentative de la mission.")

    roleplays = sum(1 for c in calls[lessons[0] :] if c.kind == "roleplay")
    last_is_roleplay = calls[-1].kind == "roleplay"
    if roleplays >= ROLEPLAY_GUARD and last_is_roleplay:
        return _mission_step(unit, f"{ROLEPLAY_GUARD} jeux de rôle faits : mission proposée.")
    if _struggling(calls):
        return _REPRISE
    last_two = calls[-2:]
    if roleplays >= MIN_ROLEPLAYS_BEFORE_MISSION and _mean([c.grade20 for c in last_two]) >= (
        MASTERED
    ):
        return _mission_step(unit, "Moyenne des deux derniers appels ≥ 12/20 : mission ouverte.")
    return _roleplay_step(unit, state, "On travaille l'unité en jeu de rôle.")


# ---------------------------------------------------------------------------
# Révisions d'unité
# ---------------------------------------------------------------------------


def _review_step(unit: Unit, state: LearnerState, reason: str) -> _Step:
    rp = _rotate(unit.roleplays, state)
    return _Step(kind="unit_review", roleplay=rp, step_fr="Révision d'unité", reason_fr=reason)


def _reviewable(curriculum: Curriculum, state: LearnerState) -> list[tuple[UnitCard, Unit]]:
    """Unités validées (pas seulement acquises) avec leur carte, de la plus en retard à la
    moins en retard ; égalité : ordre du programme."""
    items = [
        (progress.card, curriculum.unit(unit_id))
        for unit_id, progress in state.units.items()
        if progress.card is not None and unit_id in curriculum.by_id
    ]
    return sorted(items, key=lambda item: (item[0].due, curriculum.order[item[1].id]))


def _acquired_fallback(curriculum: Curriculum, state: LearnerState) -> Unit | None:
    """Unité acquise (examen de départ) la moins récemment jouée ; à égalité, la plus avancée
    dans le programme. Sert quand aucune unité n'est ouverte ni révisable (élève placé en C1,
    par ex.)."""
    acquired = [
        curriculum.unit(unit_id)
        for unit_id, progress in state.units.items()
        if progress.validated and unit_id in curriculum.by_id
    ]
    if not acquired:
        return None
    last_played: dict[str, int] = {}
    for index, call in enumerate(state.history):
        last_played[call.unit_id] = index
    return min(
        acquired,
        key=lambda unit: (last_played.get(unit.id, -1), -curriculum.order[unit.id]),
    )


def _recent_review(state: LearnerState) -> bool:
    return any(c.kind == "unit_review" for c in state.history[-REVIEW_SPACING:])


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------


def _target_vocabulary(curriculum: Curriculum, unit: Unit, step: _Step) -> tuple[VocabEntry, ...]:
    """Vocabulaire visé : mots essentiels pour une leçon ou une révision, mots visés du jeu
    de rôle sinon (pris dans l'unité ou ses prérequis)."""
    if step.kind == "lesson" or step.roleplay is None:
        words = unit.core_vocabulary
        if not words:  # projet : mots essentiels des unités qu'il assemble
            words = [
                entry
                for prereq in unit.prerequisites
                for entry in curriculum.unit(prereq).core_vocabulary
            ]
        return tuple(words[:MAX_TARGET_WORDS])
    lookup: dict[str, VocabEntry] = {}
    for source in [unit.id, *unit.prerequisites]:
        for entry in curriculum.unit(source).vocabulary:
            lookup.setdefault(entry.es, entry)
    return tuple(lookup[w] for w in step.roleplay.target_words if w in lookup)


def _mission_text(unit: Unit, step: _Step) -> str:
    roleplay = step.roleplay
    if step.kind not in ("mission", "unit_review") or not isinstance(roleplay, Mission):
        return NO_MISSION
    objectives = "; ".join(
        f"{i}) {o.rstrip('.')}" for i, o in enumerate(roleplay.objectives_es, start=1)
    )
    return f"misión de la unidad «{unit.title_es}»: {objectives}."


def _quote(words: Sequence[str]) -> str:
    return ", ".join(f"«{w}»" for w in words) if words else NO_VOCABULARY


def _build_plan(
    curriculum: Curriculum,
    state: LearnerState,
    unit: Unit,
    step: _Step,
    now: datetime,
    *,
    chosen: bool,
) -> CallPlan:
    vocabulary = _target_vocabulary(curriculum, unit, step)
    picked = pick_for_call(state.review_cards, now)
    if step.kind == "lesson":
        duration = 8
    elif step.kind == "unit_review" and not isinstance(step.roleplay, Mission):
        duration = 8
    else:
        assert step.roleplay is not None
        duration = step.roleplay.duration_min
    extra = {"tema": unit.theme_es, "vocabulario": _quote([entry.es for entry in vocabulary])}
    if step.kind == "lesson":
        extra |= {
            "competencia": unit.title_es,
            "nivel_competencia": unit.sub_level,
            "descripcion_competencia": unit.theme_es,
            "estructuras": unit.structures_es,
        }
    elif step.roleplay is not None:
        character = step.roleplay.character
        extra |= {
            "nombre_personaje": character.name,
            "descripcion_personaje": character.description_es,
            "acento_personaje": character.accent,
            "caracter": character.caracter_es,
            "situacion": step.roleplay.situation_es,
            "meta_alumno": step.roleplay.goal_es,
            "complicaciones": step.roleplay.complications_es,
        }
    return CallPlan(
        kind=step.kind,
        tutor_mode="skill" if step.kind == "lesson" else "roleplay",
        unit_id=unit.id,
        unit_code=unit.code,
        unit_title_fr=unit.title_fr,
        sub_level=unit.sub_level,
        step_fr=step.step_fr,
        reason_fr=step.reason_fr,
        roleplay=step.roleplay,
        duration_min=duration,
        vocabulary=vocabulary,
        vocabulario=_quote([entry.es for entry in vocabulary]),
        review_keys=tuple(card.key for card in picked),
        repasos=repasos(picked),
        mision=_mission_text(unit, step),
        tema=unit.theme_es,
        chosen=chosen,
        exam_ready=exam_ready(curriculum, state),
        tutor_extra=extra,
    )


def _free_plan(state: LearnerState, now: datetime, reason: str) -> CallPlan:
    """Conversation libre : dernier recours quand le programme n'a rien à proposer."""
    picked = pick_for_call(state.review_cards, now)
    tema = "conversación libre"
    return CallPlan(
        kind="free",
        tutor_mode="free",
        unit_id="",
        unit_code="",
        unit_title_fr="",
        sub_level="",
        step_fr=_STEP_LABELS_FR["free"],
        reason_fr=reason,
        duration_min=10,
        vocabulario=NO_VOCABULARY,
        review_keys=tuple(card.key for card in picked),
        repasos=repasos(picked),
        mision=NO_MISSION,
        tema=tema,
        tutor_extra={"tema": tema, "vocabulario": NO_VOCABULARY},
    )


def _chosen_step(curriculum: Curriculum, state: LearnerState, choice: CallChoice) -> _Step:
    unit = curriculum.unit(choice.unit_id)
    validated = state.is_validated(unit.id)
    if not validated and not is_open(curriculum, state, unit):
        raise ValueError(f"unité fermée : {unit.id} (prérequis ou niveau manquant)")
    if choice.roleplay_id is not None:
        roleplay = unit.roleplay(choice.roleplay_id)
        if roleplay is None:
            raise ValueError(f"jeu de rôle inconnu dans {unit.id} : {choice.roleplay_id}")
        if isinstance(roleplay, Mission):
            choice = CallChoice(unit_id=unit.id, replay_mission=True)
        else:
            kind: CallKind = "unit_review" if validated else "roleplay"
            index = unit.roleplays.index(roleplay) + 1
            return _Step(
                kind=kind,
                roleplay=roleplay,
                step_fr=f"{_STEP_LABELS_FR[kind]} {index}/{len(unit.roleplays)}",
                reason_fr="Choisi par l'élève.",
            )
    if choice.replay_mission:
        if validated:
            return _Step(
                kind="unit_review",
                roleplay=unit.mission,
                step_fr="Mission rejouée",
                reason_fr="Mission rejouée à la demande de l'élève.",
            )
        step = _unit_step(unit, state)
        if step.kind != "mission":
            raise ValueError(f"la mission de {unit.id} n'est pas encore ouverte")
        return step.model_copy(update={"reason_fr": "Choisi par l'élève."})
    if validated:
        return _review_step(unit, state, "Révision choisie par l'élève.")
    return _unit_step(unit, state).model_copy(update={"reason_fr": "Unité choisie par l'élève."})


def plan_next_call(
    state: LearnerState,
    now: datetime,
    choice: CallChoice | None = None,
    curriculum: Curriculum | None = None,
) -> CallPlan:
    """Contenu de l'appel suivant. Fonction pure et déterministe.

    Ne lève jamais d'exception pour un état valide (voir les replis en tête du module).
    Lève ValueError seulement si le choix de l'élève est impossible (unité inconnue ou
    fermée, jeu de rôle inconnu, mission pas encore ouverte).
    """
    curriculum = curriculum or load_curriculum()
    now = to_utc(now)

    if choice is not None:
        step = _chosen_step(curriculum, state, choice)
        unit = curriculum.unit(choice.unit_id)
        return _build_plan(curriculum, state, unit, step, now, chosen=True)

    reviewable = _reviewable(curriculum, state)
    due = [(card, unit) for card, unit in reviewable if card.due <= now]
    if due and not _recent_review(state):
        card, unit = due[0]
        step = _review_step(unit, state, f"Révision due depuis le {card.due:%d/%m/%Y}.")
        return _build_plan(curriculum, state, unit, step, now, chosen=False)

    unit = current_unit(curriculum, state)
    if unit is not None:
        return _build_plan(curriculum, state, unit, _unit_step(unit, state), now, chosen=False)

    if reviewable:
        card, unit = reviewable[0]
        reason = (
            "Toutes les unités du niveau sont validées : révision en attendant l'examen."
            if exam_ready(curriculum, state)
            else "Programme terminé : révision."
        )
        step = _review_step(unit, state, reason)
        return _build_plan(curriculum, state, unit, step, now, chosen=False)

    unit = _acquired_fallback(curriculum, state)
    if unit is not None:
        step = _review_step(
            unit, state, "Rien de nouveau à ce niveau : révision d'une unité déjà acquise."
        )
        return _build_plan(curriculum, state, unit, step, now, chosen=False)
    return _free_plan(state, now, "Rien à proposer dans le programme : conversation libre.")


# ---------------------------------------------------------------------------
# Mise à jour après un appel noté
# ---------------------------------------------------------------------------


def _vocab_items(unit: Unit) -> tuple[VocabItem, ...]:
    return tuple(
        VocabItem(word=entry.es, translation_fr=entry.fr, example=entry.example or "")
        for entry in unit.core_vocabulary
    )


def record_call(
    state: LearnerState,
    plan: CallPlan,
    grade20: float,
    now: datetime,
    *,
    mission_done: bool | None = None,
    session_id: str | None = None,
    curriculum: Curriculum | None = None,
) -> CallUpdate:
    """Ajoute l'appel noté à l'historique et met l'avancement à jour.

    - Première leçon d'une unité → ses mots essentiels sont renvoyés dans `new_vocab`, pour
      en faire des cartes FSRS (`app.srs.new_vocab_card`).
    - Mission d'une unité ouverte réussie (≥ 12/20 et `mission_done` pas False) → unité
      validée et première carte « unité » (≥ 14 → GOOD, sinon HARD). Après le garde-fou des
      6 jeux de rôle, la note seule compte : ≥ 10/20 suffit, même si l'évaluateur répond
      `mision_cumplida=false` (sous 12 → AGAIN : l'unité revient vite).
    - Conversation libre (`kind == "free"`) → seulement ajoutée à l'historique.
    - Révision d'unité (ou mission d'une unité déjà validée) → la carte « unité » est notée :
      ≥ 14 → GOOD, 10 à 14 → HARD, < 10 → AGAIN.
    """
    curriculum = curriculum or load_curriculum()
    now = to_utc(now)
    if plan.kind == "free":
        record = CallRecord(
            at=now,
            kind="free",
            unit_id="",
            grade20=grade20,
            chosen=plan.chosen,
            session_id=session_id,
        )
        new_state = state.model_copy(update={"history": (*state.history, record)})
        return CallUpdate(state=new_state, record=record)
    unit = curriculum.unit(plan.unit_id)
    record = CallRecord(
        at=now,
        kind=plan.kind,
        unit_id=unit.id,
        roleplay_id=plan.roleplay.id if plan.roleplay else None,
        grade20=grade20,
        mission_done=mission_done,
        chosen=plan.chosen,
        session_id=session_id,
    )
    previous_calls = unit_calls(state, unit.id)
    progress = state.progress(unit.id)
    units = dict(state.units)
    validated_now = False
    new_vocab: tuple[VocabItem, ...] = ()

    if plan.kind == "lesson" and not any(c.kind == "lesson" for c in previous_calls):
        new_vocab = _vocab_items(unit)

    if progress.validated and plan.kind in ("unit_review", "mission"):
        if progress.card is not None:  # une unité acquise par l'examen n'a pas de carte
            units[unit.id] = progress.model_copy(
                update={"card": progress.card.rate(_rating(grade20), now)}
            )
    elif plan.kind == "mission":
        roleplays = sum(1 for c in previous_calls if c.kind == "roleplay")
        guard = unit.kind == "unit" and roleplays >= ROLEPLAY_GUARD
        if guard:  # garde-fou : la note seule compte
            passed = grade20 >= STRUGGLING
        else:
            passed = grade20 >= MASTERED and mission_done is not False
        if passed:
            rating = (
                fsrs.Rating.Again
                if grade20 < MASTERED
                else fsrs.Rating.Good
                if grade20 >= REVIEW_GOOD
                else fsrs.Rating.Hard
            )
            units[unit.id] = UnitProgress(
                unit_id=unit.id, validated_at=now, card=UnitCard.first(rating, now)
            )
            validated_now = True

    new_state = state.model_copy(update={"history": (*state.history, record), "units": units})
    return CallUpdate(
        state=new_state, record=record, unit_validated=validated_now, new_vocab=new_vocab
    )


def apply_placement(
    state: LearnerState, sub_level: str, curriculum: Curriculum | None = None
) -> LearnerState:
    """Après l'examen de départ : les unités des sous-niveaux en dessous de `sub_level` sont
    acquises (validées, sans révision programmée, rejouables), et le niveau CECR est mis à
    jour. Le programme reprend à la première unité de `sub_level`."""
    curriculum = curriculum or load_curriculum()
    order = [block.sub_level for block in curriculum.sub_levels]
    cefr: CefrLevel = sub_level.split(".")[0]  # type: ignore[assignment]
    units = dict(state.units)
    if sub_level in order:
        below = set(order[: order.index(sub_level)])
    else:  # au-delà des données (C1, C2) : tout est acquis
        below = set(order) if CEFR_ORDER.index(cefr) >= CEFR_ORDER.index("C1") else set()
    for unit in curriculum.units:
        if unit.sub_level in below and not state.is_validated(unit.id):
            units[unit.id] = UnitProgress(unit_id=unit.id, acquired=True)
    return state.model_copy(update={"cefr_level": cefr, "units": units})
