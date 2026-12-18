"""Tests du choix de l'appel (`plan_next_call`) et de la mise à jour (`record_call`)."""

from datetime import timedelta

import pytest

from app.curriculum.models import Curriculum, Mission
from app.curriculum.planner import (
    ROLEPLAY_GUARD,
    CallChoice,
    apply_placement,
    current_unit,
    exam_ready,
    plan_next_call,
    record_call,
)
from app.curriculum.state import LearnerState
from app.shared.types import VocabItem
from app.srs import new_vocab_card
from tests.curriculum.factories import START, simulate, small_curriculum

CUR = small_curriculum()


def kinds(plans):
    return [(p.unit_id, p.kind) for p in plans]


# ---------------------------------------------------------------------------
# Déterminisme
# ---------------------------------------------------------------------------


def test_same_state_same_date_same_plan():
    _, state = simulate(CUR, lambda i, p: 13 + (i % 3), 9)
    now = START + timedelta(days=20)
    first = plan_next_call(state, now, curriculum=CUR)
    second = plan_next_call(state.model_copy(), now, curriculum=CUR)
    assert first == second


def test_same_grades_same_sequence():
    grader = lambda i, p: [16, 9, 12, 7, 14][i % 5]  # noqa: E731
    first, _ = simulate(CUR, grader, 40)
    second, _ = simulate(CUR, grader, 40)
    assert first == second


# ---------------------------------------------------------------------------
# Progression dans une unité
# ---------------------------------------------------------------------------


def test_good_student_does_lesson_two_roleplays_and_mission():
    plans, state = simulate(CUR, lambda i, p: 16, 4)
    assert kinds(plans) == [
        ("u1", "lesson"),
        ("u1", "roleplay"),
        ("u1", "roleplay"),
        ("u1", "mission"),
    ]
    assert state.is_validated("u1")
    assert plan_next_call(state, START + timedelta(days=4), curriculum=CUR).unit_id == "u2"


def test_average_student_needs_a_third_roleplay():
    grades = iter([12, 11, 12, 13, 15])
    plans, state = simulate(CUR, lambda i, p: next(grades), 5)
    assert [p.kind for p in plans] == ["lesson", "roleplay", "roleplay", "roleplay", "mission"]
    assert state.is_validated("u1")


def test_struggling_student_gets_a_lesson_again():
    plans, _ = simulate(CUR, lambda i, p: 8, 5)
    # leçon, jeu de rôle (la leçon compte dans les deux derniers), jeu de rôle, puis reprise
    assert [p.kind for p in plans[:4]] == ["lesson", "roleplay", "roleplay", "lesson"]
    assert plans[3].step_fr == "Leçon de reprise"


def test_guard_opens_the_mission_and_a_pass_at_10_validates():
    plans, state = simulate(CUR, lambda i, p: 11, 12)
    u1 = [p for p in plans if p.unit_id == "u1"]
    roleplays_before_mission = 0
    for plan in u1:
        if plan.kind == "mission":
            break
        roleplays_before_mission += plan.kind == "roleplay"
    assert roleplays_before_mission == ROLEPLAY_GUARD
    assert state.is_validated("u1")
    card = state.units["u1"].card
    assert card is not None and card.stability is not None


def test_failed_mission_then_roleplay_then_new_attempt():
    grades = iter([15, 15, 15, 9, 15, 15])
    plans, state = simulate(CUR, lambda i, p: next(grades), 6)
    assert [p.kind for p in plans] == [
        "lesson", "roleplay", "roleplay", "mission", "roleplay", "mission"
    ]
    assert state.is_validated("u1")


def test_mission_not_done_does_not_validate():
    plans, state = simulate(CUR, lambda i, p: 16, 3)
    mission = plan_next_call(state, START + timedelta(days=3), curriculum=CUR)
    assert mission.kind == "mission"
    update = record_call(
        state, mission, 18, START + timedelta(days=3), mission_done=False, curriculum=CUR
    )
    assert not update.unit_validated
    assert not update.state.is_validated("u1")


def test_project_plays_three_scenes_then_mission():
    plans, state = simulate(CUR, lambda i, p: 16, 30)
    p1 = [p for p in plans if p.unit_id == "p1" and p.kind != "unit_review"]
    assert [p.kind for p in p1] == ["roleplay", "roleplay", "roleplay", "mission"]
    assert [p.roleplay.id for p in p1[:3]] == ["p1-escena1", "p1-escena2", "p1-escena3"]
    assert state.is_validated("p1")


def test_project_failed_scene_is_replayed_after_the_next_one():
    def grader(i, plan):
        return 8 if plan.roleplay and plan.roleplay.id == "p1-escena1" else 16

    plans, _ = simulate(CUR, grader, 40)
    p1 = [p.roleplay.id for p in plans if p.unit_id == "p1" and p.kind == "roleplay"]
    assert p1[:4] == ["p1-escena1", "p1-escena2", "p1-escena1", "p1-escena3"]


# ---------------------------------------------------------------------------
# Jamais deux fois de suite le même jeu de rôle
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "grader",
    [
        lambda i, p: 17,
        lambda i, p: 8,
        lambda i, p: 11,
        lambda i, p: [16, 9][i % 2],
        lambda i, p: [12, 7, 15, 10, 19][i % 5],
    ],
)
def test_never_the_same_roleplay_twice_in_a_row(grader):
    plans, _ = simulate(CUR, grader, 120)
    ids = [p.roleplay.id if p.roleplay else None for p in plans]
    for previous, current in zip(ids, ids[1:], strict=False):
        assert current is None or current != previous


# ---------------------------------------------------------------------------
# Révisions d'unité
# ---------------------------------------------------------------------------


def test_validated_units_come_back_in_review():
    plans, state = simulate(CUR, lambda i, p: 16, 60)
    reviewed = {p.unit_id for p in plans if p.kind == "unit_review"}
    assert {"u1", "u2", "u3"} <= reviewed
    for unit_id in ("u1", "u2", "u3"):
        assert state.units[unit_id].card.reps >= 2  # validation + au moins une révision


def test_review_appears_when_due_and_at_most_one_call_in_four():
    plans, _ = simulate(CUR, lambda i, p: 16, 60)
    # Tant qu'il reste des unités à apprendre (ensuite, en attendant l'examen de passage,
    # il n'y a plus que des révisions).
    learning = [p for p in plans if not p.exam_ready]
    review_indexes = [i for i, p in enumerate(learning) if p.kind == "unit_review"]
    assert review_indexes
    for a, b in zip(review_indexes, review_indexes[1:], strict=False):
        assert b - a >= 4


def test_review_waits_until_due():
    plans, state = simulate(CUR, lambda i, p: 16, 4)  # u1 validée au 4e appel
    card = state.units["u1"].card
    before = plan_next_call(state, card.due - timedelta(hours=1), curriculum=CUR)
    after = plan_next_call(state, card.due + timedelta(hours=1), curriculum=CUR)
    assert before.kind == "lesson" and before.unit_id == "u2"
    assert after.kind == "unit_review" and after.unit_id == "u1"


def test_good_review_pushes_the_next_one_further():
    _, state = simulate(CUR, lambda i, p: 16, 4)
    card = state.units["u1"].card
    first_interval = card.due - card.last_review
    review = plan_next_call(state, card.due, curriculum=CUR)
    assert review.kind == "unit_review"
    after = record_call(state, review, 17, card.due, curriculum=CUR).state.units["u1"].card
    assert after.due - after.last_review > first_interval


def test_bad_review_brings_it_back_soon():
    _, state = simulate(CUR, lambda i, p: 16, 4)
    card = state.units["u1"].card
    review = plan_next_call(state, card.due, curriculum=CUR)
    good = record_call(state, review, 17, card.due, curriculum=CUR).state.units["u1"].card
    bad = record_call(state, review, 6, card.due, curriculum=CUR).state.units["u1"].card
    assert bad.due < good.due


# ---------------------------------------------------------------------------
# Choix de l'élève
# ---------------------------------------------------------------------------


def test_choice_of_a_locked_unit_is_refused():
    with pytest.raises(ValueError, match="fermée"):
        plan_next_call(LearnerState(), START, CallChoice(unit_id="u2"), curriculum=CUR)


def test_choice_of_a_roleplay_in_the_current_unit():
    plan = plan_next_call(
        LearnerState(), START, CallChoice(unit_id="u1", roleplay_id="u1-rp3"), curriculum=CUR
    )
    assert plan.kind == "roleplay" and plan.roleplay.id == "u1-rp3" and plan.chosen


def test_choice_of_an_open_unit_other_than_the_current_one():
    _, state = simulate(CUR, lambda i, p: 16, 4)  # u1 validée : u2 et u3 ouvertes
    plan = plan_next_call(state, START, CallChoice(unit_id="u3"), curriculum=CUR)
    assert plan.unit_id == "u3" and plan.kind == "lesson" and plan.chosen


def test_replay_mission_of_a_validated_unit_is_a_review():
    _, state = simulate(CUR, lambda i, p: 16, 4)
    plan = plan_next_call(
        state, START, CallChoice(unit_id="u1", replay_mission=True), curriculum=CUR
    )
    assert plan.kind == "unit_review"
    assert isinstance(plan.roleplay, Mission)
    assert plan.mision.startswith("misión de la unidad")
    reps = state.units["u1"].card.reps
    after = record_call(state, plan, 15, START + timedelta(days=5), curriculum=CUR).state
    assert after.units["u1"].card.reps == reps + 1


def test_mission_cannot_be_chosen_before_it_opens():
    with pytest.raises(ValueError, match="pas encore ouverte"):
        plan_next_call(
            LearnerState(), START, CallChoice(unit_id="u1", replay_mission=True), curriculum=CUR
        )


# ---------------------------------------------------------------------------
# Niveaux, examen de passage et examen de départ
# ---------------------------------------------------------------------------


def test_next_cefr_level_waits_for_the_exam():
    plans, state = simulate(CUR, lambda i, p: 16, 40)
    assert state.is_validated("p1")
    assert exam_ready(CUR, state)
    assert all(p.unit_id != "u4" for p in plans)  # A2 fermé tant que le niveau est A1
    assert plans[-1].kind == "unit_review" and plans[-1].exam_ready
    passed = state.model_copy(update={"cefr_level": "A2"})
    assert plan_next_call(passed, START + timedelta(days=41), curriculum=CUR).unit_id in (
        "u4",
        "u1",
        "u2",
        "u3",
        "p1",
    )
    assert current_unit(CUR, passed).id == "u4"


def test_placement_marks_lower_units_as_acquired():
    state = apply_placement(LearnerState(), "A2.1", curriculum=CUR)
    assert state.cefr_level == "A2"
    assert all(state.units[u].acquired for u in ("u1", "u2", "u3", "p1"))
    plan = plan_next_call(state, START, curriculum=CUR)
    assert plan.unit_id == "u4" and plan.kind == "lesson"


def test_acquired_units_have_no_scheduled_review():
    state = apply_placement(LearnerState(), "A2.1", curriculum=CUR)
    plans, _ = simulate(CUR, lambda i, p: 16, 10, state=state)
    assert not [p for p in plans if p.kind == "unit_review" and p.unit_id != "u4"]


# ---------------------------------------------------------------------------
# Contenu du plan
# ---------------------------------------------------------------------------


def test_lesson_targets_core_words_and_creates_vocab_cards_once():
    plan = plan_next_call(LearnerState(), START, curriculum=CUR)
    assert plan.tutor_mode == "skill"
    assert [v.es for v in plan.vocabulary] == [f"u1 palabra {i}" for i in range(8)]
    assert plan.vocabulario.startswith("«u1 palabra 0»")
    assert plan.mision == "ninguna"
    update = record_call(LearnerState(), plan, 14, START, curriculum=CUR)
    assert len(update.new_vocab) == 8
    again = plan.model_copy(update={"step_fr": "Leçon de reprise"})
    assert record_call(update.state, again, 14, START, curriculum=CUR).new_vocab == ()


def test_roleplay_plan_fills_the_character_block():
    _, state = simulate(CUR, lambda i, p: 16, 1)
    plan = plan_next_call(state, START + timedelta(days=1), curriculum=CUR)
    assert plan.tutor_mode == "roleplay"
    extra = plan.tutor_extra
    assert extra["nombre_personaje"] == "Lupita"
    assert {"situacion", "meta_alumno", "complicaciones", "tema", "vocabulario"} <= set(extra)


def test_due_srs_cards_go_into_repasos():
    card = new_vocab_card(
        VocabItem(word="agotado", translation_fr="épuisé", example="Estoy agotado."),
        START - timedelta(days=3),
    )
    state = LearnerState(review_cards=(card,))
    plan = plan_next_call(state, START, curriculum=CUR)
    assert "agotado" in plan.repasos
    assert plan.review_keys == (card.key,)


# ---------------------------------------------------------------------------
# Corrections après relecture : élève en échec, garde-fou, replis
# ---------------------------------------------------------------------------


def test_failing_student_never_loops_mission_roleplay_mission():
    """Un élève à 5/20 ne tourne pas sans fin entre mission et jeu de rôle : entre deux
    missions, il y a toujours une leçon de reprise."""
    plans, state = simulate(CUR, lambda i, p: 5, 60)
    assert not state.is_validated("u1")
    u1 = [p.kind for p in plans if p.unit_id == "u1"]
    assert u1.count("mission") >= 2
    missions = [i for i, kind in enumerate(u1) if kind == "mission"]
    for first, second in zip(missions, missions[1:], strict=False):
        assert "lesson" in u1[first:second]


def test_failed_mission_and_weak_roleplay_bring_the_lesson_back():
    grades = iter([15, 15, 15, 9, 9])
    plans, _ = simulate(CUR, lambda i, p: next(grades), 5)
    assert [p.kind for p in plans] == ["lesson", "roleplay", "roleplay", "mission", "roleplay"]
    _, state = simulate(CUR, lambda i, p: [15, 15, 15, 9, 9][i], 5)
    nxt = plan_next_call(state, START + timedelta(days=5), curriculum=CUR)
    assert nxt.kind == "lesson" and nxt.step_fr == "Leçon de reprise"


def test_two_failed_missions_bring_the_lesson_back():
    grades = [15, 15, 15, 9, 15, 9]
    plans, state = simulate(CUR, lambda i, p: grades[i], len(grades))
    assert [p.kind for p in plans] == [
        "lesson", "roleplay", "roleplay", "mission", "roleplay", "mission"
    ]
    nxt = plan_next_call(state, START + timedelta(days=6), curriculum=CUR)
    assert nxt.kind == "lesson" and "Deux missions ratées" in nxt.reason_fr


def test_guard_comes_before_the_reprise_lesson():
    """Après 6 jeux de rôle, la mission passe avant la leçon de reprise, même si les deux
    derniers appels sont sous 10/20."""
    grades = [11, 11, 11, 11, 11, 9, 9]  # leçon puis 6 jeux de rôle
    plans, state = simulate(CUR, lambda i, p: grades[i], len(grades))
    assert [p.kind for p in plans] == ["lesson"] + ["roleplay"] * ROLEPLAY_GUARD
    nxt = plan_next_call(state, START + timedelta(days=7), curriculum=CUR)
    assert nxt.kind == "mission"


def test_guard_mission_validates_on_the_grade_alone():
    """Au garde-fou, `mision_cumplida=false` n'empêche pas de valider à ≥ 10/20."""
    _, state = simulate(CUR, lambda i, p: 11, 1 + ROLEPLAY_GUARD)
    now = START + timedelta(days=1 + ROLEPLAY_GUARD)
    mission = plan_next_call(state, now, curriculum=CUR)
    assert mission.kind == "mission"
    update = record_call(state, mission, 11, now, mission_done=False, curriculum=CUR)
    assert update.unit_validated and update.state.is_validated("u1")


def test_placement_beyond_the_data_reviews_acquired_units():
    """Élève placé en C1 : tout est acquis ; plan_next_call ne lève pas d'exception et fait
    réviser les unités acquises à tour de rôle."""
    state = apply_placement(LearnerState(), "C1.1", curriculum=CUR)
    assert state.cefr_level == "C1"
    plans, _ = simulate(CUR, lambda i, p: 16, 10, state=state)
    assert all(p.kind == "unit_review" for p in plans)
    assert {p.unit_id for p in plans} == {"u1", "u2", "u3", "p1", "u4"}
    ids = [p.roleplay.id for p in plans]
    assert all(a != b for a, b in zip(ids, ids[1:], strict=False))


def test_empty_programme_falls_back_to_free_conversation():
    empty = Curriculum(sub_levels=[])
    plan = plan_next_call(LearnerState(), START, curriculum=empty)
    assert plan.kind == "free" and plan.tutor_mode == "free" and plan.unit_id == ""
    update = record_call(LearnerState(), plan, 14, START, curriculum=empty)
    assert update.record.kind == "free" and not update.state.units
