"""Room lifecycle and multi-robot regression tests (isolated HA doubles)."""
import asyncio
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock
import test_manager as fixtures


class RoomManagementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mod, self.clock = fixtures.load_manager()
        self.hass = SimpleNamespace(state=fixtures.CoreState.running, states=Mock())
        self.hass.states.get.return_value = SimpleNamespace(state='docked', attributes={})
        self.rooms = deepcopy(fixtures.ROOMS)
        self.entry = SimpleNamespace(entry_id='test', data={'rooms': self.rooms}, options={
            'batch_policies': {r: {'enabled': False} for r in ('vacuum.one', 'vacuum.two')}})
        self.m = self.mod.Manager(self.hass, self.entry, self.rooms)
        self.m.adapter = SimpleNamespace(ready=Mock(return_value=True), send=AsyncMock())
        await self.m.load()
        await self.m.enable(True)
        self.rc = self.mod.room_config
        self.model = self.mod.model

    def set_mapping(self, key, **values):
        self.rooms[key].update(values)
        self.m.rooms[key].update(deepcopy(values))

    async def reload_with(self, rooms):
        self.entry.options['rooms'] = deepcopy(rooms)
        manager = self.mod.Manager(self.hass, self.entry, rooms)
        manager.store = self.m.store
        manager.adapter = self.m.adapter
        await manager.load()
        return manager

    async def test_empty_setup_can_grow(self):
        manager = self.mod.Manager(self.hass, self.entry, {})
        await manager.load()
        self.assertEqual(manager.state['rooms'], {})

    async def test_pause_keeps_pending_and_interval_across_reload(self):
        await self.m.interval('a', 24)
        await self.m.request('a')
        old = deepcopy(self.m.state['rooms']['a']['pending'])
        await self.m.room_enable('a', False)
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        new = await self.reload_with(self.rooms)
        self.assertFalse(self.model.room_enabled(new.state, 'a'))
        self.assertEqual(new.state['rooms']['a']['pending'], old)
        self.assertEqual(new.state['rooms']['a']['interval'], 24)

    async def test_pause_rejects_new_request_and_due(self):
        await self.m.interval('a', 1)
        await self.m.room_enable('a', False)
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        self.assertIsNone(self.m.state['rooms']['a']['pending'])

    async def test_resume_uses_original_job(self):
        await self.m.request('a')
        job = deepcopy(self.m.state['rooms']['a']['pending'])
        await self.m.room_enable('a', False)
        await self.m.room_enable('a', True)
        self.assertEqual(job, self.m.state['rooms']['a']['pending'])
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])

    async def test_pause_does_not_cancel_active_batch(self):
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.room_enable('a', False)
        self.assertTrue(self.model.room_enabled(self.m.state, 'a'))

    async def test_delete_waiting_room_is_blocked(self):
        await self.m.request('a')
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration({k:v for k,v in self.rooms.items() if k != 'a'})
        self.assertFalse(self.m.configuration_pending)

    async def test_delete_active_room_is_blocked(self):
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration({k:v for k,v in self.rooms.items() if k != 'a'})

    async def test_delete_freezes_requests_and_archives_id(self):
        remaining = {k:v for k,v in self.rooms.items() if k != 'a'}
        await self.m.prepare_configuration(remaining)
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        new = await self.reload_with(remaining)
        self.assertNotIn('a', new.rooms)
        self.assertIn('a', new.state['rooms'])
        with self.assertRaises(fixtures.HomeAssistantError):
            await new.prepare_configuration(self.rooms)
        with self.assertRaises(fixtures.HomeAssistantError):
            await new.request('a')

    async def test_load_rejects_orphaned_pending(self):
        await self.m.request('a')
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.reload_with({k:v for k,v in self.rooms.items() if k != 'a'})
        self.assertIsNotNone(self.m.store.disk['rooms']['a']['pending'])

    async def test_rename_preserves_history_and_queue(self):
        await self.m.request('a')
        changed = deepcopy(self.rooms)
        changed['a']['name'] = 'New name'
        old = deepcopy(self.m.state['rooms']['a'])
        await self.m.prepare_configuration(changed)
        new = await self.reload_with(changed)
        self.assertEqual(old, new.state['rooms']['a'])

    async def test_active_mapping_change_blocked(self):
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        changed = deepcopy(self.rooms)
        changed['a']['alternatives'] = [{'vacuum':'vacuum.two','segment':2}]
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration(changed)

    async def test_primary_preferred(self):
        self.set_mapping('a', alternatives=[{'vacuum':'vacuum.two','segment':2}])
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])

    async def test_fallback_batches_with_existing_room(self):
        self.set_mapping('a', alternatives=[{'vacuum':'vacuum.two','segment':2}])
        self.m.adapter.ready.side_effect = lambda robot: robot == 'vacuum.two'
        await self.m.request('a')
        await self.m.request('c')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.two', [2,1])
        self.assertEqual(set(self.m.state['active']['vacuum.two']['jobs']), {'a','c'})

    async def test_active_room_never_rerouted(self):
        self.set_mapping('a', alternatives=[{'vacuum':'vacuum.two','segment':2}])
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        await self.m.request('a')
        now = fixtures.SLOT + timedelta(hours=1)
        self.clock.utcnow.return_value = now
        await self.m.tick(now)
        self.assertEqual(self.m.adapter.send.await_count, 1)
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_duplicate_fallback_mapping_blocked(self):
        changed = deepcopy(self.rooms)
        changed['a']['alternatives'] = [{'vacuum':'vacuum.two','segment':1}]
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration(changed)

    async def test_map_change_during_reservation_requeues(self):
        self.set_mapping('a', map_name='EG', map_id=12)
        attrs = {'selected_map':'EG','selected_map_id':12,'rooms':{'EG':[{'id':1,'name':'Kitchen'}]}}
        self.hass.states.get.return_value.attributes = attrs
        await self.m.request('a')
        def change_map(state):
            if state['active']:
                attrs['selected_map_id'] = 13
        self.m.store.on_save = change_map
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertFalse(self.m.state['active'])

    async def test_wrong_map_retains_pending(self):
        self.set_mapping('a', map_name='EG')
        self.hass.states.get.return_value.attributes = {'selected_map':'OG','rooms':{'OG':[{'id':1}]}}
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_discovery_only_selected_map_and_no_duplicates(self):
        attrs = {'selected_map':'EG','rooms':{'EG':[{'id':1,'name':'Kitchen'}],'OG':[{'id':2}]}}
        self.assertEqual(self.rc.discovered_segments(attrs), ('EG',{1:'Kitchen'}))
        attrs['rooms']['EG'].append({'id':1})
        self.assertEqual(self.rc.discovered_segments(attrs), (None,{}))

    async def test_discovery_rejects_ambiguous_names_and_invalid_ids(self):
        attrs = {'selected_map':'EG','rooms':{'EG':[{'id':1}]},'maps':[{'name':'EG'},{'name':'EG'}]}
        self.assertEqual(self.rc.discovered_segments(attrs), (None,{}))
        del attrs['maps']
        attrs['rooms']['EG'] = [{'id':True}]
        self.assertEqual(self.rc.discovered_segments(attrs), (None,{}))

    async def test_configuration_and_request_serialized(self):
        remaining = {k:v for k,v in self.rooms.items() if k != 'a'}
        async with self.m.lock:
            request = asyncio.create_task(self.m.request('a'))
            await asyncio.sleep(0)
            removal = asyncio.create_task(self.m.prepare_configuration(remaining))
            await asyncio.sleep(0)
        await request
        with self.assertRaises(fixtures.HomeAssistantError):
            await removal
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
