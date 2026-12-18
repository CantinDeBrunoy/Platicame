"""Tests du garde-fou des formes d'Espagne (reclassement en variante_espana)."""

import pytest

from app.corrector.spain import is_spain_word, reclassify_spain_form
from app.shared.types import CorrectorError, ErrorCategory


def err(original: str, correction: str, category: str = "galicismo", severity: int = 2):
    return CorrectorError(
        original=original, correction=correction, explanationFr="Calque du français.",
        category=category, severity=severity, beyondLevel=True,
    )


@pytest.mark.parametrize(
    "word",
    ["vosotros", "Vosotras", "os", "vuestro", "vais", "tenéis", "teneis", "vivís", "sois",
     "hicisteis", "ordenador", "coche", "zumo", "móvil", "movil", "piso", "Vale", "cogí",
     "coger", "cojo", "conduzco", "conducir", "aparqué", "aparcar", "majos", "gafas"],
)
def test_spain_words(word: str) -> None:
    assert is_spain_word(word)


@pytest.mark.parametrize(
    "word", ["seis", "dieciséis", "país", "pais", "ustedes", "carro", "tomé", "fui", "casa",
             "tienen", "crisis", "lunes", "aparecer"],
)
def test_not_spain_words(word: str) -> None:
    assert not is_spain_word(word)


@pytest.mark.parametrize(
    ("sentence", "original", "correction", "category"),
    [
        ("Ayer cogí el autobús.", "Ayer cogí", "Ayer tomé", "galicismo"),
        ("¿Vosotros vais a venir?", "Vosotros vais a venir", "Ustedes van a venir", "uso_frances"),
        ("Vale, pero tenéis que traer algo.", "tenéis", "tienen", "conjugacion"),
        ("Mi ordenador es muy viejo.", "Mi ordenador", "Mi computadora", "lexico_impreciso"),
        ("Esta mañana he ido al gimnasio.", "Esta mañana he ido", "Esta mañana fui",
         "preterito_perfecto"),
        ("Esta tarde he visto a Laura.", "he visto", "vi", "preterito_perfecto"),
        ("Hoy me ha contado que se casa.", "me ha contado", "me contó", "preterito_perfecto"),
        ("Hoy he comido muy bien.", "he comido", "comí", "preterito_perfecto"),
        # « vosotros » cohérent (sans « ustedes ») : forme d'Espagne correcte.
        ("Quiero que tengáis cuidado.", "tengáis", "tengan", "subjuntivo"),
        ("Os digo la verdad.", "Os digo", "Les digo", "pronombres"),
        ("Vale, nos vemos mañana.", "Vale", "Está bien", "otro"),
        ("Tengo que conducir mucho.", "conducir", "manejar", "lexico_impreciso"),
        ("Mi coche y mi zumo.", "coche y mi zumo", "carro y mi jugo", "otro"),
        ("¿Sois de aquí y vais a quedaros?", "Sois de aquí y vais", "Son de aquí y van",
         "conjugacion"),
        ("Vuestro coche es bonito.", "Vuestro coche", "Su carro", "otro"),
    ],
)
def test_spain_forms_are_reclassified(sentence, original, correction, category) -> None:
    fixed = reclassify_spain_form(err(original, correction, category, severity=3), sentence)
    assert fixed.category is ErrorCategory.VARIANTE_ESPANA
    assert fixed.severity == 1
    assert fixed.beyondLevel is False
    assert "forme d'Espagne" in fixed.explanationFr


def test_coger_note_mentions_vulgarity() -> None:
    fixed = reclassify_spain_form(err("cogí", "tomé"), "Ayer cogí el autobús.")
    assert "vulgaire" in fixed.explanationFr


@pytest.mark.parametrize(
    ("sentence", "original", "correction"),
    [
        # Autre chose est corrigé en même temps : vraie faute.
        ("Mi ordenador es roto.", "ordenador es roto", "computadora está rota"),
        # Faute de conjugaison sur un verbe d'Espagne : la correction garde le verbe.
        ("Yo conduzo mucho.", "conduzo", "conduzco"),
        # Passé composé avec un moment révolu : faute dans toutes les variantes.
        ("Ayer he visto una película.", "Ayer he visto", "Ayer vi"),
        ("En 2019 he viajado a Chile.", "he viajado", "viajé"),
        ("El sábado pasado hemos ido a un concierto.", "hemos ido", "fuimos"),
        ("Hace tres años he empezado a estudiar.", "he empezado", "empecé"),
        # La correction n'est pas l'indefinido du même verbe.
        ("Esta mañana he ido al gimnasio.", "he ido", "voy"),
        ("Hoy he comido mucho.", "he comido", "he cenado"),
        # Correction dans la même famille : accord ou conjugaison, vraie faute.
        ("Las clases vale mucho.", "vale", "valen"),
        # Mélange « ustedes » + forme de « vosotros » : vraie faute.
        ("Ustedes sois muy amables.", "sois", "son"),
        ("Ustedes sois muy amables.", "Ustedes sois", "Ustedes son"),
        ("A ustedes os gusta el cine.", "os", "les"),
        ("Ustedes quieren que tengáis cuidado.", "tengáis", "tengan"),
        # Remplaçant qui n'est pas un équivalent latino-américain.
        ("Mi coche es rojo.", "coche", "casa"),
        # Mot en -n qui n'est pas la forme de « ustedes » attendue.
        ("¿Vais al parque?", "vais", "jardín"),
        ("Os doy pan.", "Os doy", "Pan doy"),
        ("Vosotros tenéis razón.", "Vosotros tenéis", "Razón tienen"),
        ("¿Vosotros vais?", "vais", "son"),
        # Deux formes d'Espagne, un seul remplaçant valide : alignement mot à mot.
        ("Mi coche y mi zumo.", "coche y mi zumo", "carro y mi leche"),
        ("Os sois amables.", "Os sois", "Son"),
        ("Coged mi coche.", "Coged mi coche", "Agarren mi casa"),
        # Vraies fautes sans forme d'Espagne.
        ("Hoy soy muy nervioso.", "soy muy nervioso", "estoy muy nervioso"),
        ("Tengo seis hermanos.", "seis hermanos", "seis hermanas"),
    ],
)
def test_real_errors_are_kept(sentence, original, correction) -> None:
    error = err(original, correction, "otro")
    assert reclassify_spain_form(error, sentence) == error


def test_existing_variante_gets_severity_one() -> None:
    fixed = reclassify_spain_form(err("coche", "carro", "variante_espana", 3), "Mi coche.")
    assert fixed.severity == 1
    assert fixed.explanationFr == "Calque du français."  # explication du LLM gardée


@pytest.mark.parametrize(
    ("sentence", "original", "correction"),
    [
        ("¿Vosotros vais a la playa?", "vais", "van"),
        ("Vosotros tenéis razón.", "tenéis", "tienen"),
        ("Vosotros sois amables.", "sois", "son"),
        ("Vosotros habláis muy rápido.", "habláis", "hablan"),
        ("Vosotros vivís cerca.", "vivís", "viven"),
        ("Vosotros comisteis mucho.", "comisteis", "comieron"),
        ("Vosotros pensáis lo mismo.", "pensáis", "piensan"),  # diphtongue hors table
        ("Vosotros podéis venir.", "podéis", "pueden"),
        ("Vosotros decís la verdad.", "decís", "dicen"),
        ("Vosotros habéis llegado tarde.", "habéis", "han"),
        ("Vosotros fuisteis al cine.", "fuisteis", "fueron"),
        ("Vosotros vendréis mañana.", "vendréis", "vendrán"),
    ],
)
def test_vosotros_verb_matches_its_own_third_plural(sentence, original, correction) -> None:
    fixed = reclassify_spain_form(err(original, correction, "conjugacion"), sentence)
    assert fixed.category == ErrorCategory.VARIANTE_ESPANA


@pytest.mark.parametrize(
    ("sentence", "original", "correction"),
    [
        # Même initiale, mais pas le même verbe.
        ("¿Vosotros vais a venir?", "vais", "vienen"),
        ("Vosotros habláis mucho.", "habláis", "comen"),
        ("Vosotros tenéis hambre.", "tenéis", "tomen"),
        ("Vosotros sois altos.", "sois", "salen"),
        # Bon verbe mais forme ou temps qui ne correspond pas.
        ("Vosotros tenéis frío.", "tenéis", "tengan"),
        ("Vosotros vais al cine.", "vais", "iban"),
        ("Vosotros habláis español.", "habláis", "hablaron"),
        ("Vosotros vivís aquí.", "vivís", "vivan"),
    ],
)
def test_vosotros_verb_with_another_verb_is_a_real_error(sentence, original, correction) -> None:
    error = err(original, correction, "conjugacion")
    assert reclassify_spain_form(error, sentence) == error


@pytest.mark.parametrize(
    ("sentence", "original", "correction"),
    [
        ("Mi coche es rojo.", "coche", "el carro"),
        ("Tengo un coche.", "un coche", "un carro"),
        ("Vale, nos vemos.", "Vale", "Está bien"),
        ("Mi coche.", "coche", "carro carro"),
    ],
)
def test_added_articles_and_multiword_replacements_are_tolerated(
    sentence, original, correction
) -> None:
    fixed = reclassify_spain_form(err(original, correction, "otro"), sentence)
    assert fixed.category == ErrorCategory.VARIANTE_ESPANA


@pytest.mark.parametrize(
    ("sentence", "original", "correction"),
    [
        # Mots ajoutés qui ne servent à aucun appariement : autre correction.
        ("Ayer mi coche.", "coche", "carro y fue"),
        ("Mi coche.", "coche", "carro roto"),
        ("Mi zumo.", "zumo", "jugo de naranja"),
        ("Vosotros vais.", "vais", "van rápido"),
    ],
)
def test_extra_added_words_keep_the_error(sentence, original, correction) -> None:
    error = err(original, correction, "otro")
    assert reclassify_spain_form(error, sentence) == error
