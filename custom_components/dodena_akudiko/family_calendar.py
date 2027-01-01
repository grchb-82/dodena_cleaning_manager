"""Appointments of the released calendars: spoken, on the display, and new ones after a spoken yes."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
import logging
import re
import time

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .calendar_sentences import named_weekdays, names_other_day, wanted_words
from .const import CALENDAR_NAME, CALENDARS_OPTION, CONFIRMED, NEW_EVENTS_OPTION
from .dodena.values import WEEKDAYS, listing, plain, spoken_day, words
from .location import clean
from .nina import printable
from .periods import InvalidPeriod, PastDay, day_and_time, local_time
from .refusal import Refusal

_LOGGER = logging.getLogger(__name__)
DOMAIN = "calendar"
CREATE = 1                       # CalendarEntityFeature.CREATE_EVENT
REFRESH = 300.0                  # seconds between two readings for the display
TIMEOUT = 10
SHOWN_DAYS, MAX_SHOWN, MAX_TEXT = 7, 9, 250      # texts of the display; an ESPHome text accepts 255 bytes
SEARCH_DAYS, MAX_SPOKEN = 90, 8
CONFIRM_WITHIN = 60.0
USUAL_LENGTH, LONGEST = 60, 24 * 60       # minutes
ONE_BY_ONE = "Ich kann nur einen Termin auf einmal eintragen."
QUESTION = "Soll ich das eintragen?"
NO_CALENDAR = "In den AKUDIKO-Optionen ist noch kein Kalender ausgewählt."
NO_TARGET = Refusal("In den AKUDIKO-Optionen ist kein Kalender für neue Termine ausgewählt.", "KEIN KALENDER")
# Appointments of the waste collection seldom contain the word itself.
WASTE = {"müll", "müllabfuhr", "abfall", "mülltonne", "tonne"}
WASTE_TITLES = re.compile(r"müll|abfall|tonne|gelber sack|gelbe säcke|bio\b|papiersammlung|sperr")


@dataclass(frozen=True, order=True)
class Event:
    start: datetime
    end: datetime
    whole_day: bool
    title: str
    place: str = ""


@dataclass(frozen=True)
class Proposal:
    data: dict
    until: float
    text: str           # the whole question


def local(value: str) -> tuple[datetime, bool]:
    """Local time and whether it stands for a whole day."""
    if (day := dt_util.parse_date(value)) is not None:
        return midnight(day), True
    return dt_util.as_local(dt_util.parse_datetime(value, raise_on_error=True)), False


def midnight(day: date) -> datetime:
    return dt_util.start_of_local_day(day)


def spoken_time(stamp: datetime) -> str:
    return f"{stamp.hour} Uhr {stamp.minute}" if stamp.minute else f"{stamp.hour} Uhr"


def spoken_length(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    parts = [f"{hours} Stunden" if hours != 1 else "eine Stunde"] if hours else []
    return " ".join(parts + ([f"{rest} Minuten"] if rest or not hours else []))


class FamilyCalendar:
    question = QUESTION
    declined = "Nicht eingetragen."

    def __init__(self, management):
        self.m = management
        self.c = management.c
        self.clock = time.monotonic
        self.open: dict[str, Proposal] = {}        # device -> appointment that waits for its confirmation
        self.weekdays: dict[str, set[int]] = {}    # device -> days of the week that were said in this talk
        self.read_at: tuple | None = None          # time, day and sources of the last reading
        self.texts: list[str] = [""] * SHOWN_DAYS

    # Reading

    def configured(self) -> bool:
        """Whether there is a calendar at all, for everybody or for one person."""
        return bool(self.c.options.get(CALENDARS_OPTION)
                    or any(self.m.codes.own(person, "calendars") for person in self.m.codes.persons))

    def calendars(self) -> list[str]:
        return [entity for entity in self.c.options.get(CALENDARS_OPTION, []) if self.c.hass.states.get(entity)]

    def sources(self, pod: str, own: bool) -> tuple[list[str], str | None]:
        """Calendars for an answer. Personal ones need the code of their owner."""
        found, codes = self.calendars(), self.m.codes
        personal = codes.own(codes.person_at(pod), "calendars")
        if own and personal:
            if problem := codes.gate(pod):
                return [], problem
            self.m.private_talk.used.add(pod)
            found = [*found, *(entity for entity in personal if self.c.hass.states.get(entity))]
        return found, None if found else NO_CALENDAR

    async def events(self, calendars: list[str], first: date, days: int) -> list[Event]:
        """Appointments that touch the period, each only once."""
        start, end = midnight(first), midnight(first + timedelta(days=days))
        async with asyncio.timeout(TIMEOUT):
            answer = await self.c.hass.services.async_call(
                DOMAIN, "get_events", {"entity_id": calendars, "start_date_time": start, "end_date_time": end},
                blocking=True, return_response=True)
        found = set()
        for calendar in calendars:
            for event in (answer.get(calendar) or {}).get("events", []):
                try:
                    (begins, whole), (ends, _) = local(str(event["start"])), local(str(event["end"]))
                except (KeyError, ValueError):
                    continue
                if begins < end and (ends > start or begins >= start):
                    found.add(Event(begins, max(begins, ends), whole, plain(event.get("summary") or "Termin"),
                                    plain(event.get("location") or "", 60)))
        return sorted(found)

    @staticmethod
    def on(events: list[Event], day: date) -> list[Event]:
        """Appointments of one day; those for the whole day come first, a birthday before the holidays."""
        start, end = midnight(day), midnight(day + timedelta(days=1))
        return sorted((event for event in events if event.start < end and (event.end > start or event.start >= start)),
                      key=lambda event: (not event.whole_day, event.end - event.start if event.whole_day else timedelta(),
                                         event.start, event.end, event.title))

    # Speaking

    async def answer(self, pod: str, question: tuple) -> str | None:
        """Answer to a fixed question; None if the calendars do not contain what was asked."""
        if not self.configured():
            return None
        kind, *arguments, own = question
        # "Wann ist meine Wäsche fertig" is no question for a personal calendar and needs no code.
        own = own and (kind != "find" or self.m.codes.granted(pod) is not None)
        calendars, problem = self.sources(pod, own)
        if problem:
            return None if kind == "find" else problem
        self.c.verify_origin(pod)
        try:
            if kind == "find":
                return await self.find(calendars, arguments[0])
            first, days = arguments
            events = await self.events(calendars, first, days)
        except (HomeAssistantError, TimeoutError) as err:
            _LOGGER.warning("Calendars could not be read: %s", type(err).__name__)
            return "Der Kalender antwortet gerade nicht."
        parts = []
        for number in range(days):
            day = first + timedelta(days=number)
            if texts := [self.spoken(event, day) for event in self.on(events, day)]:
                more = f" und {len(texts) - MAX_SPOKEN} weitere" if len(texts) > MAX_SPOKEN else ""
                parts.append(f"{self.title(day)}: {'; '.join(texts[:MAX_SPOKEN])}{more}.")
        if parts:
            return " ".join(parts).replace("..", ".")
        last = first + timedelta(days=days - 1)
        return "Es stehen keine Termine an." if days > 1 else f"{self.title(last)} stehen keine Termine an."

    @staticmethod
    def title(day: date) -> str:
        text = spoken_day(day)
        return text[0].upper() + text[1:]

    @staticmethod
    def spoken(event: Event, day: date) -> str:
        if event.whole_day:
            last = event.end.date() - timedelta(days=1)
            return f"{event.title}, noch bis {last.day}.{last.month}." if last > day else event.title
        if event.start.date() < day:
            until = f"bis {spoken_time(event.end)}" if event.end.date() == day else "den ganzen Tag"
            return f"{until} {event.title}"
        return f"{spoken_time(event.start)} {event.title}{f', {event.place}' if event.place else ''}"

    async def find(self, calendars: list[str], title: str) -> str | None:
        """Next appointment whose title and place contain all words."""
        wanted, kind = wanted_words(title)
        if not wanted:
            return None
        today = dt_util.now().date()
        for event in await self.events(calendars, today, SEARCH_DAYS):
            if event.end <= dt_util.now() or not (
                    WASTE_TITLES.search(event.title.casefold()) if set(wanted) <= WASTE else self.contains(event, wanted)):
                continue
            day = spoken_day(max(event.start.date(), today))
            when = day if event.whole_day else f"{day} um {spoken_time(event.start)}"
            return f"{event.title} ist {when}.".replace("..", ".")
        return self.nothing_found(wanted, kind) if kind else None

    @staticmethod
    def contains(event: Event, wanted: list[str]) -> bool:
        """Every word is in the title or in the place, also "Annas" for "Anna"."""
        text = f"{event.title} {event.place}".casefold()
        return all(word in text or (len(word) > 3 and word.endswith("s") and word[:-1] in text) for word in wanted)

    def nothing_found(self, wanted: list[str], kind: str) -> str:
        """Only for a question that has named an appointment; everything else may be no matter of the calendar."""
        names = {state.name.casefold().split()[0]: state.name.split()[0] for state in self.c.hass.states.async_all("person")
                 if state.name.strip()}
        person = next((names[name] for word in wanted for name in (word, word.removesuffix("s")) if name in names), None)
        if kind == "Termin":
            return "Dazu finde ich keinen Termin."
        return f"Ich finde keinen {kind}{f' für {person}' if person else ''}."

    async def read(self, pod: str, start: str, end: str | None, search: str | None, own: bool) -> dict:
        """Appointments for the language model."""
        calendars, problem = self.sources(pod, own)
        if problem:
            return {"say": problem}
        first = local_time(start).date()
        # Here a time at the end only names its day.
        last = local_time(end).date() if end else first
        if not 0 <= (last - first).days <= 400:
            raise InvalidPeriod("invalid period")
        wanted = wanted_words(" ".join(words(search)))[0]
        rows = [{"title": event.title, "place": event.place, "date": f"{event.start:%Y-%m-%d}", "whole_day": event.whole_day,
                 **({} if event.whole_day else {"from": f"{event.start:%H:%M}", "to": f"{event.end:%H:%M}"})}
                for event in await self.events(calendars, first, (last - first).days + 1)
                if self.contains(event, wanted)]
        return {"appointments": rows[:60], "total": len(rows)}

    # New appointments

    def target(self) -> str | None:
        """Calendar for new appointments, if it accepts them."""
        entity = self.c.options.get(NEW_EVENTS_OPTION)
        state = self.c.hass.states.get(entity) if entity else None
        writable = state and int(state.attributes.get("supported_features") or 0) & CREATE
        return entity if writable else None

    def heard(self, pod: str, text: str) -> None:
        """Remember the day of the week until the appointment is complete; the title is often asked for later."""
        if found := named_weekdays(text):
            self.weekdays[pod] = found
        elif names_other_day(text) or not self.m.talk.answering(pod):
            self.weekdays.pop(pod, None)

    def other_weekday(self, pod: str, when: date) -> str | None:
        """Question if the language model has made another day of the week of what was said. It is asked only once."""
        said = self.weekdays.pop(pod, set())
        if not said or when.weekday() in said:
            return None
        return (f"Verstanden habe ich {listing([WEEKDAYS[number] for number in sorted(said)])}, der {when.day}.{when.month}. ist aber "
                f"ein {WEEKDAYS[when.weekday()]}. An welchem Tag soll der Termin sein?")

    async def propose(self, pod: str, title: str, day: str, begin: str | None, minutes: int | None, place: str | None) -> str:
        """Prepare an appointment and return the question."""
        self.c.verify_origin(pod)
        calendar = self.target()
        if calendar is None:
            return NO_TARGET
        name, where = plain(title or ""), plain(place or "", 60)
        when, at = day_and_time(day, begin)
        today = dt_util.now().date()
        length = self.length(minutes)
        if not name:
            return "Wie soll der Termin heißen?"
        if length is None:
            return "Ein Termin kann höchstens 24 Stunden dauern."
        if when < today:
            raise PastDay("day in the past")
        if when > today + timedelta(days=750):
            return "Diesen Termin kann ich nicht eintragen. Er muss in den nächsten zwei Jahren liegen."
        if question := self.other_weekday(pod, when):
            return question
        data = {"entity_id": calendar, "summary": name, **({"location": where} if where else {})}
        text = f"{name} {spoken_day(when)}"
        if (when - today).days >= 2:
            text = f"{name} am {WEEKDAYS[when.weekday()]}, {when.day}.{when.month}."
        others = []
        if at is None:
            data |= {"start_date": when.isoformat(), "end_date": (when + timedelta(days=1)).isoformat()}
            text += ", ganztägig"
        else:
            start = datetime.combine(when, at, dt_util.get_default_time_zone())
            end = dt_util.as_local(dt_util.as_utc(start) + timedelta(minutes=length))
            if start <= dt_util.now():
                return "Diese Uhrzeit ist schon vorbei."
            data |= {"start_date_time": start, "end_date_time": end}
            text += f" um {spoken_time(start)}, {spoken_length(length)}"
            others = [event.title for event in await self.events([calendar], when, 1)
                      if not event.whole_day and event.start < end and event.end > start]
        warning = f"Zu dieser Zeit steht schon {listing(others[:3])} im Kalender. " if others else ""
        question = f"{warning}{text}{f', {where}' if where else ''}. {QUESTION}".replace("..", ".")
        if (first := self.asked(pod)) is None:
            self.open[pod] = Proposal(data, self.clock() + CONFIRM_WITHIN, question)
        elif self.open[pod].data != data and not first.startswith(ONE_BY_ONE):
            # The model may repeat its call; only another appointment has to wait.
            self.open[pod] = replace(self.open[pod], text=f"{ONE_BY_ONE} {first}")
        return self.open[pod].text

    @staticmethod
    def length(minutes: object) -> int | None:
        """Duration in minutes, or None if it is too long. Without a usable duration it is an hour."""
        try:
            value = round(float(minutes))
        except (TypeError, ValueError, OverflowError):
            return USUAL_LENGTH
        return USUAL_LENGTH if value <= 0 else value if value <= LONGEST else None

    def asked(self, pod: str) -> str | None:
        """The whole question that waits for an answer."""
        return self.open[pod].text if self.pending(pod) else None

    def pending(self, pod: str) -> bool:
        proposal = self.open.get(pod)
        if proposal and self.clock() > proposal.until:
            del self.open[pod]
            return False
        return proposal is not None

    def discard(self, pod: str) -> None:
        self.open.pop(pod, None)

    async def confirm(self, pod: str) -> str:
        proposal = self.open.pop(pod)
        self.c.verify_origin(pod)
        if self.target() != proposal.data["entity_id"]:
            return NO_TARGET
        try:
            async with asyncio.timeout(TIMEOUT):
                await self.c.hass.services.async_call(DOMAIN, "create_event", proposal.data, blocking=True)
        except (HomeAssistantError, ValueError) as err:
            # Without the message, because it can contain the appointment.
            _LOGGER.warning("An appointment was not accepted by the calendar: %s", type(err).__name__)
            return Refusal("Der Kalender hat den Termin nicht angenommen.", "KALENDERFEHLER")
        except TimeoutError:
            return "Es ist unklar, ob der Termin eingetragen wurde. Bitte im Kalender nachsehen."
        self.read_at = None
        return CONFIRMED

    # Display

    async def update(self) -> None:
        """Write one text for each of the next seven days."""
        pods = [pod for pod in self.c.options.get("pods", {}) if self.m.offers(pod, "text", CALENDAR_NAME.format(1))]
        if not pods:
            return
        calendars, today, now = self.calendars(), dt_util.now().date(), self.clock()
        known = self.read_at
        if known is None or now - known[0] >= REFRESH or known[1:] != (today, calendars):
            self.read_at = now, today, calendars
            try:
                events = await self.events(calendars, today, SHOWN_DAYS) if calendars else []
                self.texts = [self.text(events, today + timedelta(days=number)) if calendars else "!KEIN KALENDER"
                              for number in range(SHOWN_DAYS)]
            except (HomeAssistantError, TimeoutError, ValueError):
                _LOGGER.debug("Calendars could not be read")
                if known is None or known[1:] != (today, calendars):
                    self.texts = ["!KEINE DATEN"] * SHOWN_DAYS
        for pod in pods:
            for number, text in enumerate(self.texts, 1):
                await self.m.sync_text(pod, CALENDAR_NAME.format(number), text)

    def text(self, events: list[Event], day: date) -> str:
        """Format described in calendar.h."""
        found = self.on(events, day)
        shown = found[-MAX_SHOWN:] if day == dt_util.now().date() and len(found) > MAX_SHOWN else found[:MAX_SHOWN]
        head = f"{day:%d.%m.},{day.weekday()},{len(found)}"
        while True:
            for length in range(26, 7, -2):
                text = ";".join((head, *(self.entry(event, day, length) for event in shown)))
                if len(text.encode()) <= MAX_TEXT:
                    return text
            shown = shown[:-1]

    @staticmethod
    def entry(event: Event, day: date, length: int) -> str:
        start, end = midnight(day), midnight(day + timedelta(days=1))
        title = clean(printable(event.title).replace(",", " "), length)
        if event.whole_day:
            last = event.end.date() - timedelta(days=1)
            return f",,{title},{f'BIS {last:%d.%m.}' if last > event.start.date() else ''}"
        first = 0 if event.start <= start else event.start.hour * 60 + event.start.minute
        until = 1440 if event.end >= end else event.end.hour * 60 + event.end.minute
        return f"{first},{until},{title},{clean(printable(event.place).replace(',', ' '), length)}"
