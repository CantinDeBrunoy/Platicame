"""Indicateurs objectifs d'une session, calculés en code (`{{metricas}}` de l'évaluateur).

Entrée : la transcription (lignes `TimedLine`, avec horodatages et confiance de Whisper
facultatifs, fournis par la chaîne vocale de T05) et la liste des ErrorItem du correcteur.
Sortie : `SessionMetrics`, sérialisé en JSON pour le prompt.

Quand une donnée manque (pas d'horodatages, pas de confiance Whisper), l'indicateur vaut
None : le prompt reçoit `null` et l'évaluateur sait qu'il ne peut pas s'appuyer dessus.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

from pydantic import BaseModel, Field

from app.shared.types import ErrorCategory, ErrorItem, Speaker

MATTR_WINDOW = 50  # taille de la fenêtre glissante du MATTR (valeur usuelle)
LONG_PAUSE_SEC = 3.0  # une pause « longue » dure plus de 3 s (prompts/03_evaluador.md)
MIN_WORDS = 40  # en dessous, les données sont insuffisantes pour noter (règle 1 du prompt)

_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


# ---------------------------------------------------------------------------
# Entrées
# ---------------------------------------------------------------------------


class WordTiming(BaseModel):
    """Horodatage d'un mot (faster-whisper, `word_timestamps=True`)."""

    word: str
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    probability: float | None = Field(default=None, ge=0, le=1)


class TimedLine(BaseModel):
    """Une réplique de la transcription, avec les données facultatives de la chaîne vocale.

    - `start` / `end` : début et fin de la réplique, en secondes depuis le début de l'appel ;
    - `confidence` : confiance moyenne de Whisper pour la réplique (0–1), par exemple
      exp(avg_logprob) des segments ;
    - `words` : horodatage mot à mot, pour compter les pauses à l'intérieur d'une réplique.
    """

    speaker: Speaker
    text: str
    start: float | None = Field(default=None, ge=0)
    end: float | None = Field(default=None, ge=0)
    confidence: float | None = Field(default=None, ge=0, le=1)
    words: list[WordTiming] | None = None


# ---------------------------------------------------------------------------
# Sortie
# ---------------------------------------------------------------------------


class SessionMetrics(BaseModel):
    """Indicateurs envoyés à l'évaluateur. Clés en espagnol, comme dans le prompt."""

    palabras_usuario: int
    palabras_por_minuto: float | None
    longitud_media_enunciado: float
    diversidad_lexica: float
    errores_por_100_palabras: dict[str, float]  # par catégorie, plus « total »
    tiempos_verbales_usados: list[str]
    pausas_largas: int | None
    porcentaje_frances: float
    ayudas_pedidas: int
    repeticiones_pedidas: int
    confianza_media_whisper: float | None
    aciertos_comprension: str | None = None  # examen seulement, ex. « 2/3 »
    datos_insuficientes: bool  # moins de MIN_WORDS mots de l'élève
    # Index (dans la transcription complète, comme ErrorItem.turnIndex) des répliques où
    # l'élève demande un mot. Sert aux plafonds (caps.py) pour ne pas compter deux fois un
    # même tour ; exclu du JSON envoyé au prompt.
    turnos_ayuda: list[int] = Field(default_factory=list, exclude=True)

    def to_prompt_json(self) -> str:
        return self.model_dump_json(indent=1)


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------


def tokenize(text: str) -> list[str]:
    """Mots en minuscules (lettres seulement ; « c'est » donne « c » et « est »)."""
    return [w.lower() for w in _WORD_RE.findall(unicodedata.normalize("NFC", text))]


def user_lines(lines: Sequence[TimedLine]) -> list[TimedLine]:
    return [line for line in lines if line.speaker == "user"]


def mattr(tokens: Sequence[str], window: int = MATTR_WINDOW) -> float:
    """Moving-Average Type-Token Ratio (Covington et McFall, 2010).

    Moyenne du rapport types/occurrences sur toutes les fenêtres glissantes de `window` mots.
    Avec moins de `window` mots, c'est le simple TTR. 0 pour un texte vide.
    """
    n = len(tokens)
    if n == 0:
        return 0.0
    if n <= window:
        return round(len(set(tokens)) / n, 3)
    counts = Counter(tokens[:window])
    total = len(counts)
    for i in range(window, n):
        counts[tokens[i]] += 1
        out = tokens[i - window]
        counts[out] -= 1
        if counts[out] == 0:
            del counts[out]
        total += len(counts)
    return round(total / (n - window + 1) / window, 3)


# ---------------------------------------------------------------------------
# Temps verbaux (heuristique)
# ---------------------------------------------------------------------------
#
# Heuristique volontairement simple, par terminaisons et listes de formes fréquentes, sur les
# répliques de l'élève. Elle repère les temps TENTÉS (même mal conjugués), pas leur justesse.
# Limites connues : faux positifs possibles sur des noms (« trabajo »), formes rares manquées,
# subjonctif présent détecté seulement après un déclencheur (« quiero que », « ojalá »…)
# suivi d'une forme connue. Ordre de priorité : les formes composées d'abord (he + participe),
# puis futur et conditionnel (terminaisons sur l'infinitif), puis le reste.

_PRESENTE = frozenset(
    "soy eres es somos son estoy estás está estamos están tengo tienes tiene tenemos tienen "
    "hay voy vas va vamos van hago haces hace hacemos hacen puedo puedes puede podemos pueden "
    "quiero quieres quiere queremos quieren vivo vives vive vivimos viven trabajo trabajas "
    "trabaja trabajamos trabajan estudio estudias estudia estudiamos estudian hablo hablas "
    "habla hablamos hablan creo crees cree creemos creen pienso piensas piensa pensamos piensan "
    "sé sabes sabe sabemos saben conozco conoces conoce necesito necesitas necesita gusta "
    "gustan encanta encantan prefiero prefieres prefiere digo dices dice decimos dicen "
    "comes come comemos comen me llamo te llamas se llama veo ves ve vemos ven salgo "
    "sale salen tomo toma juego juega jugamos juegan escucho leo lee escribo escribe uso usa "
    "parece entiendo entiendes entiende vengo viene vienen siento sientes siente".split()
)
_INDEFINIDO_IRREG = frozenset(
    "fui fuiste fue fuimos fueron hice hiciste hizo hicimos hicieron tuve tuviste tuvo "
    "tuvimos tuvieron estuve estuviste estuvo estuvimos estuvieron pude pudiste pudo pudimos "
    "pudieron dije dijiste dijo dijimos dijeron vine viniste vino vinimos vinieron puse puso "
    "pusimos pusieron quise quiso quisieron supe supo supieron di dio dimos dieron vi vio "
    "vimos vieron traje trajo trajeron conduje condujo anduve anduvo hubo".split()
)
_IMPERFECTO_IRREG = frozenset("era eras éramos eran iba ibas íbamos iban veía veías veían".split())
_PARTICIPIOS_IRREG = frozenset(
    "hecho dicho visto escrito puesto vuelto abierto roto muerto cubierto descubierto "
    "resuelto devuelto".split()
)
_HABER_PRESENTE = frozenset("he has ha hemos han".split())
_HABER_IMPERFECTO = frozenset("había habías habíamos habían".split())
_ESTAR = frozenset("estoy estás está estamos están estaba estabas estábamos estaban".split())
_IR_PRESENTE = frozenset("voy vas va vamos van".split())
_FUT_STEMS = (
    "ar", "er", "ir", "tendr", "har", "podr", "dir", "saldr", "vendr", "sabr", "querr", "habr",
    "pondr", "valdr", "cabr",
)  # fmt: skip
_FUTURO_RE = re.compile(rf"^\w*(?:{'|'.join(_FUT_STEMS)})(?:é|ás|á|emos|éis|án)$")
_CONDICIONAL_RE = re.compile(rf"^\w*(?:{'|'.join(_FUT_STEMS)})(?:ía|ías|íamos|íais|ían)$")
_FUTURO_FALSOS = frozenset("queremos".split())
_CONDICIONAL_FALSOS = frozenset(
    "quería querías queríamos querían prefería preferían sugería sugerían hería maría "
    "librería panadería cafetería pizzería carnicería frutería zapatería lavandería "
    "peluquería joyería galería batería lotería ingeniería secretaría".split()
)
_INDEFINIDO_RE = re.compile(r"^\w{2,}(?:é|í|aste|ó|ió|iste|aron|ieron|yeron)$")
_INDEFINIDO_FALSOS = frozenset(
    "qué sé té café bebé porqué josé olé puré también así allá ahí está estás triste "
    "existe insiste chiste consiste resiste contraste aquí allí ahí así maní rubí esquí "
    "colibrí jabalí".split()
)
_IMPERFECTO_RE = re.compile(r"^\w{2,}(?:aba|abas|ábamos|aban|ía|ías|íamos|ían)$")
_IMPERFECTO_FALSOS_SUFIJOS = ("logía", "grafía", "nomía", "sofía", "ergía", "goría")
_IMPERFECTO_FALSOS = frozenset(
    "día días tía tías todavía policía compañía mía mías tuya tuyas suya alegría guía vía "
    "garantía mayoría minoría batería galería lotería ingeniería".split()
)
_IMPERFECTO_ERIA_VERBOS = frozenset("quería querías queríamos querían prefería preferían".split())
_SUBJ_IMPERF_RE = re.compile(r"^\w{2,}(?:ara|aras|áramos|aran|iera|ieras|iéramos|ieran)$")
_SUBJ_IMPERF_FALSOS = frozenset(
    "para cara caras clara claras rara raras vara quiera quieras quieran cualquiera fiera".split()
)
_SUBJ_IMPERF_IRREG = frozenset(
    "fuera fueras fuéramos fueran tuviera tuvieras tuviéramos tuvieran hubiera hubieras "
    "hubiéramos hubieran pudiera pudieras pudieran hiciera hicieras hicieran dijera dijeran "
    "supiera supieran estuviera estuvieran quisiera quisieras quisieran".split()
)
_SUBJ_IMPERF_CUES = frozenset("si que ojalá ojala".split())
_SUBJ_TRIGGERS = (
    "ojalá",
    "quiero que",
    "quieres que",
    "espero que",
    "para que",
    "prefiero que",
    "es importante que",
    "es necesario que",
    "antes de que",
    "aunque",
    "cuando",
    "no creo que",
    "dudo que",
    "me gustaría que",
    "es mejor que",
    "ojala",
)
_SUBJ_PRESENTE = frozenset(
    "sea seas seamos sean esté estés estemos estén tenga tengas tengamos tengan haga hagas "
    "hagamos hagan vaya vayas vayamos vayan pueda puedas podamos puedan quiera quieras "
    "queramos quieran diga digas digamos digan venga vengas vengan salga salgan sepa sepas "
    "sepan haya hayas hayamos hayan dé den vea veas vean hable hables hablemos hablen "
    "trabaje trabajes trabajen viva vivas vivan coma comas coman llame llamen ayude ayuden "
    "llegue lleguen encuentre encuentren tenga pague paguen".split()
)


def _is_participle(word: str) -> bool:
    return word in _PARTICIPIOS_IRREG or word.endswith(("ado", "ido", "ada", "ida"))


def detect_tenses(text: str) -> set[str]:
    """Temps verbaux repérés dans un texte (voir l'heuristique ci-dessus)."""
    tokens = tokenize(text)
    found: set[str] = set()
    joined = " ".join(tokens)
    for i, w in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if w in _HABER_PRESENTE and nxt and _is_participle(nxt):
            found.add("preterito_perfecto")
        if w in _HABER_IMPERFECTO and nxt and _is_participle(nxt):
            found.add("pluscuamperfecto")
        if w in _ESTAR and nxt.endswith(("ando", "iendo", "yendo")):
            found.add("progresivo")
        if (
            w in _IR_PRESENTE
            and nxt == "a"
            and i + 2 < len(tokens)
            and tokens[i + 2].endswith(("ar", "er", "ir"))
        ):
            found.add("futuro_proximo")
        if w in _PRESENTE:
            found.add("presente")
        if w in _INDEFINIDO_IRREG:
            found.add("preterito_indefinido")
        if w in _IMPERFECTO_IRREG:
            found.add("preterito_imperfecto")
        if w in _SUBJ_IMPERF_IRREG:
            found.add("subjuntivo_imperfecto")

        if _FUTURO_RE.match(w) and w not in _FUTURO_FALSOS:
            found.add("futuro")
        elif _CONDICIONAL_RE.match(w) and w not in _CONDICIONAL_FALSOS:
            found.add("condicional")
        elif _INDEFINIDO_RE.match(w) and w not in _INDEFINIDO_FALSOS:
            found.add("preterito_indefinido")
        elif _IMPERFECTO_RE.match(w) and _is_imperfect_candidate(w):
            found.add("preterito_imperfecto")
        elif (
            _SUBJ_IMPERF_RE.match(w)
            and w not in _SUBJ_IMPERF_FALSOS
            and any(t in _SUBJ_IMPERF_CUES for t in tokens[max(0, i - 3) : i])
        ):
            # Formes régulières (-ara, -iera) : seulement après « si », « que », « ojalá »…
            # pour ne pas confondre avec un présent (« compara », « prepara »).
            found.add("subjuntivo_imperfecto")

    for trigger in _SUBJ_TRIGGERS:
        for match in re.finditer(rf"\b{trigger}\b", joined):
            following = joined[match.end() :].split()[:3]
            if any(f in _SUBJ_PRESENTE for f in following):
                found.add("subjuntivo_presente")
    return found


def _is_imperfect_candidate(word: str) -> bool:
    if word in _IMPERFECTO_ERIA_VERBOS:
        return True
    if word in _IMPERFECTO_FALSOS or word.endswith(("ería", "erías")):
        return False
    return not word.endswith(_IMPERFECTO_FALSOS_SUFIJOS)


TENSE_ORDER = (
    "presente", "progresivo", "preterito_indefinido", "preterito_imperfecto",
    "preterito_perfecto", "pluscuamperfecto", "futuro_proximo", "futuro", "condicional",
    "subjuntivo_presente", "subjuntivo_imperfecto",
)  # fmt: skip


# ---------------------------------------------------------------------------
# Français et demandes d'aide (heuristiques)
# ---------------------------------------------------------------------------

# Mots outils français qui n'existent pas (ou presque pas) en espagnol. On évite les mots
# communs aux deux langues (la, les, un, tu, me, te, mes, son, no, si, que…).
_FRENCH_WORDS = frozenset(
    "je j il ils elle elles nous vous c est et du au aux avec pour dans pas ne "
    "oui mais quoi comment alors ben euh voilà très aussi être avoir ça qu d l n "
    "ce cette ces mon notre votre leur leurs qui mot dire sais suis ai fait veux peux "
    "chose choses beaucoup comme parce donc enfin hier aujourd hui demain peut faut "
    "jamais toujours rien ici après avant chez sans sous on dit petit petite fatigué".split()
)
# Retirés car ce sont aussi des mots espagnols courants : bien, sur (« el sur »), des (dar),
# une (unir), ton (« sin ton ni son »), bah. « ü » n'est pas un signe de français
# (pingüino, vergüenza).
_FRENCH_CHARS = frozenset("àâçèêëîïôûùœæ")

# Demandes d'aide (mot ou traduction) et demandes de répétition (compréhension).
_HELP_PATTERNS = (
    r"c[oó]mo se dice", r"qu[eé] significa", r"qu[eé] quiere decir", r"c[oó]mo se llama",
    r"comment on dit", r"comment dit[- ]on", r"je ne sais pas comment", r"c'est quoi",
    r"no s[eé] c[oó]mo se dice", r"no s[eé] la palabra",
)  # fmt: skip
_REPEAT_PATTERNS = (
    r"no entiendo", r"no entend[ií]", r"puedes repetir", r"puede repetir", r"\brepite\b",
    r"repetir,? por favor", r"m[aá]s despacio", r"otra vez,? por favor", r"perd[oó]n\?",
    r"\bc[oó]mo\?", r"je ne comprends pas", r"pardon\?",
)  # fmt: skip


# Une demande de répétition est une réplique courte (« No entiendo. », « ¿Perdón? ») ou une
# question (« ¿puedes repetir más despacio? »). Sans cette condition, « no entiendo por qué la
# gente… », « la historia se repite » ou « conduce más despacio » comptaient à tort.
REPEAT_MAX_WORDS = 6
_REPEAT_RES = tuple(re.compile(p, re.IGNORECASE) for p in _REPEAT_PATTERNS)
_QUESTION_RE = re.compile(r"[^.!?…]*\?")


def is_repeat_request(text: str) -> bool:
    """Vrai si la réplique demande au professeur de répéter (voir REPEAT_MAX_WORDS)."""
    if len(tokenize(text)) <= REPEAT_MAX_WORDS:
        candidates = [text]
    else:
        # Seule la question elle-même compte : à partir du dernier « ¿ » s'il y en a un
        # (« …la historia se repite siempre, ¿sabes? » → « ¿sabes? »).
        candidates = [q[max(q.rfind("¿"), 0) :] for q in _QUESTION_RE.findall(text)]
    return any(r.search(c) for c in candidates for r in _REPEAT_RES)


def is_french_word(word: str) -> bool:
    return word in _FRENCH_WORDS or any(c in _FRENCH_CHARS for c in word)


def count_patterns(texts: Sequence[str], patterns: Sequence[str]) -> int:
    """Nombre de répliques contenant au moins un des motifs (une réplique compte une fois)."""
    regexes = [re.compile(p, re.IGNORECASE) for p in patterns]
    return sum(1 for t in texts if any(r.search(t) for r in regexes))


# ---------------------------------------------------------------------------
# Calcul des indicateurs
# ---------------------------------------------------------------------------


def _speaking_time(lines: Sequence[TimedLine]) -> float | None:
    """Temps de parole de l'élève (s) : somme des durées des répliques, si toutes sont datées."""
    if not lines or any(line.start is None or line.end is None for line in lines):
        return None
    return sum(max(0.0, line.end - line.start) for line in lines)  # type: ignore[operator]


def count_long_pauses(lines: Sequence[TimedLine], threshold: float = LONG_PAUSE_SEC) -> int | None:
    """Pauses de plus de `threshold` secondes côté élève.

    Compte (1) le silence entre la fin de la réplique précédente et le début d'une réplique de
    l'élève, et (2) les silences entre deux mots d'une même réplique de l'élève (si l'horodatage
    mot à mot est fourni). None si aucune réplique de l'élève n'est datée.
    """
    dated = False
    pauses = 0
    previous_end: float | None = None
    for line in lines:
        if line.speaker == "user":
            if line.start is not None:
                dated = True
                if previous_end is not None and line.start - previous_end > threshold:
                    pauses += 1
            if line.words:
                dated = True
                for before, after in zip(line.words, line.words[1:], strict=False):
                    if after.start - before.end > threshold:
                        pauses += 1
        if line.end is not None:
            previous_end = line.end
    return pauses if dated else None


def _whisper_confidence(lines: Sequence[TimedLine]) -> float | None:
    """Confiance moyenne de Whisper, pondérée par le nombre de mots de chaque réplique."""
    total_words = 0
    weighted = 0.0
    for line in lines:
        confidence = line.confidence
        if confidence is None and line.words:
            probs = [w.probability for w in line.words if w.probability is not None]
            confidence = sum(probs) / len(probs) if probs else None
        if confidence is None:
            continue
        n = max(1, len(tokenize(line.text)))
        total_words += n
        weighted += confidence * n
    return round(weighted / total_words, 3) if total_words else None


def compute_metrics(
    lines: Sequence[TimedLine],
    errors: Sequence[ErrorItem],
    *,
    help_requests: int = 0,
    comprehension_hits: tuple[int, int] | None = None,
) -> SessionMetrics:
    """Calcule tous les indicateurs d'une session.

    `help_requests` : nombre d'appuis sur le bouton d'aide (HelpRequestEvent), ajouté aux
    demandes d'aide repérées dans le texte. `comprehension_hits` : (réponses justes, questions)
    de l'épreuve de compréhension d'un examen.
    """
    mine = user_lines(lines)
    tokens_per_line = [tokenize(line.text) for line in mine]
    tokens = [t for toks in tokens_per_line for t in toks]
    n_words = len(tokens)

    speaking = _speaking_time(mine)
    wpm = round(n_words / (speaking / 60), 1) if speaking else None

    non_empty = [len(t) for t in tokens_per_line if t]
    mean_length = round(sum(non_empty) / len(non_empty), 1) if non_empty else 0.0

    counted = [e for e in errors if e.category != ErrorCategory.VARIANTE_ESPANA]
    per_100: dict[str, float] = {}
    if n_words:
        by_category = Counter(e.category.value for e in counted)
        per_100 = {
            cat: round(count * 100 / n_words, 2) for cat, count in sorted(by_category.items())
        }
        per_100["total"] = round(len(counted) * 100 / n_words, 2)

    tenses: set[str] = set()
    for line in mine:
        tenses |= detect_tenses(line.text)

    french = sum(1 for t in tokens if is_french_word(t))
    texts = [line.text for line in mine]
    help_regexes = [re.compile(p, re.IGNORECASE) for p in _HELP_PATTERNS]
    help_turns = [
        i
        for i, line in enumerate(lines)
        if line.speaker == "user" and any(r.search(line.text) for r in help_regexes)
    ]

    return SessionMetrics(
        palabras_usuario=n_words,
        palabras_por_minuto=wpm,
        longitud_media_enunciado=mean_length,
        diversidad_lexica=mattr(tokens),
        errores_por_100_palabras=per_100,
        tiempos_verbales_usados=[t for t in TENSE_ORDER if t in tenses],
        pausas_largas=count_long_pauses(lines),
        porcentaje_frances=round(french * 100 / n_words, 1) if n_words else 0.0,
        ayudas_pedidas=help_requests + len(help_turns),
        repeticiones_pedidas=sum(1 for t in texts if is_repeat_request(t)),
        confianza_media_whisper=_whisper_confidence(mine),
        aciertos_comprension=(
            f"{comprehension_hits[0]}/{comprehension_hits[1]}" if comprehension_hits else None
        ),
        datos_insuficientes=n_words < MIN_WORDS,
        turnos_ayuda=help_turns,
    )
