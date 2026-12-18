"""Garde-fou des formes d'Espagne : une forme correcte en Espagne n'est jamais une faute.

Le LLM présente parfois une forme d'Espagne comme une vraie faute (« cogí » → galicismo,
« vosotros » → uso_frances, « esta mañana he ido » → preterito_perfecto). Ce module repère,
par lexique, les erreurs dont le SEUL changement porte sur une forme d'Espagne, et les
reclasse en `variante_espana`, gravité 1 (simple note, sans effet sur la note de l'élève).

Prudence : on ne reclasse que si tous les mots changés de `original` sont des formes
d'Espagne ET que la correction les remplace par leur équivalent d'Amérique latine (coche →
carro). Restent de vraies fautes : une correction qui touche aussi autre chose (« ordenador es
roto » → « computadora está rota »), une correction dans la même famille (« vale » → « valen »,
accord), et pour « vosotros », un mélange avec « ustedes » dans la phrase (« ustedes sois »).
Pour le passé composé, on ne reclasse que si la correction est l'indefinido du même verbe ET
que la phrase ne contient aucun repère d'un moment révolu (« ayer he visto » reste une faute
dans toutes les variantes).
"""

import difflib
import re

from app.corrector.filters import normalize, strip_accents
from app.shared.types import CorrectorError, ErrorCategory

# Familles de formes d'Espagne (forme normalisée : minuscules, sans accents) : motif de la
# forme d'Espagne, et motif de ses remplaçants d'Amérique latine.
SPAIN_FAMILIES: dict[str, tuple[re.Pattern[str], re.Pattern[str]]] = {
    name: (re.compile(rf"^(?:{spain})$"), re.compile(rf"^(?:{latam})$"))
    for name, spain, latam in [
        ("ordenador", r"ordenador(?:es)?", r"computador\w*"),
        ("coche", r"coches?", r"carros?|autos?|automovil(?:es)?"),
        ("zumo", r"zumos?", r"jugos?"),
        ("movil", r"movil(?:es)?", r"celular(?:es)?"),
        ("piso", r"pisos?", r"departamentos?|apartamentos?|depas?"),
        ("vale", r"vale", r"esta|bien|bueno|ok|okey|dale|acuerdo|claro|sale|listo|perfecto"),
        ("gafas", r"gafas", r"lentes|anteojos"),
        ("patata", r"patatas?", r"papas?"),
        ("billete", r"billetes?", r"boletos?|pasajes?"),
        ("majo", r"maj[oa]s?", r"simpatic\w*|amables?|buena|onda|chid\w*|cheve\w*|agradables?"),
        ("guay", r"guay", r"chid\w*|padre|padrisim\w*|cheve\w*|bacan\w*|genial\w*|buenisim\w*"),
        ("chaval", r"chaval(?:es|a|as)?", r"chic[oa]s?|muchach\w*|chamac\w*|pib\w*|chav[oa]s?"),
        ("coger", r"co[gj][eioa]\w*", r"tom\w*|agarr\w*"),
        ("conducir", r"condu[cjz]\w*", r"manej\w*"),
        ("aparcar", r"apar(?:c|qu)\w*", r"estacion\w*|parque\w*"),
        ("enfadar", r"enfad\w*", r"enoj\w*"),
        ("molar", r"mol(?:a|an|o)", r"gust\w*|encant\w*"),
    ]
}
# « vosotros » : pronoms et possessifs (les verbes sont reconnus par leur terminaison).
VOSOTROS_WORDS_RE = re.compile(r"^(?:vosotr[oa]s|os|vuestr[oa]s?|sois)$")
# Remplaçants de « vosotros », selon le mot remplacé (forme normalisée sauf pour les verbes).
VOSOTROS_PRONOUN_RE = re.compile(r"^vosotr[oa]s$")
USTEDES_FOR_PRONOUN = frozenset({"ustedes"})
USTEDES_FOR_OS = frozenset({"les", "los", "las", "se"})
POSSESSIVE_RE = re.compile(r"^vuestr[oa]s?$")
USTEDES_FOR_POSSESSIVE = frozenset({"su", "sus", "suyo", "suya", "suyos", "suyas", "ustedes"})
VOSOTROS = "vosotros"
# Mots grammaticaux sans contenu qu'une correction peut ajouter autour d'une forme d'Espagne
# (« coche » → « el carro »).
ARTICLES: frozenset[str] = frozenset({"el", "la", "los", "las", "un", "una", "unos", "unas"})

# Verbes irréguliers fréquents : forme de « vosotros » → 3e personne du pluriel du MÊME verbe
# (formes normalisées, sans accents). Présent, subjonctif présent, imparfait, indefinido,
# futur et conditionnel. Pour un verbe de cette table, seules ces formes sont acceptées.
_IRREGULAR_PAIRS: dict[str, str] = {
    # ir
    "vais": "van", "vayais": "vayan", "ibais": "iban", "fuisteis": "fueron",
    "ireis": "iran", "iriais": "irian",
    # ser
    "sois": "son", "seais": "sean", "erais": "eran", "sereis": "seran", "seriais": "serian",
    # estar
    "estais": "estan", "esteis": "esten", "estabais": "estaban", "estuvisteis": "estuvieron",
    "estareis": "estaran", "estariais": "estarian",
    # tener
    "teneis": "tienen", "tengais": "tengan", "teniais": "tenian", "tuvisteis": "tuvieron",
    "tendreis": "tendran", "tendriais": "tendrian",
    # haber
    "habeis": "han", "hayais": "hayan", "habiais": "habian", "hubisteis": "hubieron",
    "habreis": "habran", "habriais": "habrian",
    # hacer
    "haceis": "hacen", "hagais": "hagan", "haciais": "hacian", "hicisteis": "hicieron",
    "hareis": "haran", "hariais": "harian",
    # poder
    "podeis": "pueden", "podais": "puedan", "podiais": "podian", "pudisteis": "pudieron",
    "podreis": "podran", "podriais": "podrian",
    # querer
    "quereis": "quieren", "querais": "quieran", "queriais": "querian",
    "quisisteis": "quisieron", "querreis": "querran", "querriais": "querrian",
    # venir
    "venis": "vienen", "vengais": "vengan", "veniais": "venian", "vinisteis": "vinieron",
    "vendreis": "vendran", "vendriais": "vendrian",
    # decir
    "decis": "dicen", "digais": "digan", "deciais": "decian", "dijisteis": "dijeron",
    "direis": "diran", "diriais": "dirian",
    # saber
    "sabeis": "saben", "sepais": "sepan", "sabiais": "sabian", "supisteis": "supieron",
    "sabreis": "sabran", "sabriais": "sabrian",
    # poner
    "poneis": "ponen", "pongais": "pongan", "poniais": "ponian", "pusisteis": "pusieron",
    "pondreis": "pondran", "pondriais": "pondrian",
    # salir
    "salis": "salen", "salgais": "salgan", "saliais": "salian", "salisteis": "salieron",
    "saldreis": "saldran", "saldriais": "saldrian",
    # dar
    "dais": "dan", "deis": "den", "dabais": "daban", "disteis": "dieron",
    "dareis": "daran", "dariais": "darian",
    # ver
    "veis": "ven", "veais": "vean", "veiais": "veian", "visteis": "vieron",
    "vereis": "veran", "veriais": "verian",
}
# « fuisteis » est à la fois « ir » et « ser » : mêmes 3e personnes, une seule entrée suffit.

# Verbes réguliers : terminaison de « vosotros » (sans accents) → terminaison de la 3e
# personne du pluriel, à appliquer au radical. Du plus long au plus court : le premier qui
# convient gagne (« -asteis » avant « -eis »).
_REGULAR_ENDINGS: tuple[tuple[str, str], ...] = (
    ("asteis", "aron"), ("isteis", "ieron"),  # indefinido
    ("ariais", "arian"), ("eriais", "erian"), ("iriais", "irian"),  # conditionnel
    ("areis", "aran"), ("ereis", "eran"), ("ireis", "iran"),  # futur
    ("abais", "aban"), ("iais", "ian"),  # imparfait
    ("ais", "an"), ("eis", "en"), ("is", "en"),  # présent et subjonctif présent
)

# Terminaisons de « vosotros » : -áis, -éis, -ís (accentuées), ou -ais / -eis sans accent
# (les accents se perdent à la transcription), sauf quelques mots courants.
VOSOTROS_ACCENT_RE = re.compile(r"(?:áis|éis|ís)$")
VOSOTROS_PLAIN_RE = re.compile(r"(?:ais|eis)$")
NOT_VOSOTROS: frozenset[str] = frozenset({"seis", "dieciseis", "veintiseis", "pais", "jersey"})

# Passé composé : auxiliaire « haber ».
HABER: frozenset[str] = frozenset({"he", "has", "ha", "hemos", "habeis", "han"})
# Repères d'un moment révolu : avec eux, le passé composé est une faute partout.
CLOSED_PAST_RE = re.compile(
    r"\b(?:ayer|anoche|anteayer|antier|pasad[oa]s?|hace\s+\w+\s+(?:anos|meses|semanas|dias)"
    r"|hace\s+(?:un|una|dos|tres|mucho|poco)|en\s+(?:19|20)\d\d|el\s+otro\s+dia)\b"
)
# Indefinido des participes irréguliers courants : début de la forme attendue.
IRREGULAR_PRETERITE: dict[str, tuple[str, ...]] = {
    "ido": ("fui", "fue", "fuimos", "fueron"),
    "sido": ("fui", "fue", "fuimos", "fueron"),
    "visto": ("vi", "vio", "vimos", "vieron"),
    "hecho": ("hic", "hiz"),
    "dicho": ("dij",),
    "puesto": ("pus",),
    "escrito": ("escrib",),
    "vuelto": ("volv", "volvi"),
    "abierto": ("abr",),
    "roto": ("romp",),
    "muerto": ("muri", "mur"),
    "tenido": ("tuv",),
    "estado": ("estuv",),
    "podido": ("pud",),
    "querido": ("quis",),
    "venido": ("vin",),
    "sabido": ("sup",),
    "traido": ("traj",),
    "dado": ("di", "dio", "dimos", "dieron"),
    "leido": ("lei", "leyo", "leimos", "leyeron"),
}

DEFAULT_NOTE = (
    "En Amérique latine, on dit plutôt « {correction} » ; « {original} » est une forme "
    "d'Espagne, pas une faute."
)
COGER_NOTE = " Attention : « coger » est vulgaire dans plusieurs pays d'Amérique latine."


def _is_vosotros_verb(word: str) -> bool:
    """Forme verbale de « vosotros » (« vais », « tenéis », « vivís »)."""
    folded = word.casefold()
    plain = strip_accents(folded)
    if plain in NOT_VOSOTROS:
        return False
    return bool(VOSOTROS_ACCENT_RE.search(folded) or VOSOTROS_PLAIN_RE.search(plain))


def spain_family(word: str) -> str | None:
    """Famille de la forme d'Espagne (« coche », « vosotros »…), ou None."""
    plain = normalize(word)
    if VOSOTROS_WORDS_RE.match(plain) or _is_vosotros_verb(word):
        return VOSOTROS
    for name, (spain, _latam) in SPAIN_FAMILIES.items():
        if spain.match(plain):
            return name
    return None


def is_spain_word(word: str) -> bool:
    """Vrai si le mot (tel qu'il est dans la phrase) est une forme d'Espagne."""
    return spain_family(word) is not None


def _regular_third_plurals(vosotros_form: str) -> set[str]:
    """3e personne du pluriel d'un verbe régulier, déduite de la forme de « vosotros »
    (normalisée) : « hablais » → « hablan », « vivis » → « viven ». S'y ajoutent les variantes
    de radical des verbes à diphtongue (« pensais » → « piensan », « volveis » → « vuelven »,
    « pedis » → « piden ») : e → ie / i, o → ue sur la dernière voyelle du radical."""
    for ending, third_ending in _REGULAR_ENDINGS:
        if vosotros_form.endswith(ending) and len(vosotros_form) > len(ending):
            stem = vosotros_form[: -len(ending)]
            forms = {stem + third_ending}
            for index in range(len(stem) - 1, -1, -1):
                if stem[index] in "eo":
                    changes = ("ie", "i") if stem[index] == "e" else ("ue",)
                    forms |= {
                        stem[:index] + c + stem[index + 1 :] + third_ending for c in changes
                    }
                    break
            return forms
    return set()


def _is_third_plural_of(vosotros_form: str, word: str) -> bool:
    """Vrai si `word` est la 3e personne du pluriel du même verbe, au même temps, que
    `vosotros_form` (les deux normalisés). Table pour les irréguliers fréquents, règle de
    radical pour les réguliers : un verbe hors table ne passe que s'il suit la règle."""
    if vosotros_form in _IRREGULAR_PAIRS:
        return word == _IRREGULAR_PAIRS[vosotros_form]
    return word in _regular_third_plurals(vosotros_form)


def _is_latam_replacement(spain_word: str, word: str) -> bool:
    """Vrai si `word` est un équivalent d'Amérique latine de la forme d'Espagne `spain_word`."""
    family = spain_family(spain_word)
    spain_plain, plain = normalize(spain_word), normalize(word)
    if family == VOSOTROS:
        if VOSOTROS_PRONOUN_RE.match(spain_plain):
            return plain in USTEDES_FOR_PRONOUN
        if spain_plain == "os":
            return plain in USTEDES_FOR_OS
        if POSSESSIVE_RE.match(spain_plain):
            return plain in USTEDES_FOR_POSSESSIVE
        # Verbe (« vais » → « van », « tenéis » → « tienen ») : 3e personne du pluriel du
        # MÊME verbe.
        return _is_third_plural_of(spain_plain, plain)
    if family is None:
        return False
    return bool(SPAIN_FAMILIES[family][1].match(plain))


def _is_spain_lexicon(removed: list[str], added: list[str], sentence: str) -> bool:
    """Chaque mot changé est une forme d'Espagne, remplacée par SON équivalent latino : les
    remplaçants sont appariés un à un, mot par mot (« os sois » → « son » ne passe pas), et
    tout mot ajouté non apparié est refusé, sauf article ou suite d'une expression latino."""
    if any(spain_family(w) is None for w in removed):
        return False
    # Rester dans la même famille (« vale » → « valen », « conduzo » → « conduzco ») est
    # une correction de grammaire, pas de variante.
    if any(is_spain_word(w) for w in added):
        return False
    if any(spain_family(w) == VOSOTROS for w in removed) and (
        "ustedes" in normalize(sentence).split()
    ):
        return False  # « ustedes sois » : mélange, vraie faute
    unused = list(added)
    for spain_word in removed:
        match = next((w for w in unused if _is_latam_replacement(spain_word, w)), None)
        if match is None:
            return False
        unused.remove(match)
    # Un mot ajouté qui ne sert à aucun appariement est une autre correction (« coche » →
    # « carro y fue »). Restent tolérés : les articles, sans contenu, et les mots d'une
    # expression de remplacement en plusieurs mots (« vale » → « está bien »).
    return all(
        normalize(w) in ARTICLES or any(_is_latam_replacement(s, w) for s in removed)
        for w in unused
    )


def _words(text: str) -> list[str]:
    """Mots du texte, accents gardés (pour repérer « tenéis »), ponctuation retirée."""
    return re.findall(r"\w+", text.casefold())


def _changed(original: str, correction: str) -> tuple[list[str], list[str]]:
    """Mots de `original` modifiés ou supprimés, et mots ajoutés par `correction`."""
    before, after = _words(original), _words(correction)
    matcher = difflib.SequenceMatcher(
        a=[normalize(w) for w in before], b=[normalize(w) for w in after], autojunk=False
    )
    removed: list[str] = []
    added: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            removed += before[i1:i2]
            added += after[j1:j2]
    return removed, added


def _is_preterite_of(participle: str, word: str) -> bool:
    """Vrai si `word` (normalisé) est l'indefinido du verbe dont `participle` est le participe."""
    if participle in IRREGULAR_PRETERITE:
        return word.startswith(IRREGULAR_PRETERITE[participle])
    if participle.endswith(("ado", "ido")) and len(participle) > 4:
        stem = participle[:-3]
        return word.startswith(stem) and word != participle
    return False


def _is_spain_perfect(removed: list[str], added: list[str], sentence: str) -> bool:
    """« he ido » → « fui » sans repère d'un moment révolu dans la phrase."""
    plain_removed = [normalize(w) for w in removed]
    plain_added = [normalize(w) for w in added]
    if not plain_removed or not plain_added or any(w in HABER for w in plain_added):
        return False
    if not any(w in HABER for w in plain_removed):
        return False
    participles = [w for w in plain_removed if w not in HABER]
    if len(participles) != 1 or len(plain_added) != 1:
        return False
    if CLOSED_PAST_RE.search(normalize(sentence)):
        return False
    return _is_preterite_of(participles[0], plain_added[0])


def spain_form_kind(error: CorrectorError, sentence: str) -> str | None:
    """« lexique », « passé composé » ou None selon que l'erreur ne touche qu'une forme
    d'Espagne."""
    removed, added = _changed(error.original, error.correction)
    if not removed:
        return None
    if _is_spain_lexicon(removed, added, sentence):
        return "lexique"
    if _is_spain_perfect(removed, added, sentence):
        return "passé composé"
    return None


def reclassify_spain_form(error: CorrectorError, sentence: str) -> CorrectorError:
    """Renvoie l'erreur reclassée en `variante_espana`, gravité 1, si elle ne porte que sur une
    forme d'Espagne ; sinon l'erreur telle quelle."""
    if error.category == ErrorCategory.VARIANTE_ESPANA:
        return error.model_copy(update={"severity": 1})
    if spain_form_kind(error, sentence) is None:
        return error
    note = DEFAULT_NOTE.format(correction=error.correction.strip(), original=error.original)
    if any(normalize(w).startswith(("cog", "coj")) for w in _words(error.original)):
        note += COGER_NOTE
    return error.model_copy(
        update={
            "category": ErrorCategory.VARIANTE_ESPANA,
            "severity": 1,
            "explanationFr": note,
            "beyondLevel": False,
        }
    )
