"""Persistent coordinator and conservative dispatch."""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import logging
from homeassistant.core import CoreState
from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util
from homeassistant.exceptions import HomeAssistantError
from . import model, optimizer
from .const import DOMAIN
from .adapters.dreame import DreameAdapter

_LOGGER = logging.getLogger(__name__)


def utcnow():
    return dt_util.utcnow().isoformat()


class Manager:
    def __init__(self, hass, entry, rooms):
        self.hass, self.entry, self.rooms = hass, entry, deepcopy(rooms)
        self.policies = deepcopy(entry.options.get('batch_policies', {}))
        self.store = Store(hass, 1, f'{DOMAIN}.{entry.entry_id}', atomic_writes=True)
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
        # Store can log a write failure without propagating it. Read back before
        # publishing a mutation or issuing a physical command. During shutdown
        # Store may defer writes, so a successful return alone is insufficient.
        if self.hass.state is CoreState.stopping:
            raise HomeAssistantError('Home Assistant is stopping')
        await self.store.async_save(state)
        verified = await self.store.async_load()
        if self.hass.state is CoreState.stopping or verified != state:
            raise HomeAssistantError('Cleaning Manager storage write not verified')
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

    async def request(self, key, urgent=False):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        if type(urgent) is not bool:
            raise HomeAssistantError('Urgency must be a boolean')
        await self.mutate(lambda state: model.request(state, key, utcnow(), urgent))

    async def cancel(self, key):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        await self.mutate(lambda state: model.cancel(state, key, utcnow()))

    async def interval(self, key, hours):
        if (key not in self.rooms or isinstance(hours, bool)
                or not isinstance(hours, (int, float))
                or not 0 <= hours <= 720 or int(hours) != hours):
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

    @staticmethod
    def window_is_open(slot):
        """Use an absolute minute to distinguish repeated DST hours."""
        return dt_util.utcnow().replace(second=0, microsecond=0) == slot

    def configuration_is_current(self):
        """Avoid dispatching stale mappings during an options-flow reload."""
        return (self.rooms == self.entry.options.get('rooms', self.entry.data['rooms'])
                and self.policies == self.entry.options.get('batch_policies', {}))

    async def tick(self, now):
        # One persisted dispatch window; no catch-up on restart and no manual bypass.
        async with self.lock:
            slot = now.replace(second=0, microsecond=0).astimezone(timezone.utc)
            if self.closing or now.minute != 30 or not self.window_is_open(slot):
                return
            last_slot = self.state['last_slot']
            if last_slot and datetime.fromisoformat(last_slot) >= slot:
                return
            state = deepcopy(self.state)
            state['last_slot'] = now.isoformat(timespec='minutes')
            model.collect_due(state, self.rooms, utcnow())
            await self.commit(state)
            if not self.state['enabled']:
                return
            for robot, keys in model.groups(self.state, self.rooms).items():
                if (self.closing or not self.window_is_open(slot)
                        or not self.configuration_is_current()):
                    break
                if not self.adapter.ready(robot):
                    continue
                mapped_segments = [room['segment'] for room in self.rooms.values()
                                   if room['vacuum'] == robot]
                if len(set(mapped_segments)) != len(mapped_segments):
                    _LOGGER.error('Duplicate segment mapping for %s; skipping', robot)
                    continue
                requested_at = utcnow()
                try:
                    plan = optimizer.plan_batch(self.state, self.rooms, robot, keys,
                                                requested_at, self.policies)
                except ValueError:
                    _LOGGER.exception('Invalid batch policy for %s; skipping', robot)
                    continue
                if not plan.pending:
                    continue
                before_reservation = self.state
                state = deepcopy(self.state)
                for key in plan.early:
                    model.request(state, key, requested_at)
                batch = model.reserve(state, self.rooms, robot,
                                      plan.pending + plan.early, requested_at)
                batch['release_reason'] = plan.reason
                batch['early_rooms'] = list(plan.early)
                await self.commit(state)  # Durable before external side effect.
                # Saving yields control; the device may have started elsewhere.
                # No command was attempted yet, so restoring the jobs is safe.
                if (self.closing or not self.window_is_open(slot)
                        or not self.configuration_is_current()
                        or self.hass.state is CoreState.stopping
                        or not self.adapter.ready(robot)):
                    state = deepcopy(self.state)
                    model.resolve(state, robot, batch['id'], [], utcnow())
                    for key in plan.early:
                        state['rooms'][key] = before_reservation['rooms'][key]
                    await self.commit(state)
                    continue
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
