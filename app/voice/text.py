"""Nettoyage des transcriptions de Whisper (sans dépendance à Pipecat)."""

import re
import unicodedata

# Phrases que Whisper « entend » dans le bruit ou le silence : elles viennent des
# sous-titres de vidéos de son corpus d'entraînement. On les jette.
_HALLUCINATIONS = (
    "subtitulos realizados por la comunidad de amara.org",
    "subtitulado por la comunidad de amara.org",
    "subtitulos por la comunidad de amara.org",
    "gracias por ver el video",
    "suscribete al canal",
    "no olvides suscribirte",
    "mas informacion www",
    "transcripcion realizada por",
)

_SPACES_RE = re.compile(r"\s+")
_PUNCT_ONLY_RE = re.compile(r"^[\W_]+$")


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return _SPACES_RE.sub(" ", without_accents).strip(" .!¡?¿,;:-")


def clean_transcript(text: str) -> str:
    """Renvoie la transcription nettoyée, ou "" si c'est du bruit ou une hallucination."""
    text = _SPACES_RE.sub(" ", text).strip()
    if not text or _PUNCT_ONLY_RE.match(text):
        return ""
    normalized = _normalize(text)
    if any(normalized.startswith(h) for h in _HALLUCINATIONS):
        return ""
    return text


# -- fin de tour : l'élève a-t-il fini sa phrase ? ----------------------------------------

# Mots après lesquels une phrase espagnole ne s'arrête presque jamais. Accents gardés :
# « tu » (possessif) appelle une suite, « tú » non. Exclus volontairement : « sí »/« si »
# (Whisper écrit souvent « Si » pour « Sí »), « más » (« me gusta más »), « yo », « no ».
_CONNECTORS = frozenset(
    """y e o u ni pero que porque pues entonces como cuando donde aunque mientras de del a al
    en con por para sin sobre hasta desde entre el la los las un una unos unas mi mis tu tus
    su sus nuestro nuestra es son está están estoy soy fue era muy me te se le les lo nos
    eh em este mmm""".split()
)
_TRAILING_HESITATION = ("...", "…", ",", ":", "-", "—")
_LAST_WORD_RE = re.compile(r"([^\W\d_]+)[\W\d_]*$")


# Envoyé au tuteur à la place d'un tour que Whisper n'a pas compris (son court, réel, mais
# douteux) : Profe demande alors de répéter au lieu de rester muet.
UNCLEAR_MARKER = "[INAUDIBLE]"


def looks_unfinished(text: str) -> bool:
    """Vrai si la transcription montre une phrase en suspens (« Y... », « porque », « de »).

    Whisper note les hésitations par des points de suspension, ce qui donne un signal
    plus fiable que le modèle Smart Turn sur la parole d'un apprenant. Un tour incompris
    (`UNCLEAR_MARKER`) compte aussi comme en suspens : l'élève a peut-être encore à dire.
    """
    text = text.strip()
    if text == UNCLEAR_MARKER:
        return True
    if not text or text.endswith(("?", "!")):
        return False
    if text.endswith(_TRAILING_HESITATION):
        return True
    match = _LAST_WORD_RE.search(text)
    return bool(match) and match.group(1).lower() in _CONNECTORS


# -- segments fantômes -------------------------------------------------------------------

# Ce que Whisper produit sur un souffle, un clic ou un « euh » isolé (mesuré sur
# large-v3-turbo) : formules de politesse, fins de vidéo, mots tronqués.
GHOST_PHRASES = frozenset(
    {
        "gracias",
        "muchas gracias",
        "que tal",
        "hola",
        "nos vemos",
        "adios",
        "chao",
        "gas",
        "ve",
        "te",
        "de",
        "seguire",
        "seguimos",
        "gracias por ver",
        "gracias por ver el video",
        "ok",
        "eh",
        "mmm",
    }
)


def _bare(text: str) -> str:
    """Minuscules, sans accents ni ponctuation."""
    return re.sub(r"[^\w ]", "", _normalize(text)).strip()


# Une recopie partielle de l'amorce n'est un fantôme qu'à partir de ce nombre de mots
# entiers consécutifs : « No. », « Sí. », le prénom ou un mot du thème sont de vraies
# réponses.
PROMPT_COPY_MIN_WORDS = 3


def copies_prompt(text: str, prompt: str) -> bool:
    """Vrai si `text` est l'amorce entière ou au moins 3 mots entiers consécutifs de l'amorce."""
    words, prompt_words = _bare(text).split(), _bare(prompt).split()
    if not words:
        return False
    if words == prompt_words:
        return True
    n = len(words)
    if n < PROMPT_COPY_MIN_WORDS:
        return False
    return any(prompt_words[i : i + n] == words for i in range(len(prompt_words) - n + 1))


def is_ghost(
    text: str,
    avg_logprob: float,
    voiced_secs: float,
    prompt: str | None = None,
    *,
    short_secs: float = 1.0,
    max_logprob: float = -0.5,
    phrase_max_logprob: float = -0.3,
) -> bool:
    """Décide si la transcription d'un segment isolé est un fantôme à jeter.

    Un segment d'au moins `short_secs` de voix n'est jamais jeté. Plus court, il l'est :
    - s'il recopie l'amorce (Whisper la répète quand le son est flou), voir `copies_prompt` ;
    - si Whisper doute (log-probabilité moyenne basse) ;
    - s'il donne une formule typique des fantômes, avec un léger doute.
    """
    bare = _bare(text)
    if not bare:
        return True
    if voiced_secs >= short_secs:
        return False
    if prompt and copies_prompt(text, prompt):
        return True
    if avg_logprob < max_logprob:
        return True
    return bare in GHOST_PHRASES and avg_logprob < phrase_max_logprob


def strip_ghost_suffix(previous: str, current: str, voiced_secs: float, short_secs: float = 0.6):
    """Retire un fantôme ajouté en fin de tour par un segment très court (souffle final).

    `previous` est la transcription du tour avant le dernier segment, `current` celle du
    tour avec. Si le dernier segment est très court et n'a ajouté qu'une formule fantôme
    (« ¡Gracias! », « ¿Qué tal? »), on garde `previous`.
    """
    previous, current = previous.strip(), current.strip()
    if not previous or voiced_secs >= short_secs:
        return current
    prev_bare, cur_bare = _bare(previous), _bare(current)
    if cur_bare.startswith(prev_bare) and _bare(cur_bare[len(prev_bare) :]) in GHOST_PHRASES:
        return previous
    return current


def whisper_prompt(student_name: str = "", topic: str | None = None) -> str:
    """Amorce courte et neutre pour Whisper : prénom de l'élève et thème, s'ils sont connus.

    Pas de question ni de salutation : Whisper recopie l'amorce quand le son est flou (avec
    l'ancienne amorce « Hola, ¿qué tal?… », un souffle devenait « ¿Qué tal? »).
    """
    prompt = "Conversación en español con un estudiante"
    if student_name:
        prompt += f", {student_name}"
    prompt += "."
    if topic:
        prompt += f" Tema: {topic.strip().rstrip('.')}."
    return prompt


# -- texte du tuteur avant la synthèse ----------------------------------------------------

# Rires et onomatopées écrits que la synthèse lirait tels quels (« jaja » → « rara »).
_LAUGH_RE = re.compile(
    r"(?<![\wáéíóúñ])(?:[jJ][aAeEiI]){2,}[jJ]?(?![\wáéíóúñ])|"
    r"(?<![\wáéíóúñ])(?:[jJ]a[ ,]+){1,}[jJ]a(?![\wáéíóúñ])|"
    r"(?<![\wáéíóúñ])(?:mmm+|hmm+|ehm+|uff+|ups)(?![\wáéíóúñ])",
    re.IGNORECASE,
)
# Émojis et pictogrammes (plans supplémentaires, symboles divers, sélecteurs de variante).
_EMOJI_RE = re.compile(
    "[\U0001f000-\U0001faff\U00002600-\U000027bf\U0001f900-\U0001f9ff\ufe0f\u200d]+"
)
_STARS_RE = re.compile(r"[*_~`#]+")
_ORPHAN_PUNCT_RE = re.compile(r"(^|[\s¡¿])[,.;:!?]+(?=\s|$)")


# Marqueurs que le code envoie au tuteur ([INAUDIBLE], [AYUDA]…). Le 3e test humain a
# montré que le modèle les recopie en tête de réponse, et que la voix les lisait.
_MARKER_RE = re.compile(
    r"\[\s*(?:INAUDIBLE|AYUDA|SILENCIO|INICIO DE LLAMADA)\s*\][:.,]?\s*", re.IGNORECASE
)


def strip_markers(text: str) -> str:
    """Retire les marqueurs du code recopiés par le tuteur."""
    return _MARKER_RE.sub("", text).strip()


def spoken_text(text: str) -> str:
    """Nettoie une phrase du tuteur avant la synthèse : marqueurs, rires, émojis, markdown."""
    cleaned = _EMOJI_RE.sub("", strip_markers(text))
    cleaned = _LAUGH_RE.sub("", cleaned)
    cleaned = _STARS_RE.sub("", cleaned)
    cleaned = re.sub(r"¡\s*!|¿\s*\?", "", cleaned)
    cleaned = _ORPHAN_PUNCT_RE.sub(r"\1", cleaned)
    cleaned = _SPACES_RE.sub(" ", cleaned).strip()
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    first = re.search(r"[^\W\d_]", cleaned)
    if first and cleaned[first.start()].islower() and first.start() < 2:
        cleaned = (
            cleaned[: first.start()] + cleaned[first.start()].upper() + cleaned[first.start() + 1 :]
        )
    return cleaned
