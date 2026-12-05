"""Regression tests for the shared room interval in options and Number controls."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

import test_discovery_flow as flow_fixtures
import test_manager as fixtures


class IntervalDialogTests(unittest.IsolatedAsyncioTestCase):
    setUp = flow_fixtures.DiscoveryFlowTests.setUp
    choose = flow_fixtures.DiscoveryFlowTests.choose

    def set_interval(self, hours):
        self.flow.config_entry.runtime_data.state['rooms'] = {'a': {'interval': hours}}

    def room_input(self, **changes):
        return {'name': 'Kitchen', 'vacuum': 'vacuum.one', 'segment': 6,
                'area': 18, 'max_wait_hours': 0, **changes}

    async def test_edit_shows_live_interval_not_previous_option(self):
        self.set_interval(48)
        self.rooms['a']['interval_update'] = {'id': 'old', 'hours': 24}
        form = await self.flow.room_form('room', 'a', None)
        self.assertIn('interval_hours', form['data_schema'])
        self.assertEqual(self.flow.suggested['interval_hours'], 48)

    async def test_add_shows_zero_initial_value(self):
        form = await self.flow.async_step_add()
        self.assertIn('interval_hours', form['data_schema'])
        self.assertEqual(self.flow.suggested['interval_hours'], 0)

    async def test_edit_persists_interval_with_unchanged_mapping(self):
        self.rooms['a'].update(map_id=2, map_name='1OG')
        self.set_interval(24)
        result = await self.flow.room_form('room', 'a', self.room_input(interval_hours=48))
        self.assertEqual(result['type'], 'create_entry')
        saved = self.flow.save_options.await_args.args[0]['a']
        self.assertEqual(saved['interval_update']['hours'], 48)
        self.assertEqual(saved['map_id'], 2)

    async def test_edit_can_disable_interval(self):
        self.rooms['a'].update(map_id=2, map_name='1OG')
        self.set_interval(24)
        await self.flow.room_form('room', 'a', self.room_input(interval_hours=0))
        self.assertEqual(self.flow.save_options.await_args.args[0]['a']['interval_update']['hours'], 0)

    async def test_unchanged_interval_does_not_create_new_token(self):
        self.rooms['a'].update(map_id=2, map_name='1OG', interval_update={'id': 'old', 'hours': 24})
        self.set_interval(48)
        await self.flow.room_form('room', 'a', self.room_input(interval_hours=48))
        self.assertEqual(self.flow.save_options.await_args.args[0]['a']['interval_update'],
                         {'id': 'old', 'hours': 24})

    async def test_new_room_interval_survives_map_selection(self):
        self.rooms['a'].update(map_id=2, map_name='1OG')
        result = await self.flow.async_step_add(self.room_input(name='Closet', interval_hours=72))
        self.assertEqual(result['step_id'], 'discover_map')
        self.flow.save_options.assert_not_awaited()
        await self.flow.async_step_discover_map({'map': '178'})
        await self.flow.async_step_discover_room({'segment': '6'})
        saved = self.flow.save_options.await_args.args[0]['closet']
        self.assertEqual((saved['map_id'], saved['segment'], saved['interval_update']['hours']), (178, 6, 72))

    async def test_direct_discovery_can_set_interval(self):
        self.rooms['a'].update(map_id=2, map_name='1OG')
        result = await self.choose(178, 6, name='Closet', interval_hours=36)
        self.assertEqual(result['type'], 'create_entry')
        saved = self.flow.save_options.await_args.args[0]['closet']
        self.assertEqual(saved['interval_update']['hours'], 36)

    async def test_discovery_blank_keeps_existing_interval(self):
        self.set_interval(48)
        self.rooms['a']['interval_update'] = {'id': 'old', 'hours': 24}
        await self.choose(2, 6, room='a')
        saved = self.flow.save_options.await_args.args[0]['a']
        self.assertEqual(saved['interval_update'], {'id': 'old', 'hours': 24})

    async def test_invalid_interval_rejected_in_edit(self):
        for value in (-1, 721, 1.5, True, float('nan'), '24'):
            with self.subTest(value=value):
                result = await self.flow.room_form('room', 'a', self.room_input(interval_hours=value))
                self.assertEqual(result['errors']['base'], 'invalid_number')
        self.flow.save_options.assert_not_awaited()

    async def test_invalid_interval_rejected_in_discovery(self):
        result = await self.choose(178, 6, name='Closet', interval_hours=721)
        self.assertEqual(result['errors']['interval_hours'], 'invalid_number')
        self.flow.save_options.assert_not_awaited()

    async def test_area_import_interval(self):
        self.flow.hass.states.get.return_value = None
        self.mod.ar.async_get(self.flow.hass).async_get_area.return_value = SimpleNamespace(id='area1', name='Hall')
        form = await self.flow.async_step_import_area()
        self.assertIn('interval_hours', form['data_schema'])
        result = await self.flow.async_step_import_area({'area_id': 'area1', 'interval_hours': 24})
        self.assertEqual(result['type'], 'create_entry')
        saved = self.flow.save_options.await_args.args[0]['hall']
        self.assertEqual(saved['interval_update']['hours'], 24)
        self.assertEqual(saved['vacuum'], '')


class IntervalStorageTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ManagerTests.asyncSetUp

    async def reload_with(self, rooms):
        self.entry.options['rooms'] = deepcopy(rooms)
        new = self.mod.Manager(self.hass, self.entry, rooms)
        new.store = self.m.store
        new.adapter = self.m.adapter
        await new.load()
        return new

    async def test_options_change_applies_once_and_number_stays_authoritative(self):
        await self.m.interval('a', 24)
        changed = deepcopy(self.rooms)
        self.mod.room_config.stage_interval(changed['a'], 48, 24)
        await self.m.prepare_configuration(changed)
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.interval('a', 12)
        new = await self.reload_with(changed)
        self.assertEqual(new.state['rooms']['a']['interval'], 48)
        await new.interval('a', 12)
        again = await self.reload_with(changed)
        self.assertEqual(again.state['rooms']['a']['interval'], 12)
        self.assertEqual(again.state['rooms']['b']['interval'], 0)

    async def test_new_room_initial_interval_is_persistent(self):
        changed = deepcopy(self.rooms)
        changed['new'] = {'vacuum': '', 'segment': 0}
        self.mod.room_config.stage_interval(changed['new'], 720, 0)
        await self.m.prepare_configuration(changed)
        self.assertNotIn('new', self.m.store.disk['rooms'])
        new = await self.reload_with(changed)
        self.assertEqual(new.state['rooms']['new']['interval'], 720)
        self.assertEqual(self.m.store.disk['rooms']['new']['interval'], 720)

    async def test_zero_disables_due_but_preserves_pending(self):
        await self.m.interval('a', 24)
        await self.m.request('a')
        pending = deepcopy(self.m.state['rooms']['a']['pending'])
        changed = deepcopy(self.rooms)
        self.mod.room_config.stage_interval(changed['a'], 0, 24)
        new = await self.reload_with(changed)
        self.assertFalse(self.mod.model.due(new.state, 'a', fixtures.SLOT.isoformat()))
        self.assertEqual(new.state['rooms']['a']['pending'], pending)

    async def test_failed_storage_does_not_consume_update(self):
        changed = deepcopy(self.rooms)
        self.mod.room_config.stage_interval(changed['a'], 48, 0)
        self.m.store.fail = True
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.reload_with(changed)
        self.assertEqual(self.m.store.disk['rooms']['a']['interval'], 0)
        self.assertNotIn('interval_update_id', self.m.store.disk['rooms']['a'])
        self.m.store.fail = False
        new = await self.reload_with(changed)
        self.assertEqual(new.state['rooms']['a']['interval'], 48)

    async def test_invalid_update_rejected_before_commit(self):
        before = deepcopy(self.m.store.disk)
        changed = deepcopy(self.rooms)
        for update in ({'id': 'bad', 'hours': True}, {'id': '', 'hours': 24}, None):
            changed['a']['interval_update'] = update
            with self.assertRaises(fixtures.HomeAssistantError):
                await self.reload_with(changed)
            self.assertEqual(self.m.store.disk, before)

    async def test_interval_applied_to_due_check_at_regular_slot(self):
        changed = deepcopy(self.rooms)
        self.mod.room_config.stage_interval(changed['a'], 24, 0)
        new = await self.reload_with(changed)
        await new.tick(fixtures.SLOT)
        new.adapter.send.assert_awaited_once_with('vacuum.one', [1])
