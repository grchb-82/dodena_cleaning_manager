"""The time of day, asked in one of many ways. It needs no language model and is always spoken."""
from datetime import datetime
import re

from .sentences import words

ASKED = (r"(?:wie spät(?: (?:ist es|es ist|haben wir(?: es)?|wir(?: es)? haben))|wie ?viel uhr(?: (?:ist es|es ist|haben wir(?: es)?|wir haben))?|"
         r"(?:welche|was für eine) uhrzeit(?: (?:ist(?: es)?|haben wir|es ist|wir haben))?|was ist (?:die|unsere) (?:aktuelle |genaue )?uhrzeit|"
         r"(?:die |die aktuelle |die genaue )?uhrzeit)")
TELL = r"(?:(?:kannst|könntest) du (?:mir |uns )?sagen|(?:sage?|nenne?|verrate?)(?: (?:mir|uns))?|weisst du)"
UNIMPORTANT = re.compile(r"\b(?:gerade|eigentlich|denn|genau|aktuell|momentan)\b ?")
# "Uhrzeit" alone is no question.
QUESTION = re.compile(rf"(?:und )?(?:{TELL} {ASKED}|(?!(?:die |die aktuelle |die genaue )?uhrzeit\Z){ASKED})")


def asks_for_time(text: str) -> bool:
    return QUESTION.fullmatch(UNIMPORTANT.sub("", words(text)).strip()) is not None


def told_time(now: datetime) -> str:
    """ "Es ist 21 Uhr 45." One o'clock is "ein Uhr"; a voice would make "eins Uhr" of the digit."""
    return f"Es ist {'ein' if now.hour == 1 else now.hour} Uhr{f' {now.minute}' if now.minute else ''}."
