"""Exercise manual dispatch and extended room controls using HA doubles."""
import asyncio
from copy import deepcopy
from datetime import timedelta
import importlib
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import test_manager as fixtures
import test_room_profiles as previous


class ManualDispatchTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ManagerTests.asyncSetUp
    request = fixtures.ManagerTests.request

    async def test_manual_bypasses_schedule_and_disabled_auto(self):
        await self.m.enable(False)
        self.clock.utcnow.return_value = fixtures.SLOT + timedelta(minutes=17)
        self.m.policies['vacuum.one'] = {'min_rooms': 3, 'min_area': 500, 'max_wait_hours': 24}
        self.entry.options['batch_policies'] = deepcopy(self.m.policies)
        await self.request('a')
        await self.m.clean_now()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])
        self.assertIsNone(self.m.state['last_slot'])
        self.assertFalse(self.m.state['enabled'])
        self.assertEqual(self.m.state['active']['vacuum.one']['release_reason'], 'manual')

    async def test_empty_queue_does_not_collect_due(self):
        await self.m.interval('a', 1)
        await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNone(self.m.state['rooms']['a']['pending'])

    async def test_one_command_per_robot(self):
        await self.request('a', 'b', 'c')
        await self.m.clean_now()
        self.assertEqual([x.args for x in self.m.adapter.send.await_args_list],
                         [('vacuum.one', [1, 2]), ('vacuum.two', [1])])

    async def test_targeted_robot_only(self):
        await self.request('a', 'c')
        await self.m.clean_now('vacuum.two')
        self.m.adapter.send.assert_awaited_once_with('vacuum.two', [1])
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_unknown_robot_rejected(self):
        await self.request('a')
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.clean_now('vacuum.foreign')
        self.m.adapter.send.assert_not_awaited()

    async def test_double_click_and_scheduled_trigger(self):
        await self.request('a', 'b')
        await asyncio.gather(self.m.clean_now(), self.m.tick(fixtures.SLOT), self.m.clean_now())
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1, 2])

    async def test_busy_and_paused_rooms(self):
        await self.request('a', 'c')
        await self.m.room_enable('a', False)
        self.m.adapter.ready.side_effect = lambda robot: robot != 'vacuum.two'
        await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()
        self.assertTrue(all(self.m.state['rooms'][key]['pending'] for key in ('a', 'c')))

    async def test_wrong_map(self):
        await self.request('a')
        self.m.mapping_valid = Mock(return_value=False)
        await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()

    async def test_cap_and_no_lookahead(self):
        self.m.policies['vacuum.one'] = {'min_rooms': 1, 'max_rooms': 1, 'lookahead_hours': 10}
        self.entry.options['batch_policies'] = deepcopy(self.m.policies)
        await self.request('a', 'b')
        await self.m.clean_now()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])
        self.assertIsNotNone(self.m.state['rooms']['b']['pending'])

    async def test_manual_storage_failure(self):
        await self.request('a')
        self.m.store.fail = True
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()

    async def test_manual_guard_after_reservation(self):
        await self.request('a')
        self.m.store.on_save = lambda data: setattr(self.m, 'configuration_pending', bool(data['active']))
        await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_manual_failed_send_is_not_retried(self):
        await self.request('a')
        self.m.adapter.send.side_effect = RuntimeError('uncertain')
        await self.m.clean_now()
        await self.m.clean_now()
        self.m.adapter.send.assert_awaited_once()
        self.assertEqual(self.m.state['active']['vacuum.one']['status'], 'uncertain')

    async def test_manual_shutdown_no_reservation(self):
        await self.request('a')
        self.hass.state = fixtures.CoreState.stopping
        await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()
        self.assertFalse(self.m.state['active'])

    async def test_manual_profile_preparation_failure(self):
        await self.request('a')
        self.m.rooms['a'].update(map_id=2, cleaning_times=2)
        self.entry.options['rooms'] = deepcopy(self.m.rooms)
        self.m.mapping_valid = Mock(return_value=True)
        self.m.room_profiles = SimpleNamespace(apply=AsyncMock(side_effect=RuntimeError('unsupported')))
        await self.m.clean_now()
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])


class ExtendedProfileTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = previous.ProfileAdapterTests.asyncSetUp
    entry = staticmethod(previous.ProfileAdapterTests.entry)

    def add(self, field, state, options):
        entity = f'select.room_{field}'
        self.entries.append(self.entry(entity, f'mac_room_6_{field}'))
        self.values[entity] = SimpleNamespace(state=state, attributes={'options': options})
        return entity

    async def test_passes_and_suction(self):
        self.add('cleaning_times', '1x', ['1x', '2x', '3x'])
        self.add('suction_level', 'quiet', ['quiet', 'standard', 'strong', 'turbo'])
        await self.adapter.apply('vacuum.one', [{'segment': 6, 'cleaning_times': 2, 'suction_level': 'turbo'}], lambda: True)
        self.assertEqual(self.values['select.room_cleaning_times'].state, '2x')
        self.assertEqual(self.values['select.room_suction_level'].state, 'turbo')

    async def test_passes_option_unavailable(self):
        self.add('cleaning_times', '1x', ['1x', '2x'])
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [{'segment':6, 'cleaning_times':3}], lambda: True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_native_water_volume(self):
        self.add('water_volume', 'low', ['low', 'medium', 'high'])
        await self.adapter.apply('vacuum.one', [{'segment':6, 'water_volume':'medium'}], lambda: True)
        self.assertEqual(self.values['select.room_water_volume'].state, 'medium')

    async def test_station_humidity_alternative(self):
        self.add('mop_pad_humidity', 'slightly_dry', ['slightly_dry', 'moist', 'wet'])
        await self.adapter.apply('vacuum.one', [{'segment':6, 'water_volume':'high'}], lambda: True)
        self.assertEqual(self.values['select.room_mop_pad_humidity'].state, 'wet')

    async def test_ambiguous_water_target_does_not_fallback(self):
        self.add('water_volume', 'low', ['low', 'high'])
        self.entries.append(self.entry('select.duplicate', 'mac_room_6_water_volume'))
        self.add('mop_pad_humidity', 'moist', ['moist','wet'])
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [{'segment':6, 'water_volume':'high'}], lambda: True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_mopping_route(self):
        self.add('custom_mopping_route', 'standard', ['off','standard','intensive','deep'])
        await self.adapter.apply('vacuum.one', [{'segment':6, 'custom_mopping_route':'deep'}], lambda: True)
        self.assertEqual(self.values['select.room_custom_mopping_route'].state, 'deep')

    async def test_raw_mopping_setting_not_written(self):
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [{'segment':6, 'custom_mopping_route':'deep'}], lambda: True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_mode_excludes_irrelevant_fields(self):
        await self.adapter.apply('vacuum.one', [{'segment':6, 'cleaning_mode':'sweeping', 'water_volume':'medium', 'custom_mopping_route':'deep'}], lambda:True)
        self.hass.services.async_call.assert_not_awaited()
        self.values['select.renamed_mode'].state = 'mopping'
        await self.adapter.apply('vacuum.one', [{'segment':6, 'cleaning_mode':'mopping', 'suction_level':'turbo'}], lambda:True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_route_after_moisture(self):
        async def change(domain, service, data, **kwargs):
            self.values[data['entity_id']].state = str(data.get('option', data.get('value')))
            if data['entity_id'] == 'number.room_wet':
                self.values['select.room_route'].state = 'standard'
        self.hass.services.async_call.side_effect = change
        await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.assertEqual(self.values['select.room_route'].state, 'quick')
        self.assertEqual(self.hass.services.async_call.await_args_list[-1].args[2]['entity_id'], 'select.room_route')

    async def test_final_registry_binding_change(self):
        # A renamed/replaced target with the requested value must not verify
        # a plan that was prepared against a different entity.
        async def change(domain, service, data, **kwargs):
            self.values[data['entity_id']].state = str(data.get('option', data.get('value')))
            self.entries[0].entity_id = 'select.replacement'
            self.values['select.replacement'] = self.values['select.renamed_mode']
        self.hass.services.async_call.side_effect = change
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [{'segment':6, 'cleaning_mode':'mopping'}], lambda: True)


class ExtendedDialogTests(unittest.IsolatedAsyncioTestCase):
    setUp = previous.ProfileDialogTests.setUp
    choose = previous.ProfileDialogTests.choose
    input = previous.ProfileDialogTests.input

    async def test_new_fields_and_map_dialog_roundtrip(self):
        form = await self.flow.room_form('room', 'a', None)
        for field in ('cleaning_times','suction_level','water_volume','custom_mopping_route'):
            self.assertIn(field, form['data_schema'])
        await self.flow.room_form('room', 'a', self.input(cleaning_times=2, suction_level='strong', water_volume='medium', custom_mopping_route='deep'))
        await self.flow.async_step_discover_map({'map':'2'})
        await self.flow.async_step_discover_room({'segment':'6'})
        saved = self.flow.save_options.await_args.args[0]['a']
        self.assertEqual(self.mod.profiles.explicit(saved), {'cleaning_times':2, 'suction_level':'strong','water_volume':'medium','custom_mopping_route':'deep'})

    async def test_bad_values_and_conflicts(self):
        for fields in ({'cleaning_times':4},{'cleaning_times':True},{'cleaning_times':1.5},
                       {'suction_level':'bad'}, {'water_volume':'bad'}, {'custom_mopping_route':'bad'},
                       {'wetness_level':16,'water_volume':'medium'},
                       {'cleaning_route':'quick','custom_mopping_route':'deep'}):
            with self.subTest(fields=fields):
                form = await self.flow.room_form('room', 'a', self.input(**fields))
                self.assertEqual(form['errors']['base'], 'invalid_profile')
        self.flow.save_options.assert_not_awaited()

    async def test_discovery_new_fields(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        await self.choose(178,6,name='Closet',cleaning_times=3,suction_level='quiet')
        saved = self.flow.save_options.await_args.args[0]['closet']
        self.assertEqual(saved['cleaning_times'],3)
        self.assertEqual(saved['suction_level'],'quiet')

    async def test_reset_new_fields(self):
        self.rooms['a'].update(map_id=2,map_name='1OG',cleaning_times=2,suction_level='strong',water_volume='medium',custom_mopping_route='deep')
        await self.flow.room_form('room','a',self.input(cleaning_times=0,suction_level='inherit',water_volume='inherit',custom_mopping_route='inherit'))
        self.assertEqual(self.mod.profiles.explicit(self.flow.save_options.await_args.args[0]['a']),{})


class ManualButtonTests(unittest.IsolatedAsyncioTestCase):
    async def test_buttons_and_cleanup(self):
        class ManagerEntity:
            def __init__(self, m, key, kind, name):
                self.manager = m
                self.key = key
                self._attr_unique_id = f'{m.entry.entry_id}_{key or "manager"}_{kind}'
        class ButtonEntity:
            pass
        package = '_cleaning_button_test'
        registry = Mock()
        def item(uid, entity, **kw):
            return SimpleNamespace(**{'unique_id':uid,'entity_id':entity,'platform':'dodena_cleaning_manager','config_entry_id':'test',**kw})
        entries = [item('test_manager_clean_now_vacuum.old','button.old'),
                   item('test_manager_clean_now_vacuum.one','button.keep'),
                   item('test_manager_clean_now_vacuum.foreign','button.foreign',platform='other'),
                   item('test_manager_clean_now','button.global')]
        er = fixtures.module('entity_registry', async_get=lambda _:registry, async_entries_for_config_entry=lambda *_:entries)
        mocks = {package:fixtures.module(package,__path__=[str(fixtures.ROOT)]),
                 package+'.entity':fixtures.module('entity',ManagerEntity=ManagerEntity),
                 'homeassistant':fixtures.module('ha'), 'homeassistant.components':fixtures.module('components'),
                 'homeassistant.components.button':fixtures.module('button',ButtonEntity=ButtonEntity),
                 'homeassistant.helpers':fixtures.module('helpers',entity_registry=er)}
        with patch.dict(sys.modules,mocks):
            mod = importlib.import_module(package+'.button')
            manager = SimpleNamespace(entry=SimpleNamespace(entry_id='test'), rooms={'a':{}},
                assigned_robots=lambda:['vacuum.one'], clean_now=AsyncMock(), clean_room_now=AsyncMock(),
                clean_all_now=AsyncMock(), hass=SimpleNamespace(states=Mock()))
            add = Mock()
            await mod.async_setup_entry(manager.hass, SimpleNamespace(runtime_data=manager,entry_id='test'), add)
            buttons = add.call_args.args[0]
            self.assertEqual(len(buttons),6)
            self.assertEqual(len({b._attr_unique_id for b in buttons}),6)
            by_id = {b._attr_unique_id:b for b in buttons}
            await by_id['test_manager_clean_now'].async_press()
            await by_id['test_manager_clean_now_vacuum.one'].async_press()
            await by_id['test_a_room_clean_now'].async_press()
            await by_id['test_manager_clean_all_now'].async_press()
            manager.clean_room_now.assert_awaited_once_with('a')
            manager.clean_all_now.assert_awaited_once_with()
            self.assertEqual([call.args for call in manager.clean_now.await_args_list],[(None,),('vacuum.one',)])
            registry.async_remove.assert_called_once_with('button.old')


class ManualServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_admin_registration_and_loaded_entry_guard(self):
        package = '_cleaning_service_test'
        registered = {}
        def register(hass, domain, name, fn, schema):
            self.assertEqual(domain, 'dodena_cleaning_manager')
            registered[name] = fn
        class Schema(dict):
            def extend(self, other):
                return Schema({**self, **other})
        states = SimpleNamespace(LOADED=object())
        cv = SimpleNamespace(string=str, entity_id=str)
        mocks = {package:fixtures.module(package,__path__=[str(fixtures.ROOT)]),
                 'voluptuous':fixtures.module('vol',Schema=Schema,Required=lambda k,**kw:k,Optional=lambda k,**kw:k),
                 'homeassistant':fixtures.module('ha'),
                 'homeassistant.core':fixtures.module('core',callback=lambda f:f),
                 'homeassistant.config_entries':fixtures.module('entries',ConfigEntryState=states),
                 'homeassistant.exceptions':fixtures.module('exceptions',HomeAssistantError=fixtures.HomeAssistantError),
                 'homeassistant.helpers':fixtures.module('helpers',config_validation=cv),
                 'homeassistant.helpers.service':fixtures.module('service',async_register_admin_service=register)}
        with patch.dict(sys.modules,mocks):
            mod = importlib.import_module(package+'.services')
        manager = SimpleNamespace(closing=False,clean_now=AsyncMock(), clean_room_now=AsyncMock(), clean_all_now=AsyncMock(), request=AsyncMock())
        entry = SimpleNamespace(state=states.LOADED,runtime_data=manager)
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=Mock(return_value=[entry])))
        mod.async_setup_services(hass)
        self.assertIn('clean_now',registered)
        await registered['clean_now'](SimpleNamespace(data={}))
        await registered['clean_now'](SimpleNamespace(data={'robot':'vacuum.one'}))
        self.assertEqual([x.args for x in manager.clean_now.await_args_list],[(None,),('vacuum.one',)])
        await registered['clean_room_now'](SimpleNamespace(data={'room':'a','profile':{'suction_level':'turbo'}}))
        await registered['clean_room_now'](SimpleNamespace(data={'room':'b'}))
        await registered['clean_all_now'](SimpleNamespace(data={}))
        self.assertEqual([x.args for x in manager.clean_room_now.await_args_list], [('a', {'suction_level':'turbo'}), ('b', None)])
        manager.clean_all_now.assert_awaited_once_with()
        await registered['request_cleaning'](SimpleNamespace(data={'room':'a','urgent':True,'profile':{'suction_level':'turbo'}}))
        manager.request.assert_awaited_once_with('a',True,{'suction_level':'turbo'})
        manager.closing=True
        with self.assertRaises(fixtures.HomeAssistantError):
            await registered['clean_now'](SimpleNamespace(data={}))
        self.assertEqual(manager.clean_now.await_count,2)
