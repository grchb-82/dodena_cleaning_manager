"""Official warnings of the NINA integration for the display of the devices.

Every new warning is announced once on all devices, except where the quiet mode
is on. An extreme one is announced everywhere and starts the red alert. The announced ones are
stored, so that a restart of Home Assistant does not repeat them.
"""
import asyncio
import logging
import unicodedata

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import ANNOUNCE_OPTION, DOMAIN, WARNING_BUTTON_NAME, WARNINGS_NAME
from .extreme_warning import EXTREME, ExtremeWarning
from .location import clean
from .warning_speech import SpokenWarnings

_LOGGER = logging.getLogger(__name__)
PLATFORM, DETAILS = "nina", "get_details"
SEVERITIES = ("extreme", "severe", "moderate", "minor", "unknown")   # transferred as LETTERS
LETTERS = dict(zip(SEVERITIES, "esmiu"))
ANNOUNCE_FROM = SEVERITIES[3::-1]      # choices of the option, "minor" announces everything
MAX_WARNINGS = 3
MAX_TEXT = 250                         # bytes; an ESPHome text accepts 255
NO_SOURCE, NO_DATA = "!Keine Quelle", "!Keine Daten"


def printable(text) -> str:
    """Only characters the display can show: "é" becomes "e", quotation marks disappear."""
    return "".join(char if char in "äöüÄÖÜß–" else unicodedata.normalize("NFKD", char).encode("ascii", "ignore").decode()
                   for char in str(text or ""))


class Nina:
    NO_SOURCE = NO_SOURCE

    def __init__(self, management):
        self.m = management
        self.c = management.c
        self.store = Store(self.c.hass, 1, f"{DOMAIN}.warnings")
        self.announced: set[str] | None = None    # None until read from the store
        self.details: dict[str, dict] = {}        # warning -> details
        self.speech = SpokenWarnings(self)
        self.extreme = ExtremeWarning(self)

    async def update(self):
        found = self.active()
        if isinstance(found, str):
            return await self.show(found)
        await self.read_all(found)
        order = self.by_severity()
        await self.show(self.text(order))
        await self.announce(set(order))
        self.extreme.update()
        self.speech.deliver()

    async def read_all(self, found: dict[str, str]) -> None:
        """Details of the active warnings; those of the others are forgotten."""
        self.details = {key: self.details.get(key) or await self.read(entity) for key, entity in found.items()}

    def by_severity(self) -> list[str]:
        """Active warnings, the most severe one first."""
        return sorted(self.details, key=lambda key: SEVERITIES.index(self.severity(key)))

    def active(self) -> dict[str, str] | str:
        """Active warnings with their entity, or the reason why there is no information."""
        entities = [entity.entity_id for entity in er.async_get(self.c.hass).entities.values()
                    if entity.platform == PLATFORM and entity.domain == "binary_sensor" and not entity.disabled_by]
        if not entities:
            return NO_SOURCE
        states = [state for entity in entities if (state := self.c.hass.states.get(entity))
                  and state.state in ("on", "off")]
        if not states:
            return NO_DATA
        # The same warning may be valid for several regions.
        return {str(state.attributes.get("id") or state.entity_id): state.entity_id
                for state in states if state.state == "on"}

    async def read(self, entity_id) -> dict:
        """Details of a warning; older versions of NINA offer them as attributes."""
        if self.c.hass.services.has_service(PLATFORM, DETAILS):
            try:
                answer = await self.c.hass.services.async_call(
                    PLATFORM, DETAILS, {"entity_id": entity_id}, blocking=True, return_response=True)
                if details := answer.get(entity_id):
                    return dict(details)
            except (HomeAssistantError, AttributeError):
                _LOGGER.debug("Details of a warning unavailable")
        state = self.c.hass.states.get(entity_id)
        return dict(state.attributes) if state and "headline" in state.attributes else {}

    def severity(self, key) -> str:
        value = str(self.details[key].get("severity") or "").lower()
        return value if value in SEVERITIES else "unknown"

    def text(self, keys: list[str]) -> str:
        """Format described in warnings.h."""
        shown = keys[:MAX_WARNINGS]
        for length in range(80, 0, -4):
            text = "|".join((str(min(len(keys), 99)), *(self.entry(key, length) for key in shown)))
            if len(text.encode()) <= MAX_TEXT:
                break
        return text

    def entry(self, key, length) -> str:
        details = self.details[key]
        expires = dt_util.parse_datetime(str(details.get("expires") or ""))
        until = dt_util.as_local(expires).strftime("%d.%m. %H:%M") if expires else ""
        return ";".join((LETTERS[self.severity(key)], until, clean(printable(details.get("sender")), 24),
                         clean(printable(details.get("headline")) or "Warnung", length)))

    async def show(self, text: str):
        for pod in self.c.options.get("pods", {}):
            await self.m.sync_text(pod, WARNINGS_NAME, text)

    async def announce(self, active: set[str]):
        if self.announced is None:
            self.announced = set((await self.store.async_load() or {}).get("announced", []))
        new = active - self.announced
        extreme = self.extreme.found(new)
        if active != self.announced:
            # Stored first: rather no announcement than one that is repeated forever.
            self.announced = active
            await self.store.async_save({"announced": sorted(active)})
        if relevant := [key for key in self.by_severity() if key in extreme or key in new and self.relevant(key)]:
            if extreme:
                self.extreme.start(extreme, relevant)
            else:
                self.speech.begin(relevant)
            await asyncio.gather(*(self.press(pod) for pod in self.c.options.get("pods", {})
                                   if any(self.allowed(pod, key) for key in relevant)))

    def relevant(self, key) -> bool:
        lowest = self.c.options.get(ANNOUNCE_OPTION, ANNOUNCE_FROM[0])
        severity = self.severity(key)
        return severity == "unknown" or SEVERITIES.index(severity) <= SEVERITIES.index(lowest)

    def allowed(self, pod, key) -> bool:
        """In the quiet mode only an extreme warning may sound and open its page."""
        return not self.m.quiet_time.active(pod) or self.severity(key) == EXTREME

    async def press(self, pod):
        try:
            await self.m.set_pod_entity(pod, "button", WARNING_BUTTON_NAME, "press")
        except Exception:
            _LOGGER.debug("A device could not announce the warning")
