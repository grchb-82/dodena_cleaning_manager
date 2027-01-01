"""Times of day and dates in a form that every voice reads correctly.

Some voices read "17:32 Uhr" as "siebzehn Uhr zweiunddreißig Uhr". "17 Uhr 32" has only one reading.
"""
import re

from .number_words import WORD, value
from .spoken_dates import spoken_dates

CLOCK = re.compile(r"(?<![\d:.,])(?P<hour>[01]?\d|2[0-4]):(?P<minute>[0-5]\d)(?![\d:])(?P<word> Uhr\b)?")
WITH_POINT = re.compile(r"(?<![\d:.,])(?P<hour>[01]?\d|2[0-4])\.(?P<minute>[0-5]\d)(?P<word> Uhr\b)")
# The language model writes "fünfzehn Uhr zweiundzwanzig Uhr".
TWICE = re.compile(rf"\b(?P<hour>{WORD}|\d{{1,2}}) Uhr (?P<minute>{WORD}|\d{{1,2}}) Uhr\b", re.IGNORECASE)
LONGEST = 4       # words of a time, which must not be torn apart while an answer is still being written


def spoken_times(text: str, *, complete: bool = True) -> str:
    """ "complete" is False as long as the answer is still being written."""
    def told(match: re.Match) -> str:
        minute = int(match["minute"])
        return f"{int(match['hour'])} Uhr{f' {minute}' if minute else ''}"

    def once(match: re.Match) -> str:
        known = value(match["hour"]) and value(match["minute"])
        return f"{match['hour']} Uhr {match['minute']}" if known else match[0]
    return spoken_dates(TWICE.sub(once, WITH_POINT.sub(told, CLOCK.sub(told, text))), complete=complete)
