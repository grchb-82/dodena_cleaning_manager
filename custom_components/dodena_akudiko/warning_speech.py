"""Official warnings as spoken sentences: on request, and once by themselves in every room when a warning is new."""
from __future__ import annotations

import asyncio
import logging
import re
import time

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import NIGHT_NAME
from .dodena.values import moment, plain
from .policy import Denied, roommates
from .refusal import Refusal
from .sentences import LONGEST, words
from .spoken_times import spoken_times

_LOGGER = logging.getLogger(__name__)
PAGE = "Warnungen"
LEVELS = {"extreme": "Extreme Warnung", "severe": "Schwere Warnung", "moderate": "Mittlere Warnung", "minor": "Geringe Warnung"}
AT_NIGHT = ("extreme",)              # these are read aloud during the night mode as well
MOST = 3                             # warnings in one answer
AFTER_TONE = 4.0                     # seconds; the device first plays its tone and opens the page
PATIENCE = 1800.0                    # seconds in which a busy device still gets to say it
NO_SOURCE = Refusal("Die Integration NINA ist in Home Assistant nicht eingerichtet.", "KEINE QUELLE")
NO_DATA = "Die amtlichen Warnungen kann ich gerade nicht abrufen."
NOTHING = "Es liegen keine Warnungen vor."

WARNING = r"(?:(?:unwetter|wetter|nina|katastrophen)?[ -]?warnung(?:en)?)"
# Everything else in the sentence has to be one of these words, otherwise it is about another warning.
FILL = frozenset("was welche welcher sind ist gibt es die der eine irgendwelche irgendeine aktuelle aktuellen aktuell amtliche amtlichen neue neuen gerade "
                 "heute hier bei uns für im in liegen liegt vor stehen steht an dann haben habe hat wir ich lies lese sag sage nenne mir uns noch "
                 "denn eigentlich momentan zurzeit draussen und wie lauten lautet genau bitte kannst du könntest vorlesen sagen nennen offen aktiv "
                 "zeige zeig vorhanden derzeit offizielle offiziellen".split())
ONLY_SHOW = re.compile(r"(?:kannst du |könntest du )?(?:zeige?|zeigen|öffne)\b")


def asks_for_warnings(text: str) -> bool:
    """Question about the official warnings. "Zeige mir die Warnungen" only opens the page."""
    if len(text) > LONGEST:
        return False
    sentence = words(text)
    rest, found = re.subn(rf"\b{WARNING}\b", " ", sentence)
    return bool(found) and not ONLY_SHOW.match(sentence) and FILL.issuperset(rest.split())


class SpokenWarnings:
    def __init__(self, nina):
        self.nina = nina
        self.m, self.c = nina.m, nina.c
        self.clock = time.monotonic
        self.waiting: dict[str, tuple[list[str], float]] = {}      # device -> new warnings and the end of the patience

    def sentence(self, key: str) -> str:
        """Kind, level and validity of one warning."""
        details = self.nina.details[key]
        expires = dt_util.parse_datetime(str(details.get("expires") or ""))
        title = plain(details.get("headline") or "", 120).rstrip(" .")
        until = f", gültig bis {moment(expires)}" if expires else ""
        return f"{LEVELS.get(self.nina.severity(key), 'Warnung')}: {title or 'ohne nähere Angaben'}{until}."

    def told(self, keys: list[str]) -> str:
        more = len(keys) - MOST
        rest = [f"Dazu {'kommt eine weitere' if more == 1 else f'kommen {more} weitere'}."] if more > 0 else []
        return " ".join([*(self.sentence(key) for key in keys[:MOST]), *rest])

    async def answer(self, pod: str, text: str) -> str | None:
        """Read the active warnings aloud and show them, or None if the sentence is about something else."""
        if not asks_for_warnings(text):
            return None
        self.c.verify_origin(pod)
        active = self.nina.active()
        if isinstance(active, str):
            return NO_SOURCE if active == self.nina.NO_SOURCE else NO_DATA
        if not active:
            return NOTHING
        await self.nina.read_all(active)
        try:
            await self.c.show_screen(pod, PAGE)
        except (Denied, HomeAssistantError, TimeoutError):
            _LOGGER.debug("The page with the warnings could not be opened")
        keys = self.nina.by_severity()
        return self.told(keys) if len(keys) == 1 else f"Es liegen {len(keys)} Warnungen vor. {self.told(keys)}"

    # By itself

    def begin(self, keys: list[str]) -> None:
        """New warnings that shall be read aloud once in every room."""
        for pod in self.c.options.get("pods", {}):
            before, _ = self.waiting.get(pod, ([], 0.0))
            self.waiting[pod] = [*before, *(key for key in keys if key not in before)], self.clock() + PATIENCE

    def deliver(self) -> None:
        """Speak what is waiting; a busy device gets it as soon as it is free. Of two in a room one speaks."""
        for pod in list(self.waiting):
            if pod not in self.waiting:
                continue
            keys, until = self.waiting[pod]
            others = roommates(self.c.options, pod)
            night = any(self.m.state(device, "switch", NIGHT_NAME) == "on" for device in (pod, *others))
            # A warning that is over meanwhile is left out.
            keys = [key for key in keys if key in self.nina.details and self.nina.allowed(pod, key)
                    and (not night or self.nina.severity(key) in AT_NIGHT)]
            if not keys or self.clock() > until or pod not in self.c.options.get("pods", {}):
                del self.waiting[pod]
                continue
            if not self.can_speak(pod):
                continue
            for device in (pod, *others):
                self.waiting.pop(device, None)
            self.c.hass.async_create_task(self.tell(pod, keys))

    def can_speak(self, pod: str) -> bool:
        return self.m.greeting.satellite(pod) is not None and self.m.quiet(pod)

    async def tell(self, pod: str, keys: list[str]) -> None:
        await self.speak(self.m.greeting.satellite(pod), f"Neue amtliche Warnung. {self.told(keys)}")

    async def speak(self, satellite: str, text: str) -> None:
        try:
            await asyncio.sleep(AFTER_TONE)
            await self.c.hass.services.async_call("assist_satellite", "announce", {
                "entity_id": satellite, "message": spoken_times(text), "preannounce": False}, blocking=True)
        except Exception as err:  # the tone and the page have announced it already
            _LOGGER.warning("A warning could not be read aloud: %s", type(err).__name__)
