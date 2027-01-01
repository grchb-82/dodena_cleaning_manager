"""When a device listens again without a wake word: only after a question that needs an answer.

A television or other people in the room must not keep the microphone open. An offer such as "Kann ich
noch etwas tun?" is therefore no question, and after a few questions in a row the wake word is needed again.
"""
from __future__ import annotations

import re
import time

from .sentences import words

ANSWER_WITHIN = 30.0       # seconds in which a sentence may be the answer; the question itself takes a part of them
MOST_QUESTIONS = 2         # in a row that open the microphone
SENTENCE_BEFORE = re.compile(r".*[.!?:](?=\s)", re.DOTALL)
OFFER = re.compile(r"\b(?:kann|darf|soll|könnte) ich\b.*\b(?:helfen|behilflich|für dich tun)\b|"
                   r"\b(?:kann|darf|soll|könnte) ich (?:dir |ihnen |euch )?(?:sonst |noch )+(?:et)?was\b|"
                   r"\b(?:brauchst|möchtest|willst|hast|benötigst) du (?:sonst |noch )+(?:(?:et)?was|mehr|weitere|(?:eine )?fragen?|hilfe)\b|"
                   r"\bgibt es (?:sonst |noch )+(?:et)?was\b|^(?:sonst |noch )+(?:et)?was\b|"
                   r"\bmehr (?:darüber|dazu) (?:wissen|hören|erfahren|erzählen)\b")
END = re.compile(r"(?:nein[, ]+)?(?:(?:vielen )?dank|danke(?: schön| dir| sehr)?|stopp?|ende|schluss|abbrechen|abbruch|nein|keine[nrs]?|"
                 r"das (?:wars|war es|war s|ist alles)(?: schon)?|nichts(?: mehr| weiter)?|egal|vergiss es)(?: (?:akudiko|computer))?")


POLITE = re.compile(r"(?:ok|okay|gut|super|prima|alles klar|hallo|guten (?:morgen|tag|abend)|gute nacht|tschüss)(?: (?:akudiko|computer))?")


def only_polite(text: str) -> bool:
    """Words for which nothing has to be carried out, so that a tone is answer enough."""
    return ends(text) or POLITE.fullmatch(words(text)) is not None


def ends(text: str) -> bool:
    """"Danke", "Abbrechen" and the like."""
    return END.fullmatch(words(text)) is not None


def asks(speech: str | None) -> bool:
    """Whether the answer ends with a question that somebody has to answer."""
    text = (speech or "").strip()
    return text.endswith("?") and not OFFER.search(words(SENTENCE_BEFORE.sub("", text, count=1)))


class Talk:
    def __init__(self, management):
        self.m = management
        self.clock = time.monotonic
        self.questions: dict[str, tuple[float, int, str]] = {}   # device -> time, number in a row and text of the last question
        self.answers: dict[str, str] = {}                        # device -> question that the present sentence answers

    def clear(self) -> None:
        self.questions.clear()
        self.answers.clear()

    def begin(self, pod: str) -> None:
        """A new sentence: is it an answer?"""
        self.answers.pop(pod, None)
        if pod in self.questions:
            asked, _, question = self.questions[pod]
            if self.clock() - asked <= ANSWER_WITHIN:
                self.answers[pod] = question
            else:
                del self.questions[pod]

    def answering(self, pod: str) -> bool:
        """Whether the present sentence came without a wake word."""
        return pod in self.answers

    def goes_on(self, pod: str, speech: str | None, *, required: bool) -> bool:
        """Whether the device shall listen after this answer; "required" is a question that nothing goes on without."""
        if not required and not asks(speech):
            self.questions.pop(pod, None)
            return False
        number = 0 if required else self.questions[pod][1] + 1 if pod in self.questions else 1
        if number > MOST_QUESTIONS:
            self.questions.pop(pod, None)
            return False
        self.questions[pod] = self.clock(), number, speech or ""
        return True

    def ended(self, pod: str, text: str) -> bool:
        """"Danke" or "Stopp" instead of an answer."""
        return self.answering(pod) and ends(text)
