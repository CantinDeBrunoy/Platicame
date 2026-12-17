"""Tests des calculs de notes (moyenne, niveaux, tendances, déblocage et réussite d'examen)."""

import pytest

from app.grading.scoring import (
    SKILLS,
    SUB_LEVELS,
    WEIGHTS,
    build_next_exam,
    cefr_of,
    exam_passed,
    exam_unlock,
    global_level,
    global_level_score,
    history_means,
    index_to_level,
    level_to_index,
    mean,
    next_cefr_level,
    round_half,
    skill_trends,
    trend,
    weighted_average,
)


def grades(**overrides: float) -> dict:
    base = {s: 12.0 for s in SKILLS}
    base.update(overrides)
    return base


# --- moyenne pondérée -----------------------------------------------------------------------


def test_weights_sum_to_one_and_match_the_rules() -> None:
    assert sum(WEIGHTS.values()) == pytest.approx(1.0)
    assert WEIGHTS == {
        "grammar": 0.20,
        "fluency": 0.20,
        "listening": 0.20,
        "vocabulary": 0.15,
        "interaction": 0.15,
        "pronunciation": 0.10,
    }


def test_weighted_average_uniform_and_mixed() -> None:
    assert weighted_average(grades()) == 12.0
    mixed = {
        "grammar": 10,
        "fluency": 14,
        "listening": 16,
        "vocabulary": 12,
        "interaction": 8,
        "pronunciation": 20,
    }
    # 0,2×(10+14+16) + 0,15×(12+8) + 0,1×20 = 8 + 3 + 2
    assert weighted_average(mixed) == 13.0


def test_weighted_average_requires_all_skills() -> None:
    incomplete = grades()
    del incomplete["pronunciation"]
    with pytest.raises(ValueError, match="pronunciation"):
        weighted_average(incomplete)


def test_round_half() -> None:
    assert round_half(12.3) == 12.5
    assert round_half(12.2) == 12.0
    assert round_half(12.25) == 12.5
    assert round_half(12.75) == 13.0
    assert round_half(-3) == 0.0
    assert round_half(25) == 20.0


def test_mean() -> None:
    assert mean([]) is None
    assert mean([10, 11, 12]) == 11.0


# --- niveaux --------------------------------------------------------------------------------


def test_level_scale_1_to_12() -> None:
    assert len(SUB_LEVELS) == 12
    assert level_to_index("A1.1") == 1
    assert level_to_index("B1.2") == 6
    assert level_to_index("C2.2") == 12
    assert [index_to_level(i) for i in range(1, 13)] == list(SUB_LEVELS)
    with pytest.raises(ValueError):
        level_to_index("B3.1")


def test_index_to_level_rounds_half_up_and_clamps() -> None:
    assert index_to_level(5.49) == "B1.1"
    assert index_to_level(5.5) == "B1.2"
    assert index_to_level(0.2) == "A1.1"
    assert index_to_level(13.7) == "C2.2"


def test_global_level_is_weighted() -> None:
    levels = {s: "B1.1" for s in SKILLS}
    assert global_level_score(levels) == 5.0
    assert global_level(levels) == "B1.1"
    # grammaire + aisance + compréhension (60 %) en B1.2 (6), le reste en B1.1 (5) → 5,6
    levels.update(grammar="B1.2", fluency="B1.2", listening="B1.2")
    assert global_level_score(levels) == 5.6
    assert global_level(levels) == "B1.2"
    # seule la prononciation (10 %) beaucoup plus haut : ne suffit pas
    only_pron = {s: "A2.1" for s in SKILLS} | {"pronunciation": "C1.1"}
    assert global_level_score(only_pron) == pytest.approx(3.6)
    assert global_level(only_pron) == "A2.2"


def test_cefr_and_next_level() -> None:
    assert cefr_of("B2.1") == "B2"
    assert next_cefr_level("B1.1") == "B2"
    assert next_cefr_level("B1.2") == "B2"
    assert next_cefr_level("C2.2") == "C2"


# --- tendances ------------------------------------------------------------------------------


def test_trend() -> None:
    assert trend(12, []) == "flat"
    assert trend(13, [12, 12]) == "up"
    assert trend(11, [12, 12]) == "down"
    assert trend(12.5, [12, 12]) == "flat"
    assert trend(12.9, [12.0], threshold=1.0) == "flat"


def test_skill_trends_and_history_means() -> None:
    history = [grades(grammar=10), grades(grammar=11)]
    current = grades(grammar=12, fluency=10)
    trends = skill_trends(current, history)
    assert trends["grammar"] == "up"  # 12 contre 10,5
    assert trends["fluency"] == "down"  # 10 contre 12
    assert trends["listening"] == "flat"
    assert history_means(history)["grammar"] == 10.5
    assert history_means([]) == {}


# --- déblocage de l'examen de passage --------------------------------------------------------


def test_exam_unlock_needs_five_sessions_average_14_and_skills() -> None:
    ok = exam_unlock([14, 14, 15, 13, 14], path_skills_validated=True)
    assert ok.unlocked
    assert ok.recent_average == 14.0
    assert all(c.met for c in ok.conditions)

    not_validated = exam_unlock([14, 14, 15, 13, 14], path_skills_validated=False)
    assert not not_validated.unlocked
    assert [c.met for c in not_validated.conditions] == [True, False]

    too_few = exam_unlock([18, 18, 18, 18], path_skills_validated=True)
    assert not too_few.unlocked
    assert too_few.sessions_considered == 4


def test_exam_unlock_only_last_five_count() -> None:
    # Un vieux 4/20 ne compte plus.
    assert exam_unlock([4, 14, 14, 14, 14, 14], True).unlocked
    # Un mauvais appel récent fait passer sous 14.
    result = exam_unlock([16, 14, 14, 14, 14, 13.5], True)
    assert result.recent_average == 13.9
    assert not result.unlocked
    assert "13,9/20" in result.conditions[0].label


def test_exam_unlock_with_no_session() -> None:
    result = exam_unlock([], True)
    assert not result.unlocked
    assert result.recent_average is None


def test_build_next_exam() -> None:
    nxt = build_next_exam("B1.2", [15] * 5, True)
    assert nxt.target_level == "B2"
    assert nxt.unlocked
    assert len(nxt.conditions) == 2


# --- réussite d'un examen ------------------------------------------------------------------


def test_exam_just_passed() -> None:
    assert weighted_average(grades()) == 12.0
    assert exam_passed(grades())  # moyenne pile 12
    assert exam_passed(grades(pronunciation=8, grammar=14))  # une compétence pile à 8


def test_exam_just_failed_on_average() -> None:
    # 11,9 de moyenne : 0,1 × 11 = −0,1
    failed = grades(pronunciation=11)
    assert weighted_average(failed) == 11.9
    assert not exam_passed(failed)


def test_exam_failed_on_one_skill_below_8_despite_good_average() -> None:
    g = grades(grammar=16, fluency=16, listening=16, pronunciation=7.5)
    assert weighted_average(g) >= 12
    assert not exam_passed(g)


def test_float_sums_do_not_miss_the_threshold() -> None:
    # Combinaison dont la somme flottante brute vaut 11,999999… sans arrondi.
    g = {
        "grammar": 11.5,
        "fluency": 12.5,
        "listening": 12,
        "vocabulary": 12,
        "interaction": 12,
        "pronunciation": 12,
    }
    assert weighted_average(g) == 12.0
    assert exam_passed(g)
