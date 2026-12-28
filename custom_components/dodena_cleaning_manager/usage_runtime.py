"""Home Assistant observation bridge; never dispatches a robot or writes sensors."""
from copy import deepcopy
import logging
from homeassistant.core import CoreState
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from . import model, room_config, usage

_LOGGER = logging.getLogger(__name__)


class UsageRuntime:
    def __init__(self, manager):
        self.manager = manager
        self.trackers = {}
        self.unsubscribe = None

    def load(self, state):
        self.trackers.clear()
        for key, config in self.manager.rooms.items():
            usage.initialize(state['rooms'][key], config)

    def start(self):
        entities = sorted({entity for config in self.manager.rooms.values() for entity in usage.sources(config)})
        if entities:
            self.unsubscribe = async_track_state_change_event(self.manager.hass, entities, self.changed)

    def stop(self):
        if self.unsubscribe:
            self.unsubscribe()
            self.unsubscribe = None
        self.trackers.clear()

    def blocked(self, state, key, config):
        if model.in_flight(state, key):
            return True
        # A moving robot can activate sensors even in rooms it is only crossing.
        # Treat unknown robot states conservatively; account only when stationary.
        for mapping in room_config.mappings(config):
            robot = mapping['vacuum']
            value = self.manager.hass.states.get(robot)
            if robot in state['active'] or getattr(value, 'state', None) not in ('docked', 'idle'):
                return True
        return False

    def sample(self, state, now):
        hass = self.manager.hass
        for key, config in self.manager.rooms.items():
            entities = usage.sources(config)
            if not entities:
                continue
            readings = {}
            for entity in entities:
                value = hass.states.get(entity)
                raw = getattr(value, 'state', None)
                if getattr(value, 'attributes', {}).get('restored') is True:
                    raw = None
                readings[entity] = (raw, getattr(value, 'last_changed', None))
            tracker = self.trackers.setdefault(key, usage.Tracker())
            room = state['rooms'][key]
            try:
                tracker.observe(room, config, readings, now, blocked=self.blocked(state, key, config))
            except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
                # Optional observation must not prevent completion or time-based scheduling.
                tracker.clear()
                usage.initialize(room, config)
                _LOGGER.exception('Usage observation failed for %s; using maximum interval', key)

    async def changed(self, event):
        manager = self.manager
        async with manager.lock:
            if (manager.hass.state is not CoreState.running or manager.closing
                    or manager.configuration_pending or not manager.configuration_is_current()):
                return
            state = deepcopy(manager.state)
            self.sample(state, dt_util.utcnow())
            if state != manager.state:
                await manager.commit(state)
