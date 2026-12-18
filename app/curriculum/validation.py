"""Chargement et validation des données du programme.

`load_curriculum()` lit `data/curriculum/*.json` (dans l'ordre des sous-niveaux), vérifie
tout avec `validate()` et lève `CurriculumError` s'il y a le moindre problème.

Règles vérifiées :
- identifiants uniques (unités, jeux de rôle, missions) ;
- prérequis existants, placés avant l'unité dans le programme, donc sans cycle (le cycle
  est aussi cherché explicitement) ;
- un fichier par sous-niveau, de A1.1 à B2.2, sans trou ; 4 unités puis 1 projet par fichier ;
- au moins 3 jeux de rôle par unité, exactement 3 scènes par projet ;
- 20 à 40 mots par unité, dont 8 à 12 mots essentiels, chacun avec un exemple ;
- vocabulaire visé d'un jeu de rôle pris dans l'unité ou dans ses prérequis directs ;
- voix connue ; voix d'un pays (es-MX, es-CO…) seulement pour un personnage originaire de
  ce pays (origine lue dans l'accent, sinon pays de la scène) ;
- voseo seulement à partir de A2.2 : ni personnage marqué `voseo`, ni forme de voseo (vos,
  sos, tenés, querés, mirá…) dans les textes en espagnol avant ce sous-niveau ;
- scénarios existants repris par un identifiant connu ;
- aucune forme d'Espagne dans les textes en espagnol (via app/corrector/spain.py).
"""

import json
import re
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from app.corrector.filters import normalize
from app.corrector.spain import spain_family
from app.curriculum.models import Curriculum, Roleplay, SubLevelFile, Unit
from app.db.catalog import SCENARIOS

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "curriculum"

# Sous-niveaux couverts par les données, dans l'ordre (C1 n'est qu'une ébauche dans
# docs/PROGRAMME.md).
SUB_LEVELS: tuple[str, ...] = ("A1.1", "A1.2", "A2.1", "A2.2", "B1.1", "B1.2", "B2.1", "B2.2")
UNITS_PER_SUB_LEVEL = 4
SCENES_PER_PROJECT = 3
VOCAB_MIN, VOCAB_MAX = 20, 40
CORE_MIN, CORE_MAX = 8, 12
VOSEO_FROM = "A2.2"

# Voix déclarées par GET /api/voices (app/api/routes/settings.py, liste provisoire de T05).
# Recopiées ici pour ne pas importer la couche API.
KNOWN_VOICES: frozenset[str] = frozenset(
    {
        "es-MX-female-1",
        "es-MX-male-1",
        "es-CO-female-1",
        "es-CO-male-1",
        "es-AR-female-1",
        "es-CL-female-1",
        "es-PE-female-1",
        "es-PE-male-1",
        "es-LA-neutral-1",
    }
)

# Pays des voix nationales (champ `country` des jeux de rôle, en français). es-LA-neutral-1
# sert partout. Les Uruguayens partagent la voix rioplatense.
VOICE_COUNTRIES: dict[str, frozenset[str]] = {
    "es-MX": frozenset({"Mexique"}),
    "es-CO": frozenset({"Colombie"}),
    "es-AR": frozenset({"Argentine", "Uruguay"}),
    "es-CL": frozenset({"Chili"}),
    "es-PE": frozenset({"Pérou"}),
}

# Origine d'un personnage, lue dans son accent (« caraqueño (Venezuela), vive en Bogotá »
# → Venezuela) : le premier mot-clé trouvé dans le texte l'emporte. « porteño » seul est
# ambigu (Buenos Aires ou Valparaíso) : il n'est pas dans la liste. Sans mot-clé reconnu,
# l'origine est le pays de la scène.
ORIGIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Mexique": (
        "chilango", "tapatío", "oaxaqueño", "yucateco", "regiomontano", "mexicano", "méxico",
        "jalisco", "guadalajara", "monterrey", "mérida", "oaxaca",
    ),
    "Colombie": (
        "rolo", "paisa", "caleño", "costeño", "colombiano", "colombia", "bogotá", "medellín",
        "antioquia", "quindío", "cali", "barranquilla", "cartagena",
    ),
    "Argentine": (
        "cordobés", "rosarino", "mendocino", "argentino", "argentina", "buenos aires",
        "córdoba", "rosario", "mendoza",
    ),
    "Uruguay": ("montevideano", "uruguayo", "uruguay", "montevideo"),
    "Chili": ("chileno", "chile", "santiago", "valparaíso", "calama"),
    "Pérou": (
        "limeño", "arequipeño", "chalaco", "cusqueño", "peruano", "perú", "lima", "arequipa",
        "callao", "cusco",
    ),
    "Équateur": ("quiteño", "cuencano", "guayaquileño", "ecuatoriano", "ecuador", "quito"),
    "Venezuela": ("venezolano", "caraqueño", "venezuela", "caracas"),
    "Paraguay": ("paraguayo", "asunción"),
    "Bolivie": ("paceño", "boliviano", "la paz"),
    "Guatemala": ("chapín", "guatemalteco"),
    "Panama": ("panameño",),
    "Porto Rico": ("puertorriqueño", "san juan"),
    "Costa Rica": ("tico", "tica", "costarricense", "costa rica"),
}
_ORIGIN_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(rf"\b{re.escape(keyword)}\b"), country)
    for country, keywords in ORIGIN_KEYWORDS.items()
    for keyword in keywords
)


def character_origin(accent: str, scene_country: str) -> str:
    """Pays d'origine d'un personnage d'après son accent ; à défaut, le pays de la scène."""
    text = accent.lower()
    found = [
        (match.start(), country)
        for pattern, country in _ORIGIN_PATTERNS
        if (match := pattern.search(text))
    ]
    return min(found)[1] if found else scene_country


# Voseo : pronoms, présent et impératif. Le présent en -ís est déjà pris par la recherche des
# formes d'Espagne (même terminaison que vosotros). Comparaison sur le mot d'origine, accents
# compris (« tenés » est du voseo, « tenes » n'existe pas, « Tomás » est un prénom).
# Pas de « salí » ni de formes identiques à un prétérit de « yo » (« salí con amigos »).
VOSEO_WORDS: frozenset[str] = frozenset(
    {
        "vos", "sos",
        "tenés", "querés", "podés", "sabés", "hacés", "creés", "comés", "leés",
        "volvés", "entendés", "conocés", "parecés", "ponés", "debés", "bebés",
        "hablás", "pensás", "trabajás", "llamás", "buscás", "necesitás", "mirás", "tomás",
        "estudiás", "viajás", "preguntás", "contás", "jugás", "andás",
        "mirá", "vení", "decime", "contame", "fijate", "andá", "tomá", "escuchá", "esperá",
        "pasá", "sentate", "poné", "hacé", "tené", "decí", "dejame", "avisame",
        "llamame", "esperame", "mandame", "pedile", "preguntale", "acordate",
    }
)
# « bebés » (des bébés) et « tomás » (le prénom Tomás en début de phrase) sont aussi de
# l'espagnol commun : ils ne comptent comme voseo qu'avec « vos » dans le même texte.
_VOSEO_AMBIGUOUS: frozenset[str] = frozenset({"bebés", "tomás"})

# Formes correctes en Amérique latine que le lexique d'Espagne attraperait à tort. On les
# retire du texte avant la recherche (texte normalisé : minuscules, sans accents).
SPAIN_FALSE_POSITIVES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bvale la pena\b"),  # expression commune à tout l'espagnol
    # « piso » au sens d'étage ou de sol (correct partout) ; le sens « appartement » est
    # d'Espagne, il ne doit pas apparaître.
    re.compile(
        r"\b(?:primer|segundo|tercer|cuarto|quinto|sexto|septimo|octavo|noveno|decimo|ultimo"
        r"|que|cual|mismo|otro) piso\b"
    ),
    re.compile(r"\bpiso (?:\d+|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b"),
    re.compile(r"\b(?:en|del|al) piso\b"),
    re.compile(r"\bconductor(?:a|es|as)?\b"),  # chauffeur : correct partout
)
# Mots isolés pris à tort pour des verbes de « vosotros » (terminaison en -ís) ou pour une
# famille d'Espagne (forme normalisée).
SPAIN_ALLOWED_WORDS: frozenset[str] = frozenset({"paris", "anis", "lapiz", "cojin", "cojines"})


class CurriculumError(ValueError):
    """Données du programme invalides : `problems` liste tout ce qui ne va pas."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("programme invalide :\n- " + "\n- ".join(problems))


def file_name(sub_level: str) -> str:
    """« A1.1 » → « a1_1.json »."""
    return sub_level.lower().replace(".", "_") + ".json"


def read_files(data_dir: Path = DATA_DIR) -> tuple[Curriculum, list[str]]:
    """Lit les fichiers présents. Renvoie le programme et les problèmes de lecture."""
    problems: list[str] = []
    blocks: list[SubLevelFile] = []
    for sub_level in SUB_LEVELS:
        path = data_dir / file_name(sub_level)
        if not path.exists():
            problems.append(f"{path.name} : fichier manquant")
            continue
        try:
            blocks.append(SubLevelFile.model_validate(json.loads(path.read_text("utf-8"))))
        except (json.JSONDecodeError, ValidationError) as exc:
            problems.append(f"{path.name} : {exc}")
    return Curriculum(sub_levels=blocks), problems


def _spanish_texts(unit: Unit) -> Iterator[tuple[str, str]]:
    """(endroit, texte) pour chaque texte en espagnol de l'unité."""
    yield f"{unit.id}.title_es", unit.title_es
    yield f"{unit.id}.theme_es", unit.theme_es
    yield f"{unit.id}.structures_es", unit.structures_es
    for entry in unit.vocabulary:
        yield f"{unit.id}.vocabulary[{entry.es}]", entry.es
        if entry.example:
            yield f"{unit.id}.vocabulary[{entry.es}].example", entry.example
    for rp in [*unit.roleplays, unit.mission]:
        where = f"{unit.id}/{rp.id}"
        yield f"{where}.description_es", rp.character.description_es
        yield f"{where}.caracter_es", rp.character.caracter_es
        yield f"{where}.situation_es", rp.situation_es
        yield f"{where}.goal_es", rp.goal_es
        yield f"{where}.complications_es", rp.complications_es
        for word in rp.target_words:
            yield f"{where}.target_words", word
        for objective in getattr(rp, "objectives_es", []):
            yield f"{where}.objectives_es", objective


def spain_forms(text: str) -> list[str]:
    """Mots de `text` qui sont des formes d'Espagne (vosotros, coche, zumo, coger…)."""
    cleaned = normalize(text)
    for pattern in SPAIN_FALSE_POSITIVES:
        cleaned = pattern.sub(" ", cleaned)
    original_words = {normalize(w): w for w in re.findall(r"\w+", text)}
    found: list[str] = []
    for word in cleaned.split():
        if word in SPAIN_ALLOWED_WORDS:
            continue
        # spain_family repère les verbes de « vosotros » à leurs accents (-áis, -éis, -ís) :
        # on lui donne le mot d'origine, accents compris.
        if spain_family(original_words.get(word, word)) is not None and word not in found:
            found.append(word)
    return found


def voseo_forms(text: str) -> list[str]:
    """Formes de voseo de `text` (vos, sos, tenés, mirá…), dans l'ordre, sans doublon."""
    words = re.findall(r"\w+", text)
    has_vos = any(w.lower() == "vos" for w in words)
    found: list[str] = []
    for word in words:
        lowered = word.lower()
        if lowered in _VOSEO_AMBIGUOUS and not has_vos:
            continue
        if lowered in VOSEO_WORDS and lowered not in found:
            found.append(lowered)
    return found


def _check_roleplay(unit: Unit, rp: Roleplay, allowed_words: set[str]) -> list[str]:
    problems: list[str] = []
    where = f"{unit.id}/{rp.id}"
    if rp.character.voice not in KNOWN_VOICES:
        problems.append(f"{where} : voix inconnue {rp.character.voice!r}")
    countries = VOICE_COUNTRIES.get(rp.character.voice[:5])
    origin = character_origin(rp.character.accent, rp.country)
    if countries is not None and origin not in countries:
        problems.append(
            f"{where} : voix {rp.character.voice} pour un personnage de {origin} "
            "(es-LA-neutral-1 si le pays n'a pas de voix)"
        )
    if rp.character.voseo and SUB_LEVELS.index(unit.sub_level) < SUB_LEVELS.index(VOSEO_FROM):
        problems.append(f"{where} : voseo avant {VOSEO_FROM}")
    known_scenarios = {s.id for s in SCENARIOS}
    if rp.scenario_id is not None and rp.scenario_id not in known_scenarios:
        problems.append(f"{where} : scénario inconnu {rp.scenario_id!r}")
    for word in rp.target_words:
        if word not in allowed_words:
            problems.append(
                f"{where} : mot visé {word!r} absent de l'unité et de ses prérequis directs"
            )
    return problems


def _find_cycle(curriculum: Curriculum) -> list[str] | None:
    """Un cycle de prérequis (liste d'ids), ou None."""
    state: dict[str, int] = {}  # 1 = en cours de visite, 2 = fini

    def visit(unit_id: str, path: list[str]) -> list[str] | None:
        state[unit_id] = 1
        for prereq in curriculum.by_id[unit_id].prerequisites:
            if prereq not in curriculum.by_id:
                continue
            if state.get(prereq) == 1:
                return [*path, unit_id, prereq]
            if state.get(prereq) is None:
                cycle = visit(prereq, [*path, unit_id])
                if cycle:
                    return cycle
        state[unit_id] = 2
        return None

    for unit in curriculum.units:
        if unit.id not in state:
            cycle = visit(unit.id, [])
            if cycle:
                return cycle
    return None


def validate(curriculum: Curriculum, *, partial: bool = False) -> list[str]:
    """Liste de tous les problèmes du programme (vide si tout va bien).

    `partial` : programme en cours d'écriture ; les prérequis vers des unités absentes sont
    tolérés (ils sont dans des fichiers pas encore écrits).
    """
    problems: list[str] = []

    present = [block.sub_level for block in curriculum.sub_levels]
    if present != [s for s in SUB_LEVELS if s in present]:
        problems.append(f"sous-niveaux dans le désordre : {present}")

    # Identifiants uniques.
    seen_units: set[str] = set()
    seen_codes: set[str] = set()
    seen_roleplays: set[str] = set()
    for unit in curriculum.units:
        if unit.id in seen_units:
            problems.append(f"{unit.id} : identifiant d'unité en double")
        seen_units.add(unit.id)
        if unit.code in seen_codes:
            problems.append(f"{unit.id} : code {unit.code} en double")
        seen_codes.add(unit.code)
        for rp in [*unit.roleplays, unit.mission]:
            if rp.id in seen_roleplays:
                problems.append(f"{unit.id}/{rp.id} : identifiant de jeu de rôle en double")
            seen_roleplays.add(rp.id)
    # Un id de jeu de rôle égal à un id d'unité, que l'unité vienne avant ou après.
    for rp_id in sorted(seen_roleplays & seen_units):
        problems.append(f"{rp_id} : identifiant de jeu de rôle égal à un identifiant d'unité")

    # Forme de chaque sous-niveau.
    for block in curriculum.sub_levels:
        kinds = [unit.kind for unit in block.units]
        expected = ["unit"] * UNITS_PER_SUB_LEVEL + ["project"]
        if kinds != expected:
            problems.append(f"{block.sub_level} : attendu 4 unités puis 1 projet, trouvé {kinds}")
        for unit in block.units:
            if unit.sub_level != block.sub_level:
                problems.append(f"{unit.id} : sous-niveau {unit.sub_level} dans {block.sub_level}")
        project = block.units[-1]
        if project.kind == "project":
            missing = {u.id for u in block.units if u.kind == "unit"} - set(project.prerequisites)
            if missing:
                problems.append(f"{project.id} : le projet n'assemble pas {sorted(missing)}")

    # Prérequis : existants et placés avant (donc pas de cycle).
    for unit in curriculum.units:
        for prereq in unit.prerequisites:
            if prereq not in curriculum.by_id:
                if not partial:
                    problems.append(f"{unit.id} : prérequis inconnu {prereq!r}")
            elif curriculum.order[prereq] >= curriculum.order[unit.id]:
                problems.append(f"{unit.id} : prérequis {prereq} placé après l'unité")
    cycle = _find_cycle(curriculum)
    if cycle:
        problems.append("cycle de prérequis : " + " → ".join(cycle))

    # Contenu de chaque unité.
    for unit in curriculum.units:
        if unit.kind == "unit":
            if not VOCAB_MIN <= len(unit.vocabulary) <= VOCAB_MAX:
                problems.append(
                    f"{unit.id} : {len(unit.vocabulary)} mots (attendu {VOCAB_MIN} à {VOCAB_MAX})"
                )
            if not CORE_MIN <= len(unit.core_vocabulary) <= CORE_MAX:
                problems.append(
                    f"{unit.id} : {len(unit.core_vocabulary)} mots essentiels "
                    f"(attendu {CORE_MIN} à {CORE_MAX})"
                )
        elif len(unit.roleplays) != SCENES_PER_PROJECT:
            problems.append(f"{unit.id} : un projet a exactement {SCENES_PER_PROJECT} scènes")
        words = [entry.es for entry in unit.vocabulary]
        if len(set(words)) != len(words):
            problems.append(f"{unit.id} : mot en double dans le vocabulaire")
        for entry in unit.core_vocabulary:
            if not entry.example:
                problems.append(f"{unit.id} : le mot essentiel {entry.es!r} n'a pas d'exemple")

        allowed = set(words)
        for prereq in unit.prerequisites:
            if prereq in curriculum.by_id:
                allowed.update(entry.es for entry in curriculum.by_id[prereq].vocabulary)
        for rp in [*unit.roleplays, unit.mission]:
            problems.extend(_check_roleplay(unit, rp, allowed))

        before_voseo = SUB_LEVELS.index(unit.sub_level) < SUB_LEVELS.index(VOSEO_FROM)
        for where, text in _spanish_texts(unit):
            forms = spain_forms(text)
            if forms:
                problems.append(f"{where} : forme d'Espagne {forms} dans « {text} »")
            vos = voseo_forms(text) if before_voseo else []
            if vos:
                problems.append(f"{where} : voseo avant {VOSEO_FROM} {vos} dans « {text} »")

    return problems


@lru_cache(maxsize=4)
def load_curriculum(data_dir: Path = DATA_DIR) -> Curriculum:
    """Programme validé (mis en cache). Lève CurriculumError au moindre problème."""
    curriculum, problems = read_files(data_dir)
    problems += validate(curriculum)
    if problems:
        raise CurriculumError(problems)
    return curriculum


def main(argv: list[str] | None = None) -> int:
    """`python -m app.curriculum.validation [--partial]` : affiche les problèmes."""
    import sys

    args = sys.argv[1:] if argv is None else argv
    partial = "--partial" in args
    curriculum, problems = read_files()
    if partial:
        problems = [p for p in problems if not p.endswith("fichier manquant")]
    problems += validate(curriculum, partial=partial)
    for problem in problems:
        print(f"- {problem}")
    units = len(curriculum.units)
    print(f"{units} unités lues, {len(problems)} problème(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
