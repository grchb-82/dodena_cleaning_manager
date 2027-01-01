"""Fixed German questions about appointments that need no language model."""
from datetime import date, timedelta
import re

from .dodena.values import WEEKDAYS
from .sentences import words

DAY_NAMES = {name.casefold(): number for number, name in enumerate(WEEKDAYS)}
DAY = (r"(?P<day>heute|morgen|übermorgen|(?:am |nächsten |diesen |kommenden )*(?:" + "|".join(DAY_NAMES) + r")|"
       r"(?:am |dieses |nächstes )?wochenende|(?:in )?(?:dieser|diese|der|die) woche|(?:in )?(?:nächster|nächste|der nächsten) woche)")
ENDING = r"(?: (?:an|los|vor|geplant|im kalender|auf dem plan|auf dem programm))+"
STILL = r"(?: (?:denn|alles|noch|so))*"
DAYS = tuple(re.compile(pattern) for pattern in (
    rf"was (?:steht|ist|haben wir|habe ich){STILL} {DAY}{STILL}{ENDING}",
    rf"was steht{STILL}{ENDING}",
    rf"was (?:haben wir|habe ich){STILL} {DAY} für termine",
    rf"(?:welche|was für) termine (?:haben wir|habe ich|gibt es|stehen){STILL} {DAY}(?: an)?",
    rf"(?:haben wir|habe ich|gibt es){STILL} {DAY}{STILL} (?:einen |keine )?(?:termine?|etwas vor|was vor)",
    rf"(?:meine |unsere |die )?termine (?:für |von )?{DAY}",
))
THE = r"(?:(?:der|die|das|den|unser|unsere|unseren|mein|meine|meinen|nächste|nächster|nächstes|nächsten|ein|eine) )*"
FIND = re.compile(
    rf"wann (?:ist|sind|kommt|kommen|wird|werden|haben wir|habe ich){STILL}(?: das nächste mal)?(?: wieder)? {THE}(?P<title>.+?)"
    r"(?: (?:wieder|abgeholt|geleert|abgefahren|dran|das nächste mal))*")
# Agreement to the question whether an appointment shall be entered.
ENTER = re.compile(r"(?:ja )?(?:(?:den |diesen )?(?:termin )?(?:eintragen|speichern)|"
                   r"(?:trage?|speichere?) (?:(?:das|es|ihn|den|den termin|diesen termin) )?(?:so )?(?:ein|ab)?)")
# "Wann ist Lukas nächster Zahnarzttermin": only "lukas" and "zahnarzt" have to be found.
UNIMPORTANT = re.compile(r"nächste[nrsm]?|termine?|beim?|vom|von|mit|für|zum|zur|im|am|in|der|die|das|den|dem|unsere?[nrsm]?|meine?[nrsm]?")
APPOINTMENT = re.compile(r"(?P<kind>[\w-]{3,}?)-?termine?")
OWN = re.compile(r"\b(?:ich|mein|meine|meinen)\b")
# "Mittwoch", "Mittwochabend", but not "Montagsrunde"
WEEKDAY = re.compile(rf"\b(?P<name>{'|'.join(DAY_NAMES)}|sonnabend)(?:früh|vormittag|mittag|nachmittag|abend|nacht)?\b")
OTHER_DAY = re.compile(r"\b(?:heute|morgen|übermorgen|wochenende)\b|\b\d{1,2}\.(?!\d)")


def span(day: str | None, today: date) -> tuple[date, int]:
    """First day and number of days."""
    if day is None or day == "heute":
        return today, 1
    if day in ("morgen", "übermorgen"):
        return today + timedelta(days=1 if day == "morgen" else 2), 1
    name = day.split()[-1]
    if name in DAY_NAMES:
        ahead = (DAY_NAMES[name] - today.weekday()) % 7
        return today + timedelta(days=ahead or (7 if "nächsten" in day else 0)), 1
    if name == "wochenende":
        start = today if today.weekday() >= 5 else today + timedelta(days=5 - today.weekday())
        if day.startswith("nächstes"):
            start += timedelta(days=7 - max(0, today.weekday() - 5))
        return start, 7 - start.weekday()
    monday = today - timedelta(days=today.weekday())
    if "nächste" in day:
        return monday + timedelta(days=7), 7
    return today, 7 - today.weekday()


def named_weekdays(text: str) -> set[int]:
    """Days of the week in a sentence; Monday is 0."""
    return {DAY_NAMES.get(match["name"], DAY_NAMES["samstag"]) for match in WEEKDAY.finditer(text.casefold())}


def names_other_day(text: str) -> bool:
    return OTHER_DAY.search(text.casefold()) is not None


def entered(text: str) -> bool:
    return ENTER.fullmatch(words(text)) is not None


def wanted_words(title: str) -> tuple[list[str], str]:
    """Words that an appointment must contain, and the spoken kind of appointment, for example "Zahnarzttermin"."""
    found, kind = [], ""
    for word in title.split():
        if UNIMPORTANT.fullmatch(word):
            kind = kind or ("Termin" if word.startswith("termin") else "")
        elif match := APPOINTMENT.fullmatch(word):
            found.append(match["kind"])
            kind = word.removesuffix("e").replace("-termin", "termin").capitalize()
        else:
            found.append(word)
    return found, kind


def calendar_question(text: str, today: date) -> tuple | None:
    """("days", first day, number, own) or ("find", title, own)."""
    sentence = words(text)
    for pattern in DAYS:
        if match := pattern.fullmatch(sentence):
            return "days", *span(match.groupdict().get("day"), today), bool(OWN.search(sentence))
    if match := FIND.fullmatch(sentence):
        return "find", match["title"], bool(OWN.search(sentence))
    return None
