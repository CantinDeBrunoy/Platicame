"""Garde-fou en code : une seule question par tour de Profe (règle 5 du prompt).

gemma3:12b ajoute souvent, malgré la consigne, des formules finales interrogatives
(« De Lyon, ¿verdad? »), des questions écho (« ¿Fútbol? ») ou une deuxième question
(« ¿Vives en París? ¿A qué te dedicas? »). Le garde-fou travaille phrase par phrase, donc
aussi en flux (la synthèse vocale lit phrase par phrase) :
1. une formule finale interrogative (« , ¿eh? », « , ¿verdad? », « , ¿no? », « , ¿de acuerdo? »…)
   est retirée et la phrase finit par un point ;
2. une question de 1 ou 2 mots (écho) est retirée ;
3. après la première vraie question, plus rien n'est dit : Profe finit sur sa question.
"""

import re

_TAG_RE = re.compile(
    r"\s*,?\s*¿\s*(eh|verdad|no|sí|si|de acuerdo|vale|ok|okey|cierto|ves|sabes)\s*\?",
    re.IGNORECASE,
)
_SENTENCE_END_RE = re.compile(r"(?<=[.!?…])\s+")
_WORD_RE = re.compile(r"\w+")


def _strip_tags(sentence: str) -> str:
    stripped = _TAG_RE.sub("", sentence).strip()
    if stripped and stripped != sentence.strip() and stripped[-1] not in ".!?…":
        stripped += "."
    return stripped


class QuestionGuard:
    """Filtre phrase par phrase. `feed` reçoit des morceaux de texte et renvoie les phrases
    complètes à dire ; `flush` renvoie la fin. `text` est le texte final retenu."""

    def __init__(self) -> None:
        self._buffer = ""
        self._asked = False
        self.kept: list[str] = []
        self.dropped: list[str] = []

    def _accept(self, sentence: str) -> str | None:
        sentence = sentence.strip()
        if not sentence:
            return None
        if self._asked:
            self.dropped.append(sentence)
            return None
        cleaned = _strip_tags(sentence)
        if not cleaned:
            self.dropped.append(sentence)
            return None
        if "?" in cleaned:
            if len(_WORD_RE.findall(cleaned)) <= 2:
                self.dropped.append(sentence)
                return None
            self._asked = True
        self.kept.append(cleaned)
        return cleaned

    def feed(self, chunk: str) -> list[str]:
        self._buffer += chunk
        parts = _SENTENCE_END_RE.split(self._buffer)
        self._buffer = parts.pop()  # la dernière partie n'est peut-être pas finie
        return [s for s in (self._accept(p) for p in parts) if s]

    def flush(self) -> list[str]:
        rest, self._buffer = self._buffer, ""
        accepted = self._accept(rest)
        return [accepted] if accepted else []

    @property
    def text(self) -> str:
        return " ".join(self.kept)


def one_question(text: str) -> str:
    """Applique le garde-fou à un texte complet."""
    guard = QuestionGuard()
    guard.feed(text)
    guard.flush()
    return guard.text
