"""Regression tests for configuration, vendor writes and single-batch safety."""
from copy import deepcopy
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

import test_manager as fixtures
import test_discovery_flow as flow_fixtures


class ProfileDialogTests(unittest.IsolatedAsyncioTestCase):
    setUp = flow_fixtures.DiscoveryFlowTests.setUp
    choose = flow_fixtures.DiscoveryFlowTests.choose

    def input(self, **changes):
        return {'name': 'Kitchen', 'vacuum': 'vacuum.one', 'segment': 6,
                'area': 18, 'max_wait_hours': 0, **changes}

    async def test_old_room_defaults_and_interval(self):
        form = await self.flow.room_form('room', 'a', None)
        self.assertIn('interval_hours', form['data_schema'])
        self.assertEqual(self.flow.suggested['cleaning_mode'], 'inherit')
        self.assertEqual(self.flow.suggested['cleaning_route'], 'inherit')
        self.assertEqual(self.flow.suggested['wetness_level'], 0)

    async def test_profile_survives_map_selection(self):
        form = await self.flow.room_form('room', 'a', self.input(
            cleaning_mode='mopping_after_sweeping', cleaning_route='quick', wetness_level=14))
        self.assertEqual(form['step_id'], 'discover_map')
        await self.flow.async_step_discover_map({'map': '2'})
        await self.flow.async_step_discover_room({'segment': '6'})
        saved = self.flow.save_options.await_args.args[0]['a']
        self.assertEqual(self.mod.profiles.explicit(saved), {'cleaning_mode': 'mopping_after_sweeping',
                         'cleaning_route': 'quick', 'wetness_level': 14})

    async def test_existing_profile_can_reset(self):
        self.rooms['a'].update(map_id=2, map_name='1OG', cleaning_mode='mopping', wetness_level=16)
        await self.flow.room_form('room', 'a', self.input(cleaning_mode='inherit', wetness_level=0))
        self.assertEqual(self.mod.profiles.explicit(self.flow.save_options.await_args.args[0]['a']), {})

    async def test_discovery_preserves_omitted_values(self):
        self.rooms['a'].update(cleaning_mode='mopping', wetness_level=16)
        await self.choose(2, 6, room='a')
        self.assertEqual(self.flow.save_options.await_args.args[0]['a']['wetness_level'], 16)

    async def test_discovery_new_profile(self):
        self.rooms['a'].update(map_id=2, map_name='1OG')
        await self.choose(178, 6, name='Closet', cleaning_mode='sweeping', cleaning_route='standard')
        saved = self.flow.save_options.await_args.args[0]['closet']
        self.assertEqual(saved['cleaning_mode'], 'sweeping')

    async def test_invalid_profiles_not_saved(self):
        for extra in ({'cleaning_mode':'bad'}, {'cleaning_route':'deep'}, {'wetness_level':33},
                      {'wetness_level':True}, {'wetness_level':1.5}, {'wetness_level':float('nan')}):
            with self.subTest(extra=extra):
                form = await self.flow.room_form('room', 'a', self.input(**extra))
                self.assertEqual(form['errors']['base'], 'invalid_profile')
        self.flow.save_options.assert_not_awaited()

    async def test_invalid_discovery_profile_not_saved(self):
        form = await self.choose(2, 6, room='a', wetness_level=33)
        self.assertEqual(form['errors']['base'], 'invalid_profile')
        self.flow.save_options.assert_not_awaited()


class ProfileAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        manager, _ = fixtures.load_manager()
        self.module = SimpleNamespace(**manager.RoomProfiles.apply.__globals__)
        self.owner = self.entry('vacuum.one', 'mac')
        self.entries = [self.entry('select.renamed_mode', 'mac_room_6_cleaning_mode'),
                        self.entry('select.room_route', 'mac_room_6_cleaning_route'),
                        self.entry('number.room_wet', 'mac_room_6_wetness_level'),
                        self.entry('select.other_mode', 'mac_room_7_cleaning_mode')]
        self.values = {'vacuum.one': SimpleNamespace(state='docked', attributes={'customized_cleaning': True}),
                       'select.renamed_mode': SimpleNamespace(state='sweeping', attributes={'options':['sweeping','mopping','sweeping_and_mopping','mopping_after_sweeping']}),
                       'select.room_route': SimpleNamespace(state='standard', attributes={'options':['standard','quick']}),
                       'number.room_wet': SimpleNamespace(state='20', attributes={'min':1,'max':32,'step':1}),
                       'select.other_mode': SimpleNamespace(state='sweeping', attributes={'options':['sweeping','mopping']})}
        self.registry = Mock()
        self.registry.async_get.return_value = self.owner
        er = fixtures.module('entity_registry', async_get=lambda _:self.registry,
                             async_entries_for_device=lambda *_:self.entries)
        patcher = patch.dict(sys.modules, {'homeassistant':fixtures.module('homeassistant'),
                                           'homeassistant.helpers':fixtures.module('helpers',entity_registry=er)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hass = SimpleNamespace(states=Mock(), services=Mock())
        self.hass.states.get.side_effect = self.values.get
        self.hass.services.has_service.return_value = True
        async def change(domain, service, data, **kwargs):
            self.values[data['entity_id']].state = str(data.get('option', data.get('value')))
        self.hass.services.async_call = AsyncMock(side_effect=change)
        self.adapter = self.module.RoomProfiles(self.hass)
        self.room = {'segment':6, 'cleaning_mode':'mopping_after_sweeping',
                     'cleaning_route':'quick', 'wetness_level':14}

    @staticmethod
    def entry(entity_id, unique_id, **kwargs):
        return SimpleNamespace(**{'entity_id':entity_id, 'unique_id':unique_id,
            'platform':'dreame_vacuum', 'device_id':'d1','config_entry_id':'c1', **kwargs})

    async def test_mixed_profiles_use_correct_device_entities(self):
        self.entries.append(self.entry('select.foreign', 'other_room_6_cleaning_mode', device_id='d2'))
        rooms = [self.room, {'segment':7,'cleaning_mode':'mopping'}]
        await self.adapter.apply('vacuum.one', rooms, lambda:True)
        self.assertTrue(self.adapter.confirmed('vacuum.one', rooms))
        self.assertEqual(self.hass.services.async_call.await_count, 4)
        self.assertEqual({c.args[2]['entity_id'] for c in self.hass.services.async_call.await_args_list},
                         {'select.renamed_mode','select.room_route','number.room_wet','select.other_mode'})
        self.hass.services.async_call.reset_mock()
        await self.adapter.apply('vacuum.one', rooms, lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_no_guessed_targets_from_entity_id(self):
        self.entries[0].unique_id = 'unrelated'
        self.entries[0].entity_id = 'select.one_room_6_cleaning_mode'
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_disabled_customized_cleaning_blocks_all_writes(self):
        self.values['vacuum.one'].attributes['customized_cleaning'] = False
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_unsupported_mode_blocks_whole_batch_before_writes(self):
        self.values['select.renamed_mode'].attributes['options'].remove('mopping_after_sweeping')
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_wrong_range_blocks_writes(self):
        self.values['number.room_wet'].attributes['max'] = 10
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_vacuum_only_does_not_change_moisture(self):
        await self.adapter.apply('vacuum.one', [{'segment':6,'cleaning_mode':'sweeping', 'wetness_level':14}], lambda:True)
        self.hass.services.async_call.assert_not_awaited()
        self.assertEqual(self.values['number.room_wet'].state, '20')

    async def test_ambiguous_registry_fails_closed(self):
        self.entries.append(self.entry('select.duplicate','mac_room_6_cleaning_mode'))
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_guard_closes_after_first_write(self):
        guard = lambda: self.hass.services.async_call.await_count == 0
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], guard)
        self.assertEqual(self.hass.services.async_call.await_count,1)

    async def test_missing_number_action_prevents_all_writes(self):
        self.hass.services.has_service.side_effect = lambda domain, service: domain != 'number'
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_no_confirmation_fails_closed(self):
        self.hass.services.async_call.side_effect = None
        with patch.object(self.module.asyncio,'sleep',new=AsyncMock()):
            with self.assertRaises(self.module.ProfileError):
                await self.adapter.apply('vacuum.one', [self.room], lambda:True)
        self.assertEqual(self.hass.services.async_call.await_count,1)


class ProfileDispatchTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ManagerTests.asyncSetUp
    request = fixtures.ManagerTests.request

    def configure(self):
        self.m.rooms['a'].update(map_id=2, cleaning_mode='mopping', wetness_level=14)
        self.m.rooms['b'].update(map_id=2, cleaning_mode='sweeping', cleaning_route='quick')
        self.entry.options['rooms'] = deepcopy(self.m.rooms)
        self.m.mapping_valid = Mock(return_value=True)
        self.m.telemetry = Mock(return_value={})
        self.m.room_profiles = SimpleNamespace(apply=AsyncMock(), confirmed=Mock(return_value=True))

    async def test_mixed_profile_batch_one_robot_command(self):
        self.configure()
        await self.request('a','b')
        async def prepared(robot, rooms, guard):
            self.assertTrue(guard())
            self.assertEqual(len(rooms),2)
            self.assertIn(robot, self.m.store.disk['active'])
            self.m.adapter.send.assert_not_awaited()
        self.m.room_profiles.apply.side_effect = prepared
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one',[1,2])

    async def test_failed_preparation_restores_requests_no_start(self):
        self.configure()
        await self.request('a','b')
        self.m.room_profiles.apply.side_effect = RuntimeError('not confirmed')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertNotIn('vacuum.one',self.m.state['active'])
        self.assertTrue(all(self.m.state['rooms'][k]['pending'] for k in ('a','b')))

    async def test_final_confirmation_required(self):
        self.configure()
        await self.request('a','b')
        self.m.room_profiles.confirmed.return_value = False
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertTrue(self.m.state['rooms']['a']['pending'])

    async def test_mapping_change_after_preparation_blocks_start(self):
        self.configure()
        await self.request('a','b')
        async def change(*args):
            self.m.mapping_valid.return_value = False
        self.m.room_profiles.apply.side_effect = change
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertTrue(self.m.state['rooms']['a']['pending'])

    async def test_no_map_no_profile_writes(self):
        self.configure()
        self.m.rooms['a'].pop('map_id')
        self.entry.options['rooms'] = deepcopy(self.m.rooms)
        await self.request('a','b')
        await self.m.tick(fixtures.SLOT)
        self.m.room_profiles.apply.assert_not_awaited()
        self.m.adapter.send.assert_not_awaited()

    async def test_edit_profile_of_active_room_blocked(self):
        self.configure()
        await self.request('a','b')
        await self.m.tick(fixtures.SLOT)
        changed = deepcopy(self.m.rooms)
        changed['a']['wetness_level'] = 16
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration(changed)
