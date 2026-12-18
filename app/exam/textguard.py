"""Garde-fou en code : une seule question par tour de Profe (règle 5 du prompt).

gemma3:12b ajoute souvent, malgré la consigne, des formules finales interrogatives
(« De Lyon, ¿verdad? »), des questions écho (« ¿Fútbol? ») ou une deuxième question
(« ¿Vives en París? ¿A qué te dedicas? »). Le garde-fou travaille phrase par phrase, donc
aussi en flux (la synthèse vocale lit phrase par phrase) :
1. une formule finale interrogative (« , ¿eh? », « , ¿verdad? », « , ¿no? », « , ¿de acuerdo? »…)
   est retirée et la phrase finit par un point ;
2. une question courte (1 ou 2 mots) qui reprend les mots de l'élève (écho : « ¿Teatro? »)
   est retirée ;
3. une autre question courte (« ¿Por qué? », « ¿Algo más? ») est une relance légitime : elle
   est gardée si c'est la seule question du tour, et retirée si une vraie question suit. En
   flux, elle est donc retenue (avec les phrases qui la suivent) jusqu'à ce qu'on sache : une
   vraie question arrive (elle est retirée, les phrases retenues sont dites) ou le tour finit
   (elle est dite, et devient la question du tour) ;
4. après la première question, plus rien n'est dit : Profe finit sur sa question.
"""

import re

from app.exam.bank import normalize

_TAG_RE = re.compile(
    r"\s*,?\s*¿\s*(eh|verdad|no|sí|si|de acuerdo|vale|ok|okey|cierto|ves|sabes)\s*\?",
    re.IGNORECASE,
)
_SENTENCE_END_RE = re.compile(r"(?<=[.!?…])\s+")
_WORD_RE = re.compile(r"\w+")
SHORT_QUESTION_WORDS = 2
# Mots qui ne suffisent pas à faire un écho (« ¿Y tú? » ne reprend pas l'élève).
_FUNCTION_WORDS = frozenset(
    "y o a de del el la lo los las un una que por para tu te ti si no en con es eh ah".split()
)


def _strip_tags(sentence: str) -> str:
    stripped = _TAG_RE.sub("", sentence).strip()
    if stripped and stripped != sentence.strip() and stripped[-1] not in ".!?…":
        stripped += "."
    return stripped


class QuestionGuard:
    """Filtre phrase par phrase. `feed` reçoit des morceaux de texte et renvoie les phrases
    complètes à dire ; `flush` renvoie la fin. `text` est le texte final retenu.
    `student_text` (dernière réplique de l'élève) sert à repérer les questions écho."""

    def __init__(self, student_text: str = "") -> None:
        self._buffer = ""
        self._asked = False
        self._student_words = set(normalize(student_text))
        self._pending: str | None = None  # question courte en attente
        self._held: list[str] = []  # phrases dites après la question courte en attente
        self.kept: list[str] = []
        self.dropped: list[str] = []

    def _is_echo(self, question: str) -> bool:
        content = [w for w in normalize(question) if w not in _FUNCTION_WORDS]
        return bool(content) and all(w in self._student_words for w in content)

    def _say(self, sentences: list[str]) -> list[str]:
        self.kept += sentences
        return sentences

    def _accept(self, sentence: str) -> list[str]:
        sentence = sentence.strip()
        if not sentence:
            return []
        if self._asked:
            self.dropped.append(sentence)
            return []
        cleaned = _strip_tags(sentence)
        if not cleaned:
            self.dropped.append(sentence)
            return []
        if "?" not in cleaned:
            if self._pending is not None:
                self._held.append(cleaned)
                return []
            return self._say([cleaned])
        if len(_WORD_RE.findall(cleaned)) <= SHORT_QUESTION_WORDS:
            if self._is_echo(cleaned) or self._pending is not None:
                self.dropped.append(sentence)
            else:
                self._pending = cleaned
            return []
        # Vraie question : la question courte en attente est retirée.
        if self._pending is not None:
            self.dropped.append(self._pending)
            self._pending = None
        self._asked = True
        held, self._held = self._held, []
        return self._say([*held, cleaned])

    def feed(self, chunk: str) -> list[str]:
        self._buffer += chunk
        parts = _SENTENCE_END_RE.split(self._buffer)
        self._buffer = parts.pop()  # la dernière partie n'est peut-être pas finie
        out: list[str] = []
        for part in parts:
            out += self._accept(part)
        return out

    def flush(self) -> list[str]:
        rest, self._buffer = self._buffer, ""
        out = self._accept(rest)
        if self._pending is not None:
            # Fin du tour sans autre question : la question courte est LA question du tour ;
            # ce qui la suivait n'est pas dit (Profe finit sur sa question).
            out += self._say([self._pending])
            self.dropped += self._held
            self._pending, self._held, self._asked = None, [], True
        return out

    @property
    def text(self) -> str:
        return " ".join(self.kept)


def one_question(text: str, student_text: str = "") -> str:
    """Applique le garde-fou à un texte complet."""
    guard = QuestionGuard(student_text)
    guard.feed(text)
    guard.flush()
    return guard.text
