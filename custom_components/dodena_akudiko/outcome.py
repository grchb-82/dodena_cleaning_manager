"""What finally became of a spoken request that the language model works on.

The model sometimes picks a wrong tool first. A refused step is therefore no
refusal of the request yet; that is decided with the answer of the model.
"""
from dataclasses import dataclass
from difflib import SequenceMatcher
import re

from .const import CONFIRMED, DENIED, UNCLEAR
from .refusal import NO_DATA

# What belongs to the tools of the model and not into a room: "Operation add oder list?", "media_player.tv"
TOOL_WORD = r"(?:add|list|delete(?:_all)?|set_\w+|turn_o(?:n|ff)|status|comes_home|leaves_home)"
INTERNAL = re.compile(rf"\boperation {TOOL_WORD}\b|\b{TOOL_WORD} (?:oder|und|or) (?:operation )?{TOOL_WORD}\b|\bakudiko_[a-z]+\b|"
                      r"\bentity[_ ]id\b|\b[a-z]+(?:_[a-z]+)?\.[a-z0-9]+_[a-z0-9_]+\b", re.IGNORECASE)
REMIND_WHAT = "Woran soll ich erinnern, und wann?"
SAY_AGAIN = "Das habe ich nicht verstanden. Sage es bitte noch einmal anders."
ASKED_AGAIN = re.compile(r"\s*meinst du\b.*\?\s*$", re.IGNORECASE | re.DOTALL)
MARKERS = (DENIED, CONFIRMED, UNCLEAR)
WRITTEN = re.compile(r"\bAKUDIKO_\w*")


def without_internals(speech: str, text: str) -> str:
    """The answer of the model, or a question in plain German if it contains words of its tools."""
    if marker_of(speech) or not INTERNAL.search(speech):
        return speech
    return REMIND_WHAT if re.search(r"erinner", text, re.IGNORECASE) else SAY_AGAIN


def marker_of(speech: str | None) -> str | None:
    """Marker in an answer. The model sometimes misspells one, for example AKUDIKO_DENIKO; then the most similar one is meant."""
    written = WRITTEN.findall(speech or "")
    exact = next((marker for marker in MARKERS if marker in written), None)
    return exact or (max(MARKERS, key=lambda marker: SequenceMatcher(None, written[0], marker).ratio()) if written else None)


@dataclass
class Steps:
    failed: bool = False      # some step was not carried out
    refused: bool = False     # and that by the rules of AKUDIKO, not only by the model
    done: bool = False
    notice: str = ""          # reason of the last refusal
    told: str = ""            # sentence of a tool that the model should have passed on


class Outcomes:
    def __init__(self):
        self.open: dict[str, Steps] = {}      # device -> steps of the request in progress

    def begin(self, pod: str | None) -> None:
        self.open[pod] = Steps()

    def refused(self, pod: str | None, notice: str = "", *, by_rule: bool = True) -> bool:
        """Note a refusal. False if nobody waits for the answer, e.g. with another agent."""
        if (steps := self.open.get(pod)) is None:
            return False
        steps.failed = True
        if by_rule:
            steps.refused, steps.notice = True, notice
        return True

    def done(self, pod: str | None) -> None:
        if (steps := self.open.get(pod)) is not None:
            steps.done = True

    def told(self, pod: str | None, sentence: str | None) -> None:
        if sentence and (steps := self.open.get(pod)) is not None:
            steps.told = sentence

    def unknown(self, pod: str | None, speech: str | None) -> bool:
        """Whether the model has found nothing for a question, without a refusal by the rules."""
        steps = self.open.get(pod)
        return (steps is not None and not steps.refused and not steps.done
                and ((speech or "").strip() == NO_DATA or marker_of(speech) in (DENIED, CONFIRMED)))

    def end(self, pod: str | None, speech: str | None, question: bool = False) -> tuple[str | None, str]:
        """Answer for the device and the reason of a refusal.

        A refused request is never confirmed, and neither is one for which nothing was
        carried out. A marker is never read aloud, and a question without data is no
        refusal. Without data and without a question the sentence was probably misheard.
        """
        steps = self.open.pop(pod, Steps())
        marker = marker_of(speech)
        # A tone is no answer to a question, unless something was carried out.
        if marker == CONFIRMED and steps.told and not steps.done and not steps.failed:
            return steps.told, ""
        if marker == CONFIRMED and not steps.done:
            marker = DENIED if steps.failed or question else UNCLEAR
        if not question and not steps.done and (speech or "").strip() == NO_DATA:
            marker = UNCLEAR
        if marker == UNCLEAR and steps.refused:
            marker = DENIED
        if marker == DENIED:
            return (NO_DATA, "") if question and not steps.refused else (DENIED, steps.notice)
        return marker or speech, ""
