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
