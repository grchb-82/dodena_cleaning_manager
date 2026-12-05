"""Exercise options-flow navigation with small HA/voluptuous doubles.

These are behavior tests, not validation of the real HA selector rendering.
"""
from copy import deepcopy
import importlib
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import test_manager as fixtures
from test_dreame_capabilities import ATTRS


class BaseFlow:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()

    def async_show_form(self, **kwargs):
        return {'type':'form', **kwargs}

    def async_abort(self, **kwargs):
        return {'type':'abort', **kwargs}

    def add_suggested_values_to_schema(self, schema, suggested):
        self.suggested = suggested
        return schema


class DiscoveryFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        package = '_discovery_flow_test'
        registry = Mock()
        registry.async_get.return_value = SimpleNamespace(platform='dreame_vacuum')
        areas = Mock()
        er = fixtures.module('entity_registry', async_get=lambda _: registry)
        ar = fixtures.module('area_registry', async_get=lambda _: areas)
        def selector(**kwargs):
            return kwargs
        sels = SimpleNamespace(SelectSelector=lambda config: config,
            SelectSelectorConfig=selector, EntitySelector=lambda config: config,
            EntitySelectorConfig=selector, AreaSelector=lambda: {},
            NumberSelector=lambda config: config, NumberSelectorConfig=selector,
            NumberSelectorMode=SimpleNamespace(BOX='box'))
        config = fixtures.module('config_entries', ConfigFlow=BaseFlow,
            OptionsFlowWithReload=BaseFlow, ConfigEntryState=SimpleNamespace(LOADED='loaded'))
        mocks = {package: fixtures.module(package, __path__=[str(fixtures.ROOT)]),
            'voluptuous': fixtures.module('vol', Schema=lambda schema:schema,
                Required=lambda name, **_:name, Optional=lambda name, **_:name, In=lambda values:values),
            'homeassistant': fixtures.module('homeassistant', config_entries=config),
            'homeassistant.core': fixtures.module('core', callback=lambda fn:fn),
            'homeassistant.helpers': fixtures.module('helpers', selector=sels, entity_registry=er, area_registry=ar),
            'homeassistant.exceptions': fixtures.module('exceptions', HomeAssistantError=fixtures.HomeAssistantError),
            'homeassistant.util': fixtures.module('util', slugify=lambda value:value.lower().replace(' ','_'))}
        sys.modules.pop(package+'.config_flow', None)
        with patch.dict(sys.modules, mocks):
            self.mod = importlib.import_module(package+'.config_flow')
        self.flow = self.mod.RoomOptions()
        self.attrs = deepcopy(ATTRS)
        self.flow.hass = SimpleNamespace(states=Mock())
        self.flow.hass.states.get.return_value = SimpleNamespace(state='docked', attributes=self.attrs)
        self.rooms = {'a': {'name':'Kitchen', 'vacuum':'vacuum.one', 'segment':6, 'area':18}}
        self.flow.config_entry = SimpleNamespace(data={'rooms':self.rooms}, options={}, state='loaded',
                                                runtime_data=SimpleNamespace(state={'active':{}}))
        self.flow.save_options = AsyncMock(return_value={'type':'create_entry'})

    async def choose(self, map_id, segment, **extra):
        first = await self.flow.async_step_discover({'vacuum':'vacuum.one'})
        self.assertEqual(first['step_id'], 'discover_map')
        form = await self.flow.async_step_discover_map({'map':str(map_id)})
        self.assertEqual(form['step_id'], 'discover_room')
        return await self.flow.async_step_discover_room({'segment':str(segment), **extra})

    async def test_select_inactive_map_without_switching_it(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        result = await self.choose(178, 6, name='Closet')
        self.assertEqual(result['type'], 'create_entry')
        rooms = self.flow.save_options.await_args.args[0]
        self.assertEqual(rooms['closet']['map_id'], 178)
        self.assertEqual(self.attrs['selected_map_id'], 2)

    async def test_existing_mapping_migrated_with_same_key(self):
        result = await self.choose(2, 6, room='a')
        self.assertEqual(result['type'], 'create_entry')
        rooms = self.flow.save_options.await_args.args[0]
        self.assertEqual(rooms['a']['map_id'], 2)
        self.assertEqual(rooms['a']['area'], 18)

    async def test_edit_legacy_prompts_for_map_and_preserves_settings(self):
        result = await self.flow.room_form('room', 'a', {'name':'Kitchen', 'vacuum':'vacuum.one',
            'segment':6, 'area':20, 'max_wait_hours':2})
        self.assertEqual(result['step_id'], 'discover_map')
        await self.flow.async_step_discover_map({'map':'2'})
        self.assertEqual(self.flow.suggested['segment'], '6')
        await self.flow.async_step_discover_room({'segment':'6'})
        saved = self.flow.save_options.await_args.args[0]['a']
        self.assertEqual((saved['map_id'],saved['area'],saved['max_wait_hours']), (2,20,2))

    async def test_changed_map_restarts_selection(self):
        await self.flow.async_step_discover({'vacuum':'vacuum.one'})
        await self.flow.async_step_discover_map({'map':'178'})
        self.attrs['rooms']['DG'][0]['name']='Changed'
        result = await self.flow.async_step_discover_room({'segment':'6','name':'Closet'})
        self.assertEqual(result['step_id'], 'discover_map')
        self.flow.save_options.assert_not_awaited()

    async def test_existing_room_changed_during_edit(self):
        await self.flow.room_form('room','a', {'name':'Kitchen','vacuum':'vacuum.one',
            'segment':6,'area':20,'max_wait_hours':2})
        await self.flow.async_step_discover_map({'map':'2'})
        self.rooms['a']['area']=25
        result = await self.flow.async_step_discover_room({'segment':'6'})
        self.assertEqual(result['reason'], 'configuration_changed')
        self.flow.save_options.assert_not_awaited()

    async def test_fallback_selects_inactive_map(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        self.flow.key='a'
        result = await self.flow.async_step_alternative({'vacuum':'vacuum.two','segment':6})
        self.assertEqual(result['step_id'],'discover_map')
        await self.flow.async_step_discover_map({'map':'178'})
        await self.flow.async_step_discover_room({'segment':'6'})
        saved=self.flow.save_options.await_args.args[0]['a']
        self.assertEqual(saved['alternatives'][0]['map_id'],178)
