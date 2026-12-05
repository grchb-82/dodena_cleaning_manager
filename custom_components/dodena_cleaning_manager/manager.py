"""Persistent coordinator and conservative dispatch."""
import asyncio
from copy import deepcopy
import logging
from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util
from homeassistant.exceptions import HomeAssistantError
from . import model
from .const import DOMAIN
from .adapters.dreame import DreameAdapter

_LOGGER = logging.getLogger(__name__)


def utcnow():
    return dt_util.utcnow().isoformat()


class Manager:
    def __init__(self, hass, entry, rooms):
        self.hass, self.entry, self.rooms = hass, entry, rooms
        self.store = Store(hass, 1, f'{DOMAIN}.{entry.entry_id}')
        self.lock = asyncio.Lock()
        self.signal = f'{DOMAIN}_{entry.entry_id}'
        self.state = model.new_state()
        self.adapter = DreameAdapter(hass)
        self.unsub = None
        self.closing = False

    async def load(self):
        loaded = await self.store.async_load()
        self.state = model.new_state() if loaded is None else loaded
        next_state = deepcopy(self.state)
        model.ensure_rooms(next_state, self.rooms)
        for batch in next_state['active'].values():
            if batch['status'] == 'dispatching':
                batch['status'] = 'uncertain'
        await self.commit(next_state)

    async def commit(self, state):
        await self.store.async_save(state)
        self.state = state
        async_dispatcher_send(self.hass, self.signal)

    def start(self):
        self.unsub = async_track_time_change(self.hass, self.tick, minute=30, second=0)

    async def stop(self):
        self.closing = True
        if self.unsub:
            self.unsub()
            self.unsub = None
        async with self.lock:
            pass

    async def mutate(self, fn):
        async with self.lock:
            if self.closing:
                raise HomeAssistantError('Cleaning Manager is unloading')
            state = deepcopy(self.state)
            result = fn(state)
            await self.commit(state)
            return result

    async def request(self, key):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        await self.mutate(lambda state: model.request(state, key, utcnow()))

    async def cancel(self, key):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        await self.mutate(lambda state: model.cancel(state, key, utcnow()))

    async def interval(self, key, hours):
        if key not in self.rooms or not 0 <= hours <= 720 or int(hours) != hours:
            raise HomeAssistantError('Invalid room or interval')
        await self.mutate(lambda state: state['rooms'][key].update(interval=int(hours)))

    async def enable(self, enabled):
        await self.mutate(lambda state: state.update(enabled=enabled))

    async def resolve(self, robot, batch_id, successful):
        async with self.lock:
            if self.closing:
                raise HomeAssistantError('Cleaning Manager is unloading')
            robot_state = self.hass.states.get(robot)
            if not robot_state or robot_state.state not in ('docked', 'idle'):
                raise HomeAssistantError('Robot must be idle or docked before resolving a batch')
            state = deepcopy(self.state)
            try:
                model.resolve(state, robot, batch_id, successful, utcnow())
            except ValueError as exc:
                raise HomeAssistantError(str(exc)) from exc
            await self.commit(state)

    async def tick(self, now):
        # One persisted dispatch window; no catch-up on restart and no manual bypass.
        async with self.lock:
            if self.closing:
                return
            slot = now.isoformat(timespec='minutes')
            if self.state['last_slot'] == slot:
                return
            state = deepcopy(self.state)
            state['last_slot'] = slot
            model.collect_due(state, self.rooms, utcnow())
            await self.commit(state)
            if not self.state['enabled']:
                return
            for robot, keys in model.groups(self.state, self.rooms).items():
                if not self.adapter.ready(robot):
                    continue
                if len({self.rooms[k]['segment'] for k in keys}) != len(keys):
                    _LOGGER.error('Duplicate segment mapping for %s; skipping', robot)
                    continue
                state = deepcopy(self.state)
                batch = model.reserve(state, self.rooms, robot, keys, utcnow())
                await self.commit(state)  # Durable before external side effect.
                try:
                    async with asyncio.timeout(30):
                        await self.adapter.send(robot, [job['segment'] for job in batch['jobs'].values()])
                except Exception:
                    _LOGGER.exception('Batch %s: dispatch uncertain; manual review required', batch['id'])
                    status = 'uncertain'
                else:
                    status = 'sent'
                state = deepcopy(self.state)
                state['active'][robot]['status'] = status
                await self.commit(state)
