"""Quiet mode ("Ruhemodus") of chosen devices, for example in the rooms of the children.

It lasts for some hours of the day, as long as an entity is on, or both. Meanwhile a new official warning
neither sounds nor opens its page there, unless it is extreme. Alerts of the house are not affected.
The captain and Number One can change it by voice; that holds until the running or the next quiet time is over.
"""
from __future__ import annotations

from datetime import datetime, time
import re

from homeassistant.util import dt as dt_util

from .const import QUIET_OPTION
from .refusal import Refusal
from .sentences import words

MODE = r"(?:(?:der|den|die) )?(?:kinder ?-?)?ruhe-?modus(?: (?:der|für die) kinder)?"
ON = r"(?:an|ein|einschalten|anschalten|aktivieren|starten|beginnen)"
OFF = r"(?:aus|ab|ausschalten|abschalten|deaktivieren|beenden|aufheben|abbrechen|stoppen)"
START = tuple(re.compile(pattern) for pattern in (
    rf"(?:(?:mache?|schalte?|stelle?) )?{MODE} {ON}", rf"(?:aktiviere?|starte?|beginne?) {MODE}"))
END = tuple(re.compile(pattern) for pattern in (
    rf"(?:(?:mache?|schalte?|stelle?) )?{MODE} {OFF}", rf"(?:deaktiviere?|beende?|stoppe?) {MODE}", rf"hebe? {MODE} auf", rf"brich {MODE} ab"))
STATUS = re.compile(rf"(?:ist|läuft|gilt) (?:gerade |noch )?{MODE}(?: (?:gerade|noch|an|aktiv|aus|eingeschaltet))*")
NOT_SET_UP = Refusal("In den AKUDIKO-Optionen ist noch kein Ruhemodus eingerichtet.", "NICHT EINGERICHTET")


def quiet_command(text: str) -> str | None:
    """"on", "off", "status", or None for any other sentence."""
    sentence = words(text)
    for command, patterns in ("on", START), ("off", END), ("status", (STATUS,)):
        if any(pattern.fullmatch(sentence) for pattern in patterns):
            return command
    return None


def within(now: time, begin: time, end: time) -> bool:
    """Whether a time lies in a period that may go beyond midnight."""
    return begin <= now < end if begin <= end else now >= begin or now < end


class QuietTime:
    def __init__(self, management):
        self.m = management
        self.c = management.c
        self.changed: bool | None = None      # by voice; None leaves it to the settings
        self.entity_on = False                # last known state; an unavailable entity changes nothing
        self.scheduled_before = False

    @property
    def options(self) -> dict:
        return self.c.options.get(QUIET_OPTION, {})

    def devices(self) -> list[str]:
        return [pod for pod in self.options.get("devices", []) if pod in self.c.options.get("pods", {})]

    def active(self, pod: str) -> bool:
        return pod in self.devices() and self.running()

    def running(self) -> bool:
        scheduled = self.update()
        return scheduled if self.changed is None else self.changed

    def update(self) -> bool:
        """Whether the settings say that it is quiet time; at its end a change by voice is over, too."""
        scheduled = self.scheduled(dt_util.now())
        if self.scheduled_before and not scheduled:
            self.changed = None
        self.scheduled_before = scheduled
        return scheduled

    def scheduled(self, now: datetime) -> bool:
        options = self.options
        begin, end = (dt_util.parse_time(options.get(key) or "") for key in ("from", "to"))
        state = self.c.hass.states.get(options["entity"]) if options.get("entity") else None
        if state and state.state not in ("unknown", "unavailable"):
            self.entity_on = state.state == "on"
        by_entity = bool(options.get("entity")) and self.entity_on
        return by_entity or begin is not None and end is not None and begin != end and within(now.time(), begin, end)

    async def answer(self, pod: str, text: str) -> str | None:
        """Change or tell the quiet time; None if the sentence is about something else."""
        if (command := quiet_command(text)) is None:
            return None
        self.c.verify_origin(pod)
        if not self.devices():
            return NOT_SET_UP
        if command == "status":
            return f"Der Ruhemodus ist {'an' if self.running() else 'aus'}."
        if problem := self.m.crew.forbidden(pod):
            return problem
        wanted, scheduled = command == "on", self.update()
        # Back to what the settings say needs no exception.
        self.changed = None if wanted == scheduled else wanted
        if wanted:
            return "Der Ruhemodus ist an."
        return f"Der Ruhemodus ist auf allen AKUDIKOs aus.{' Beim nächsten Mal beginnt er wieder von selbst.' if scheduled else ''}"
