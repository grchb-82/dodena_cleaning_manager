"""Coordinator regression tests using isolated, in-memory HA test doubles.

These tests exercise the real manager and model, not the Home Assistant runtime.
"""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from enum import Enum
import importlib
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parents[1] / 'custom_components/dodena_cleaning_manager'
PKG = '_cleaning_manager_test'
SLOT = datetime(2026, 12, 5, 10, 30, tzinfo=timezone.utc)
ROOMS = {'a': {'vacuum': 'vacuum.one', 'segment': 1},
         'b': {'vacuum': 'vacuum.one', 'segment': 2},
         'c': {'vacuum': 'vacuum.two', 'segment': 1}}


class HomeAssistantError(Exception):
    pass


class CoreState(Enum):
    running = 1
    stopping = 2


class MemoryStore:
    def __init__(self, *args, **kwargs):
        self.disk = None
        self.fail = False
        self.on_save = None
        self.atomic = kwargs.get('atomic_writes', False)

    async def async_load(self):
        return deepcopy(self.disk)

    async def async_save(self, data):
        if not self.fail:
            self.disk = deepcopy(data)
        if self.on_save:
            self.on_save(data)


def module(name, **attrs):
    result = ModuleType(name)
    result.__dict__.update(attrs)
    return result


def load_manager():
    dt = SimpleNamespace(utcnow=Mock(return_value=SLOT))
    package = module(PKG, __path__=[str(ROOT)])
    mocks = {PKG: package,
             'homeassistant': module('homeassistant'),
             'homeassistant.core': module('homeassistant.core', CoreState=CoreState),
             'homeassistant.helpers': module('homeassistant.helpers'),
             'homeassistant.helpers.storage': module('storage', Store=MemoryStore),
             'homeassistant.helpers.dispatcher': module('dispatcher', async_dispatcher_send=Mock()),
             'homeassistant.helpers.event': module('event', async_track_time_change=Mock(return_value=Mock())),
             'homeassistant.util': module('util', dt=dt),
             'homeassistant.exceptions': module('exceptions', HomeAssistantError=HomeAssistantError),
             PKG+'.adapters.dreame': module('dreame', DreameAdapter=Mock())}
    with patch.dict(sys.modules, mocks):
        manager = importlib.import_module(PKG+'.manager')
    return manager, dt


class ManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mod, self.clock = load_manager()
        self.rooms = deepcopy(ROOMS)
        self.hass = SimpleNamespace(state=CoreState.running, states=Mock())
        self.hass.states.get.return_value = SimpleNamespace(state='docked')
        self.entry = SimpleNamespace(entry_id='test', data={'rooms': self.rooms}, options={'batch_policies': {
            robot: {'enabled': False} for robot in ('vacuum.one', 'vacuum.two')}})
        self.m = self.mod.Manager(self.hass, self.entry, self.rooms)
        self.m.adapter = SimpleNamespace(ready=Mock(return_value=True), send=AsyncMock())
        await self.m.load()
        await self.m.enable(True)

    async def request(self, *keys):
        for key in keys:
            await self.m.request(key)

    async def test_one_call_per_robot_and_persist_before_send(self):
        await self.request('a', 'b', 'c')
        async def inspect_disk(robot, segments):
            batch = self.m.store.disk['active'][robot]
            self.assertEqual(batch['status'], 'dispatching')
            self.assertEqual(segments, [j['segment'] for j in batch['jobs'].values()])
        self.m.adapter.send.side_effect = inspect_disk
        await self.m.tick(SLOT)
        self.assertEqual(self.m.adapter.send.await_count, 2)
        self.assertEqual(self.m.adapter.send.await_args_list[0].args, ('vacuum.one', [1, 2]))
        self.assertTrue(self.m.store.atomic)
        await self.m.tick(SLOT)
        self.assertEqual(self.m.adapter.send.await_count, 2)

    async def test_disabled_still_collects_due(self):
        await self.m.enable(False)
        await self.m.interval('a', 1)
        await self.m.tick(SLOT)
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.m.adapter.send.assert_not_awaited()

    async def test_wrong_minute_and_delayed_callback(self):
        await self.request('a')
        self.clock.utcnow.return_value = SLOT + timedelta(minutes=1)
        await self.m.tick(SLOT)
        await self.m.tick(SLOT + timedelta(minutes=1))
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNone(self.m.state['last_slot'])

    async def test_busy_or_unavailable_keeps_pending(self):
        await self.request('a')
        self.m.adapter.ready.return_value = False
        await self.m.tick(SLOT)
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.m.adapter.send.assert_not_awaited()

    async def test_robot_becomes_busy_during_reservation(self):
        await self.request('a')
        self.m.adapter.ready.side_effect = [True, False]
        job = deepcopy(self.m.state['rooms']['a']['pending'])
        await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertEqual(self.m.state['rooms']['a']['pending'], job)
        self.assertEqual(self.m.state['active'], {})

    async def test_expired_window_during_reservation(self):
        await self.request('a')
        def delay(data):
            if data['active']:
                self.clock.utcnow.return_value = SLOT + timedelta(minutes=1)
        self.m.store.on_save = delay
        await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_mapping_changed_before_dispatch(self):
        await self.request('a')
        self.entry.options['rooms'] = deepcopy(self.rooms)
        self.entry.options['rooms']['a']['segment'] = 7
        await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()

    async def test_duplicate_mapping_even_if_other_room_not_due(self):
        self.rooms['b']['segment'] = 1
        self.m.rooms['b']['segment'] = 1
        await self.request('a')
        with self.assertLogs(self.mod._LOGGER, level='ERROR'):
            await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()

    async def test_silent_store_failure_before_reservation(self):
        await self.request('a')
        self.m.store.fail = True
        with self.assertRaises(HomeAssistantError):
            await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_silent_store_failure_on_reservation(self):
        await self.request('a')
        self.m.store.on_save = lambda data: setattr(self.m.store, 'fail', True)
        with self.assertRaises(HomeAssistantError):
            await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_failed_status_write_keeps_durable_reservation(self):
        await self.request('a')
        async def fail_after_send(*args):
            self.m.store.fail = True
        self.m.adapter.send.side_effect = fail_after_send
        with self.assertRaises(HomeAssistantError):
            await self.m.tick(SLOT)
        self.assertEqual(self.m.store.disk['active']['vacuum.one']['status'], 'dispatching')
        self.assertEqual(self.m.state['active']['vacuum.one']['status'], 'dispatching')
        self.m.store.fail = False
        await self.m.load()
        self.assertEqual(self.m.state['active']['vacuum.one']['status'], 'uncertain')
        self.clock.utcnow.return_value = SLOT + timedelta(hours=1)
        await self.m.tick(self.clock.utcnow.return_value)
        self.m.adapter.send.assert_awaited_once()

    async def test_concurrent_ticks_send_once(self):
        await self.request('a', 'b')
        await asyncio.gather(self.m.tick(SLOT), self.m.tick(SLOT))
        self.m.adapter.send.assert_awaited_once()

    async def test_dispatch_error_is_uncertain_not_retried(self):
        await self.request('a')
        self.m.adapter.send.side_effect = RuntimeError('simulated')
        with self.assertLogs(self.mod._LOGGER, level='ERROR'):
            await self.m.tick(SLOT)
        self.assertEqual(self.m.state['active']['vacuum.one']['status'], 'uncertain')
        self.clock.utcnow.return_value = SLOT + timedelta(hours=1)
        await self.m.tick(self.clock.utcnow.return_value)
        self.m.adapter.send.assert_awaited_once()
        self.assertIsNone(self.m.state['rooms']['a']['last_success'])

    async def test_restart_recovers_dispatching_without_resend(self):
        await self.request('a')
        self.mod.model.reserve(self.m.state, self.rooms, 'vacuum.one', ['a'], SLOT.isoformat())
        self.m.store.disk = deepcopy(self.m.state)
        await self.m.load()
        self.assertEqual(self.m.state['active']['vacuum.one']['status'], 'uncertain')
        await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()

    async def test_followup_after_dispatch_and_resolution(self):
        await self.request('a')
        await self.m.tick(SLOT)
        await self.request('a')
        batch = self.m.state['active']['vacuum.one']
        await self.m.resolve('vacuum.one', batch['id'], ['a'])
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertIsNotNone(self.m.state['rooms']['a']['last_success'])

    async def test_busy_and_stale_resolution_refused(self):
        await self.request('a')
        await self.m.tick(SLOT)
        batch = self.m.state['active']['vacuum.one']
        self.hass.states.get.return_value.state = 'cleaning'
        with self.assertRaises(HomeAssistantError):
            await self.m.resolve('vacuum.one', batch['id'], ['a'])
        self.hass.states.get.return_value.state = 'docked'
        with self.assertRaises(HomeAssistantError):
            await self.m.resolve('vacuum.one', 'wrong', ['a'])
        self.assertIsNone(self.m.state['rooms']['a']['last_success'])

    async def test_repeated_dst_hour(self):
        zone = ZoneInfo('Europe/Berlin')
        first = datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=0)
        second = first.replace(fold=1)
        self.clock.utcnow.return_value = first.astimezone(timezone.utc)
        await self.m.tick(first)
        await self.request('a')
        self.clock.utcnow.return_value = second.astimezone(timezone.utc)
        await self.m.tick(second)
        self.m.adapter.send.assert_awaited_once()
        self.assertEqual(self.m.state['last_slot'], second.isoformat(timespec='minutes'))

    async def test_shutdown_refuses_write_and_dispatch(self):
        await self.request('a')
        self.hass.state = CoreState.stopping
        with self.assertRaises(HomeAssistantError):
            await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()

    async def test_unload_stops_new_mutations(self):
        await self.m.stop()
        with self.assertRaises(HomeAssistantError):
            await self.m.request('a')
        await self.m.tick(SLOT)
        self.m.adapter.send.assert_not_awaited()

    async def test_invalid_intervals_rejected(self):
        for value in [-1, 721, 1.5, True, float('nan'), '1', None]:
            with self.subTest(value=value), self.assertRaises(HomeAssistantError):
                await self.m.interval('a', value)
        await self.m.interval('a', 720)
        self.assertEqual(self.m.state['rooms']['a']['interval'], 720)


class OptimizationManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mod, self.clock = load_manager()
        self.rooms = deepcopy(ROOMS)
        self.rooms['d'] = {'vacuum': 'vacuum.one', 'segment': 3}
        self.hass = SimpleNamespace(state=CoreState.running, states=Mock())
        self.hass.states.get.return_value = SimpleNamespace(state='docked')
        self.entry = SimpleNamespace(entry_id='test', data={'rooms': self.rooms}, options={})
        self.m = self.mod.Manager(self.hass, self.entry, self.rooms)
        self.m.adapter = SimpleNamespace(ready=Mock(return_value=True), send=AsyncMock())
        await self.m.load()
        await self.m.enable(True)

    def policy(self, **kwargs):
        self.entry.options['batch_policies'] = {'vacuum.one': kwargs}
        self.m.policies = deepcopy(self.entry.options['batch_policies'])

    async def tick(self, hours=0, minutes=0):
        now = SLOT + timedelta(hours=hours, minutes=minutes)
        self.clock.utcnow.return_value = now
        await self.m.tick(now)

    async def test_three_rooms_across_windows_one_command(self):
        await self.m.request('a')
        await self.tick()
        self.m.adapter.send.assert_not_awaited()
        await self.m.request('b')
        await self.tick(hours=1)
        self.m.adapter.send.assert_not_awaited()
        await self.m.request('d')
        await self.tick(hours=2)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1, 2, 3])
        self.assertEqual(self.m.state['active']['vacuum.one']['release_reason'], 'rooms')

    async def test_wait_survives_reload(self):
        await self.m.request('a')
        await self.tick()
        await self.m.load()
        await self.tick(hours=3)
        self.m.adapter.send.assert_not_awaited()
        await self.tick(hours=4)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])

    async def test_urgent_waits_for_half_hour(self):
        await self.m.request('a', urgent=True)
        await self.tick(minutes=1)
        self.m.adapter.send.assert_not_awaited()
        await self.tick(hours=1)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])

    async def test_urgent_still_blocked_by_robot(self):
        await self.m.request('a', urgent=True)
        self.m.adapter.ready.return_value = False
        await self.tick()
        self.m.adapter.send.assert_not_awaited()
        self.assertTrue(self.m.state['rooms']['a']['pending']['urgent'])
        self.m.adapter.ready.return_value = True
        await self.tick(hours=1)
        self.m.adapter.send.assert_awaited_once()

    async def test_robot_specific_policy(self):
        self.policy(min_rooms=1)
        await self.m.request('a')
        await self.m.request('c')
        await self.tick()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])
        self.assertIsNotNone(self.m.state['rooms']['c']['pending'])

    async def test_policy_change_during_reservation_prevents_send(self):
        self.policy(min_rooms=1)
        await self.m.request('a')
        def change_policy(data):
            if data['active']:
                self.entry.options['batch_policies']['vacuum.one']['min_rooms'] = 3
        self.m.store.on_save = change_policy
        await self.tick()
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertFalse(self.m.state['active'])

    async def test_early_room_rolled_back_if_not_sent(self):
        self.policy(min_rooms=1, lookahead_hours=2)
        await self.m.request('a')
        await self.m.interval('b', 3)
        await self.m.mutate(lambda state: state['rooms']['b'].update(
            last_success=(SLOT - timedelta(hours=2)).isoformat()))
        old = deepcopy(self.m.state['rooms']['b'])
        self.m.adapter.ready.side_effect = [True, False]
        await self.tick()
        self.m.adapter.send.assert_not_awaited()
        self.assertEqual(self.m.state['rooms']['b'], old)
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_early_room_reserved_in_same_call(self):
        self.policy(min_rooms=1, lookahead_hours=2)
        await self.m.request('a')
        await self.m.interval('b', 3)
        await self.m.mutate(lambda state: state['rooms']['b'].update(
            last_success=(SLOT - timedelta(hours=2)).isoformat()))
        await self.tick()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1, 2])
        self.assertEqual(self.m.state['active']['vacuum.one']['early_rooms'], ['b'])
        self.assertEqual(self.m.state['rooms']['b']['last_success'], (SLOT - timedelta(hours=2)).isoformat())

    async def test_maximum_batch_size_does_not_drop_jobs(self):
        self.policy(min_rooms=2, max_rooms=2)
        for key in ('a', 'b', 'd'):
            await self.m.request(key)
        await self.tick()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1, 2])
        self.assertIsNotNone(self.m.state['rooms']['d']['pending'])

    async def test_invalid_policy_fails_closed(self):
        self.policy(min_rooms=0)
        await self.m.request('a', urgent=True)
        with self.assertLogs(self.mod._LOGGER, level='ERROR'):
            await self.tick()
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_invalid_urgent_type_rejected(self):
        for value in (1, 'true', None):
            with self.assertRaises(HomeAssistantError):
                await self.m.request('a', urgent=value)
        self.assertIsNone(self.m.state['rooms']['a']['pending'])

    async def test_mapping_mutated_in_place_during_reservation(self):
        self.policy(min_rooms=1)
        await self.m.request('a')
        def change_mapping(data):
            if data['active']:
                self.entry.data['rooms']['a']['segment'] = 7
        self.m.store.on_save = change_mapping
        await self.tick()
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertFalse(self.m.state['active'])
