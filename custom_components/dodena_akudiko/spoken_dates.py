"""Dates in a form that every voice reads correctly: "am 7.1." becomes "am siebten Januar".

Some voices read "7.1." as "sieben Punkt erste".
"""
import re

from .dodena.values import WEEKDAYS
from .number_words import DAYS, MONTHS

ORDINALS = {number: word.removesuffix("en") for word, number in reversed(DAYS.items())}     # 7 -> "siebt"
DATE = re.compile(r"(?<![\w.,:/-])(?P<day>0?[1-9]|[12]\d|3[01])\.(?P<month>0?[1-9]|1[0-2])\.(?P<year>\d{4})?(?![\d.])")
# The word before the date, perhaps with a day of the week between them
BEFORE = re.compile(rf"(?:(?P<word>\w+)\s+)?(?P<weekday>(?:{'|'.join(WEEKDAYS)}),?\s+)?\Z")
NO_DATE = {"version", "firmware", "integration", "kapitel", "abschnitt", "punkt", "nummer"}
COMPLETE = {"am", "vom", "zum", "beim", "dem", "den"}               # "am siebten Januar"
ARTICLES = {"ab": "dem ", "seit": "dem ", "nach": "dem ", "vor": "dem ", "von": "dem ", "bis": "zum ", "für": "den "}
IN_A_ROW = re.compile(r"\b(?:am|vom|zum|ab|bis|den|dem)\b(?:[^.!?]|(?<=\d)\.)*\b(?:und|oder|sowie)\s+\Z")
GOES_ON = re.compile(r"\s*\S")


def spoken_dates(text: str, *, complete: bool = True) -> str:
    """In a text that is still being written the last date has to wait for what follows it."""
    def told(match: re.Match) -> str:
        before, after = text[:match.start()], text[match.end():]
        around = BEFORE.search(before)
        word, weekday = (around["word"] or "").casefold(), around["weekday"]
        if word in NO_DATE or not complete and not GOES_ON.match(after):
            return match[0]
        name = f"{MONTHS[int(match['month']) - 1].capitalize()}{f' {match['year']}' if match['year'] else ''}"
        # The point may have ended the sentence as well.
        end = "" if match["year"] else "." if not after.strip() or re.match(r"\s+[A-ZÄÖÜ]", after) else ""
        return f"{inflected(ORDINALS[int(match['day'])], word, weekday, before)} {name}{end}"
    return DATE.sub(told, text)


def inflected(ordinal: str, word: str, weekday: str | None, before: str) -> str:
    """ "siebter", "der siebte", "am siebten", "am Donnerstag, dem siebten"."""
    if word == "der" and not weekday:
        return f"{ordinal}e"
    if word in COMPLETE or word in ARTICLES:
        article = ("den " if word in ("bis", "den", "für") else "dem ") if weekday else ARTICLES.get(word, "")
        return f"{article}{ordinal}en"
    return f"{ordinal}en" if IN_A_ROW.search(before) else f"{ordinal}er"
