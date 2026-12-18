"""Tests des indicateurs calculés en code (metrics.py)."""

import pytest

from app.grading.metrics import (
    MIN_WORDS,
    TimedLine,
    WordTiming,
    compute_metrics,
    count_long_pauses,
    detect_tenses,
    is_french_word,
    is_repeat_request,
    mattr,
    tokenize,
)
from app.shared.types import ErrorCategory, ErrorItem


def err(i: int, category: str, severity: int = 2, turn: int = 1) -> ErrorItem:
    return ErrorItem(
        id=f"e{i}",
        original="x",
        correction="y",
        explanation_fr="z",
        category=ErrorCategory(category),
        severity=severity,
        turn_index=turn,
    )


def teacher(text: str, start: float | None = None, end: float | None = None) -> TimedLine:
    return TimedLine(speaker="teacher", text=text, start=start, end=end)


def user(text: str, start: float | None = None, end: float | None = None, **kw) -> TimedLine:
    return TimedLine(speaker="user", text=text, start=start, end=end, **kw)


# --- outils ---------------------------------------------------------------------------------


def test_tokenize_letters_only_lowercase() -> None:
    assert tokenize("¡Hola! Tengo 25 años, ¿y tú?") == ["hola", "tengo", "años", "y", "tú"]
    assert tokenize("c'est") == ["c", "est"]
    assert tokenize("") == []


def test_mattr_short_text_is_plain_ttr() -> None:
    assert mattr([]) == 0.0
    assert mattr(["a", "b", "a", "b"]) == 0.5
    assert mattr(["a"] * 10) == 0.1


def test_mattr_sliding_window() -> None:
    # Fenêtre de 2 sur a b a a : fenêtres (a,b)=1, (b,a)=1, (a,a)=0,5 → moyenne 0,833
    assert mattr(["a", "b", "a", "a"], window=2) == pytest.approx(0.833, abs=1e-3)
    # Texte varié long : proche de 1 ; texte répétitif : bas.
    varied = [f"w{i}" for i in range(120)]
    assert mattr(varied) == 1.0
    repetitive = ["yo", "soy", "muy", "bien"] * 30
    assert mattr(repetitive) == pytest.approx(4 / 50)


# --- temps verbaux --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Ayer fui al cine y comí palomitas", {"preterito_indefinido"}),
        ("Cuando era niño vivía en Lyon y jugaba mucho", {"preterito_imperfecto"}),
        ("He visto la película dos veces", {"preterito_perfecto"}),
        ("Mañana voy a trabajar", {"futuro_proximo"}),
        ("El año que viene viajaré a Perú", {"futuro"}),
        ("Me gustaría viajar, sería genial", {"condicional"}),
        ("Quiero que vengas a mi casa", {"subjuntivo_presente"}),
        ("Si tuviera plata compraría un carro", {"subjuntivo_imperfecto", "condicional"}),
        ("Estoy aprendiendo español", {"progresivo", "presente"}),
        ("Cuando llegué ya había terminado", {"pluscuamperfecto", "preterito_indefinido"}),
    ],
)
def test_detect_tenses_finds(text: str, expected: set[str]) -> None:
    assert expected <= detect_tenses(text)


@pytest.mark.parametrize(
    ("text", "absent"),
    [
        ("La librería está cerca", "condicional"),
        ("Todavía tengo muchos días libres", "preterito_imperfecto"),
        ("Mi hermano compara precios para su casa", "subjuntivo_imperfecto"),
        ("Está aquí, así es", "preterito_indefinido"),
        ("Queremos ir a la playa", "futuro"),
        ("Antes quería ser médico", "condicional"),
        ("Es triste pero existe", "preterito_indefinido"),
    ],
)
def test_detect_tenses_avoids_known_false_positives(text: str, absent: str) -> None:
    assert absent not in detect_tenses(text)


def test_quería_is_imperfect() -> None:
    assert "preterito_imperfecto" in detect_tenses("Antes quería ser médico")


# --- français, aides, pauses ----------------------------------------------------------------


def test_french_words() -> None:
    assert is_french_word("je")
    assert is_french_word("très")
    assert is_french_word("ça")
    for spanish in ["la", "les", "un", "tu", "que", "mes", "son", "no", "como"]:
        assert not is_french_word(spanish), spanish


def test_long_pauses_between_and_within_turns() -> None:
    lines = [
        teacher("¿Qué hiciste ayer?", 0.0, 2.0),
        user("Ayer... fui al cine", 6.0, 9.0),  # 4 s de silence avant la réponse
        teacher("¿Y qué viste?", 9.5, 11.0),
        user(
            "Una película",
            12.0,
            17.0,
            words=[
                WordTiming(word="Una", start=12.0, end=12.3),
                WordTiming(word="película", start=16.5, end=17.0),  # 4,2 s au milieu
            ],
        ),
    ]
    assert count_long_pauses(lines) == 2
    assert count_long_pauses(lines, threshold=5) == 0
    assert count_long_pauses([teacher("Hola"), user("Hola")]) is None


# --- compute_metrics ------------------------------------------------------------------------


def sample_lines() -> list[TimedLine]:
    return [
        teacher("¿Qué hiciste el fin de semana?", 0.0, 2.0),
        user(
            "El sábado fui a la playa con mis amigos y comimos pescado.",
            3.0,
            9.0,
            confidence=0.9,
        ),
        teacher("¡Qué chévere! ¿Y el domingo?", 9.5, 11.0),
        user(
            "El domingo, euh, je suis resté... ¿cómo se dice? Me quedé en casa.",
            15.0,
            21.0,
            confidence=0.7,
        ),
    ]


def test_compute_metrics_full() -> None:
    lines = sample_lines()
    errors = [
        err(1, "uso_frances", turn=3),
        err(2, "articulos", turn=1),
        err(3, "variante_espana", severity=1, turn=1),
    ]
    m = compute_metrics(lines, errors, help_requests=1)
    user_tokens = tokenize(lines[1].text) + tokenize(lines[3].text)
    assert m.palabras_usuario == len(user_tokens) == 25
    # 25 mots en 12 s de parole → 125 mots/min
    assert m.palabras_por_minuto == 125.0
    assert m.longitud_media_enunciado == 12.5
    # variante_espana exclue : 2 erreurs sur 25 mots → 8 pour 100
    assert m.errores_por_100_palabras == {"articulos": 4.0, "uso_frances": 4.0, "total": 8.0}
    assert "variante_espana" not in m.errores_por_100_palabras
    assert "preterito_indefinido" in m.tiempos_verbales_usados
    assert m.pausas_largas == 1  # 4 s avant la 2e réponse
    # « euh je suis » : 3 mots français sur 25 (« resté » ne l'est pas : « é » existe en espagnol)
    assert m.porcentaje_frances == 12.0
    assert m.ayudas_pedidas == 2  # bouton + « ¿cómo se dice? »
    # confiance pondérée par le nombre de mots : (0,9 × 12 + 0,7 × 13) / 25
    assert m.confianza_media_whisper == pytest.approx((0.9 * 12 + 0.7 * 13) / 25, abs=1e-3)
    assert m.aciertos_comprension is None
    assert m.datos_insuficientes is True  # 25 < 40


def test_compute_metrics_without_timestamps_or_confidence() -> None:
    lines = [teacher("Hola"), user("Hola, me llamo Ana y vivo en Lima.")]
    m = compute_metrics(lines, [])
    assert m.palabras_por_minuto is None
    assert m.pausas_largas is None
    assert m.confianza_media_whisper is None


def test_compute_metrics_no_errors_gives_zero_total() -> None:
    m = compute_metrics(sample_lines(), [])
    assert m.errores_por_100_palabras == {"total": 0.0}


def test_compute_metrics_only_spain_variant_is_not_counted() -> None:
    m = compute_metrics(sample_lines(), [err(1, "variante_espana", severity=1)])
    assert m.errores_por_100_palabras == {"total": 0.0}


def test_compute_metrics_empty_session() -> None:
    m = compute_metrics([teacher("¿Hola? ¿Me escuchas?")], [])
    assert m.palabras_usuario == 0
    assert m.palabras_por_minuto is None
    assert m.longitud_media_enunciado == 0.0
    assert m.diversidad_lexica == 0.0
    assert m.errores_por_100_palabras == {}
    assert m.porcentaje_frances == 0.0
    assert m.datos_insuficientes


def test_min_words_threshold() -> None:
    words_39 = " ".join(["palabra"] * (MIN_WORDS - 1))
    assert compute_metrics([user(words_39)], []).datos_insuficientes
    words_40 = " ".join(["palabra"] * MIN_WORDS)
    assert not compute_metrics([user(words_40)], []).datos_insuficientes


def test_repetition_requests_and_comprehension() -> None:
    lines = [user("Perdón, no entiendo. ¿Puedes repetir más despacio?"), user("Ah, vale.")]
    m = compute_metrics(lines, [], comprehension_hits=(2, 3))
    assert m.repeticiones_pedidas == 1
    assert m.ayudas_pedidas == 0
    assert m.aciertos_comprension == "2/3"


@pytest.mark.parametrize(
    "text",
    [
        "No entiendo.",
        "¿Perdón?",
        "¿Cómo?",
        "Repite, por favor.",
        "¿Puedes repetir?",
        "¿El fin de semana? Eh... perdón, ¿puedes repetir más despacio?",
        "Sí, claro, pero ¿puedes hablar más despacio? Es que hoy estoy un poco cansado.",
        "Perdón? No te oí bien, estaba en la cocina con los niños.",  # Whisper sans « ¿ »
    ],
)
def test_repeat_requests_are_short_turns_or_questions(text: str) -> None:
    assert is_repeat_request(text)


@pytest.mark.parametrize(
    "text",
    [
        "No entiendo por qué la gente conduce tan rápido en esta ciudad.",
        "Me gusta mucho la historia, porque la historia se repite siempre, ¿sabes?",
        "En el pueblo mi padre siempre conduce más despacio que mi madre.",
        "Mi hermano repitió el examen el año pasado y lo aprobó.",
        "Las repeticiones son aburridas.",
    ],
)
def test_long_statements_are_not_repeat_requests(text: str) -> None:
    assert not is_repeat_request(text)


def test_help_turn_indices_are_transcript_indices() -> None:
    lines = [
        TimedLine(speaker="teacher", text="¿Qué compraste?"),
        user("Compré frutas y... ¿cómo se dice légumes?"),
        TimedLine(speaker="teacher", text="Verduras."),
        user("Verduras, sí."),
    ]
    m = compute_metrics(lines, [], help_requests=1)
    assert m.turnos_ayuda == [1]
    assert m.ayudas_pedidas == 2  # bouton + texte
    assert "turnos_ayuda" not in m.to_prompt_json()  # le prompt ne change pas


def test_confidence_from_word_probabilities() -> None:
    line = user(
        "hola amigo",
        words=[
            WordTiming(word="hola", start=0, end=0.4, probability=0.8),
            WordTiming(word="amigo", start=0.5, end=1.0, probability=0.6),
        ],
    )
    assert compute_metrics([line], []).confianza_media_whisper == 0.7


def test_metrics_json_has_prompt_keys() -> None:
    data = compute_metrics(sample_lines(), []).model_dump()
    for key in [
        "palabras_usuario",
        "palabras_por_minuto",
        "longitud_media_enunciado",
        "diversidad_lexica",
        "errores_por_100_palabras",
        "tiempos_verbales_usados",
        "pausas_largas",
        "porcentaje_frances",
        "aciertos_comprension",
        "confianza_media_whisper",
        "ayudas_pedidas",
    ]:
        assert key in data


def test_spanish_only_sentence_has_no_french() -> None:
    # Relecture T04 : « bien », « sur », « des » étaient comptés comme du français.
    text = (
        "Muy bien, gracias. Está bien, vivo en el sur de Lima y no quiero que me des "
        "nada, solo une las piezas sin ton ni son. ¡Bah! Mi pingüino tiene vergüenza."
    )
    m = compute_metrics([user(text)], [])
    assert m.porcentaje_frances == 0.0
    for word in tokenize(text):
        assert not is_french_word(word), word


def test_french_phrase_is_still_detected() -> None:
    m = compute_metrics([user("Estoy bien, mais je ne sais pas comment on dit ça.")], [])
    # mais je ne sais pas comment on dit ça : 9 mots français sur 11
    assert m.porcentaje_frances == pytest.approx(81.8)
