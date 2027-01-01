"""DODENA KATHARCH: when rooms were cleaned, and start of a cleaning."""
from __future__ import annotations

import asyncio
import logging

from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util

from ..const import CONFIRMED
from ..policy import Denied
from ..refusal import Refusal
from .robots import Robots
from .source import Source
from .values import by_device, listing, moment

_LOGGER = logging.getLogger(__name__)
ROOM_MODEL = "Cleaning room"
ALL_ROOMS = "alle"
MODES = {"saugen": "sweeping", "wischen": "mopping", "saugen und wischen": "sweeping_and_mopping"}
WAIT = 8    # seconds; a longer preparation goes on in the background
SUPPLIES = ("fresh_water", "dirty_water", "dust_bag", "detergent", "filter", "main_brush", "side_brush", "mop_pad",
            "tank_filter", "silver_ion", "sensor_dirty", "wheel", "washboard_cleaning", "water_outlet_filter")


class Katharch(Source):
    key = "katharch"
    title = "DODENA KATHARCH"
    topics = "robot vacuum: when it cleans or has cleaned which room, and its maintenance; no duties of the family"
    domain = "dodena_cleaning_manager"
    keys = ("last_vacuum", "last_mop", "last_success", "due", "due_at", "vacuum_due_at", "mop_due_at", "pending",
            "immediate", "active", "running_room_names", "waiting_room_names", "review_room_names",
            "robot_operational_problem", "robot_maintenance_advisory", *(f"{name}_percent" for name in SUPPLIES))

    def __init__(self, management):
        super().__init__(management)
        self.robots = Robots(self)

    async def read(self, about: str | None = None) -> dict:
        """The orders of the robots come first. Their own values carry only the name of the robot and no room."""
        found = await super().read(about)
        return {**found, "facts": [*self.robots.facts(), *found["facts"]]}

    def rooms(self) -> dict[str, dr.DeviceEntry]:
        """Cleaning rooms by their device ID."""
        return {value.device_id: device for value in self.values()
                if (device := dr.async_get(self.hass).async_get(value.device_id)) and device.model == ROOM_MODEL}

    def room(self, name: str) -> dr.DeviceEntry | None:
        """The room is named like in KATHARCH or like its area."""
        areas = ar.async_get(self.hass)
        found = []
        for device in self.rooms().values():
            area = areas.async_get_area(device.area_id) if device.area_id else None
            names = {device.name_by_user or device.name, area.name if area else None}
            if any(known and name.strip().casefold() == known.strip().casefold() for known in names):
                found.append(device)
        return found[0] if len(found) == 1 else None

    def meant(self, pod: str, name: str) -> bool:
        """Whether the user named the room, or it is the room of the asked device."""
        scope = self.m.scope
        if name == ALL_ROOMS:
            return scope.mentions(pod, "all", "überall", "ganze", "jede")
        if (device := self.room(name)) is None:
            return True      # the answer says that the room is unknown
        area = ar.async_get(self.hass).async_get_area(device.area_id) if device.area_id else None
        return (scope.mentions(pod, name, device.name_by_user or device.name, area.name if area else None)
                or area is not None and area.id == self.c.verify_origin(pod))

    async def cleaned(self, pod: str, name: str, task: str | None) -> str | None:
        """When a room was vacuumed, mopped or cleaned at last."""
        if (device := self.room(name)) is None:
            return None
        sensor = {"saugen": "last_vacuum", "wischen": "last_mop"}.get(task, "last_success")
        done = {"saugen": "gesaugt", "wischen": "gewischt"}.get(task, "gereinigt")
        title = device.name_by_user or device.name
        state = by_device(self.values())[device.id].get(sensor)
        stamp = dt_util.parse_datetime(state.state) if state else None
        if stamp is None:
            return f"{title}: Dazu ist noch keine Reinigung bekannt."
        return f"{title} wurde zuletzt {moment(stamp)} {done}."

    def closed(self, pod: str, device: dr.DeviceEntry) -> bool:
        """Private quarters are cleaned only on request from inside or with an authorization."""
        origin = self.c.verify_origin(pod)
        areas = ar.async_get(self.hass)
        open_areas = {origin, *self.m.authorized_areas(pod)}
        private = [area for area in self.c.options.get("private_areas", []) if area not in open_areas]
        if device.area_id:
            return device.area_id in private
        # Without an area only the name tells where the robot would drive.
        name = (device.name_by_user or device.name or "").strip().casefold()
        return any(name == found.name.strip().casefold() for area in private if (found := areas.async_get_area(area)))

    async def clean(self, pod: str, name: str, mode: str | None = None) -> str | None:
        """Start a cleaning. The result is a sentence or the confirmation, or None if the room is unknown."""
        rooms = self.rooms()
        if name == ALL_ROOMS:
            if any(self.closed(pod, device) for device in rooms.values()):
                return Refusal("Nicht alle Räume sind für diesen AKUDIKO freigegeben. Nenne bitte einen einzelnen Raum.",
                               "PRIVATQUARTIER")
            if mode:
                return "Saugen oder Wischen allein geht nur für einen einzelnen Raum."
            if not await self.order("clean_all_now", {}):
                return Refusal("KATHARCH hat die Reinigung nicht angenommen.")
            return CONFIRMED
        if (device := self.room(name)) is None:
            return None
        title = device.name_by_user or device.name
        if self.closed(pod, device):
            return Refusal(f"{title} ist ein Privatquartier und für diesen AKUDIKO nicht freigegeben.", "PRIVATQUARTIER")
        data = {"device": device.id, **({"cleaning_mode": MODES[mode]} if mode else {})}
        if not await self.order("clean_room_now", data):
            return Refusal(f"KATHARCH hat das für {title} nicht angenommen. Für nur Saugen oder nur Wischen muss im "
                           "Raumprofil eine feste Reinigungsart eingestellt sein." if mode else
                           f"KATHARCH hat die Reinigung für {title} nicht angenommen.")
        states = by_device(self.values()).get(device.id, {})
        if (active := states.get("active")) and active.state == "on":
            return CONFIRMED
        return f"{title} ist vorgemerkt. Die Reinigung startet, sobald es möglich ist."

    async def order(self, action: str, data: dict) -> bool:
        """Hand an order over. A started order is never aborted halfway."""
        if not self.hass.services.has_service(self.domain, action):
            raise Denied("cleaning action not available")
        # The released integration is the permission; the voice request has no administrator.
        task = self.hass.async_create_task(self.hass.services.async_call(
            self.domain, action, data, blocking=True, context=Context()))
        done, _ = await asyncio.wait({task}, timeout=WAIT)
        if not done:
            task.add_done_callback(self.finished)
            return True
        return self.finished(task)

    @staticmethod
    def finished(task: asyncio.Task) -> bool:
        if task.cancelled():
            return False
        if (err := task.exception()) is None:
            return True
        if not isinstance(err, (HomeAssistantError, ValueError)):
            _LOGGER.error("Cleaning order failed: %s", type(err).__name__)
        else:
            _LOGGER.warning("KATHARCH did not accept a cleaning order: %s", err)
        return False

    def names(self) -> str:
        return listing(sorted(device.name_by_user or device.name or "" for device in self.rooms().values()))
