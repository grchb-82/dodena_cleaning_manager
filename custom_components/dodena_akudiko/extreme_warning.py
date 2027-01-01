"""An extreme official warning starts the red alert.

First every room hears what it is about, because nothing is read aloud during an alert. Then the alert begins on
all devices, also where nobody could be told. After the alert the warning is read once more.
"""
from __future__ import annotations

import asyncio
import logging

from .policy import Denied, roommates

_LOGGER = logging.getLogger(__name__)
EXTREME = "extreme"
LONGEST_SPEECH = 45.0      # seconds; the alert waits no longer for a device that is still speaking


class ExtremeWarning:
    def __init__(self, nina):
        self.nina = nina
        self.m, self.c = nina.m, nina.c
        self.known: set[tuple[str, str]] | None = None  # sender and title of the extreme ones at the last reading
        self.again: list[str] = []                     # warnings that are read once more after the alert
        self.task: asyncio.Task | None = None

    def found(self, new: set[str]) -> list[str]:
        """Extreme warnings that start an alert. An update of a known one has another ID, but is no reason for another
        alert. One whose details came late counts as well, except right after the start of Home Assistant."""
        active = {key: self.title(key) for key in self.nina.details if self.nina.severity(key) == EXTREME}
        before, self.known = self.known, set(active.values())
        return [key for key, title in active.items() if (key in new if before is None else title not in before)]

    def title(self, key: str) -> tuple[str, str]:
        details = self.nina.details[key]
        return str(details.get("sender") or ""), str(details.get("headline") or key)

    def start(self, extreme: list[str], new: list[str]) -> None:
        """Tell the extreme warnings and start the alert; all new ones follow after it."""
        self.again += [key for key in new if key not in self.again]
        # The speech takes longer than the regular updates may wait. Changed options must not stop the task.
        self.task = self.c.hass.async_create_task(self.run(extreme))

    async def run(self, extreme: list[str]) -> None:
        try:
            async with asyncio.timeout(LONGEST_SPEECH):
                await asyncio.gather(*(self.nina.speech.tell(pod, extreme) for pod in self.speakers()), return_exceptions=True)
        except TimeoutError:
            _LOGGER.debug("The alert did not wait for the end of a warning")
        try:
            await self.m.broadcast("Rot")
        except Denied as err:
            _LOGGER.warning("An extreme warning could not start the red alert: %s", err)
        finally:
            self.task = None

    def speakers(self) -> list[str]:
        """One free device of every room."""
        chosen: list[str] = []
        for pod in self.c.options.get("pods", {}):
            if not set(roommates(self.c.options, pod)) & set(chosen) and self.nina.speech.can_speak(pod):
                chosen.append(pod)
        return chosen

    def update(self) -> None:
        """Once the alert is over, the warnings wait for free devices like all others."""
        if self.again and self.task is None and not self.m.alert_active():
            again, self.again = self.again, []
            self.nina.speech.begin(again)
