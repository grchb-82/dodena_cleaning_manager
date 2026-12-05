"""Regression tests with anonymized shapes from the Herbert diagnostic."""
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import test_manager as fixtures


ATTRS = {'selected_map': '1OG', 'selected_map_id': 2,
         'maps': [{'id': 2, 'name': '1OG'}, {'id': 178, 'name': 'DG'}],
         'rooms': {'1OG': [{'id': 6, 'name': 'Kitchen'}, {'id': 7, 'name': 'Bath'}],
                   'DG': [{'id': 6, 'name': 'Closet'}]}}


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.mod, _ = fixtures.load_manager()
        self.c = self.mod.capabilities
        self.rc = self.mod.room_config

    def test_all_maps_not_only_selected(self):
        catalog = self.c.map_catalog(ATTRS)
        self.assertEqual(catalog[2]['segments'][6]['name'], 'Kitchen')
        self.assertEqual(catalog[178]['segments'][6]['name'], 'Closet')

    def test_duplicate_map_id_rejected(self):
        attrs = deepcopy(ATTRS)
        attrs['maps'][1]['id'] = 2
        self.assertFalse(self.c.map_catalog(attrs))

    def test_duplicate_map_name_rejected(self):
        attrs = deepcopy(ATTRS)
        attrs['maps'][1]['name'] = '1OG'
        self.assertFalse(self.c.map_catalog(attrs))

    def test_invalid_map_record_rejected(self):
        attrs = deepcopy(ATTRS)
        attrs['maps'].append({'name': '1OG'})
        self.assertFalse(self.c.map_catalog(attrs))

    def test_duplicate_segment_rejected_on_affected_map(self):
        attrs = deepcopy(ATTRS)
        attrs['rooms']['1OG'].append({'id': 6})
        self.assertNotIn(2, self.c.map_catalog(attrs))

    def test_map_specific_conflicts(self):
        rooms = {'a': {'vacuum': 'vacuum.one', 'segment': 6, 'map_id': 2},
                 'b': {'vacuum': 'vacuum.one', 'segment': 6, 'map_id': 178}}
        self.assertFalse(self.rc.conflicts(rooms))
        rooms['b']['map_id'] = 2
        self.assertTrue(self.rc.conflicts(rooms))
        del rooms['b']['map_id']
        self.assertTrue(self.rc.conflicts(rooms))

    def test_shortcut_profiles_are_read_only_and_exclude_coordinates(self):
        attrs = {'shortcuts': {'1': {'id': 1, 'map_id': 2, 'name': 'Profile', 'tasks': [[
            {'task_type': 1, 'segment_id': 6, 'wetness_level': 16, 'coords': [1, 2]},
            {'task_type': 2, 'coords': [3, 4]}]]}}}
        original = deepcopy(attrs)
        profiles = self.c.shortcut_profiles(attrs)
        self.assertEqual(profiles[0]['profiles'], [{'segment_id': 6, 'wetness_level': 16}])
        profiles[0]['profiles'][0]['wetness_level'] = 1
        self.assertEqual(attrs, original)


class CompletionTests(unittest.TestCase):
    def setUp(self):
        self.mod, _ = fixtures.load_manager()
        self.c = self.mod.completion
        self.now = fixtures.SLOT.timestamp()
        self.before = {'state': 'docked', 'map_id': 2, 'count': 292,
                       'history': {'old': {'timestamp': self.now - 3600}}}
        self.batch = {'at': fixtures.SLOT.isoformat(), 'status': 'sent',
                      'jobs': {'a': {'segment': 6}, 'b': {'segment': 7}},
                      'evidence': self.c.baseline(self.before, 2)}

    def observe(self, completed=None, skipped=None, **extra):
        snapshot = {**self.before, 'state': 'cleaning', 'active_segments': [6, 7],
                    'completed_segments': completed, 'skipped_segments': skipped, **extra}
        self.assertIsNone(self.c.evaluate(self.batch, snapshot))

    def finish(self, blocked=None, completed=True, **extra):
        row = {'timestamp': self.now + 1, 'status': 'Room cleaning', 'completed': completed}
        if blocked is not None:
            row['blocked_rooms'] = blocked
        snapshot = {**self.before, 'state': 'docked', 'count': 293, 'task_status': 'completed',
                    'history': {'fresh': row}, **extra}
        return self.c.evaluate(self.batch, snapshot)

    def test_confirm_all_with_segment_evidence(self):
        self.observe([6, 7])
        self.assertEqual(self.finish(), ['a', 'b'])

    def test_completed_true_but_blocked_room_requeued(self):
        self.observe([6])
        self.assertEqual(self.finish({'7': 'Blocked by door'}), ['a'])

    def test_blocked_overrides_positive_segment(self):
        self.observe([6, 7])
        self.assertEqual(self.finish({'7': 'Blocked by door'}), ['a'])

    def test_completed_true_is_not_room_evidence(self):
        self.observe()
        self.assertIsNone(self.finish({'7': 'Blocked by door'}))
        self.assertEqual(self.batch['evidence']['blocked'], [7])

    def test_all_blocked_can_be_requeued(self):
        self.observe()
        self.assertEqual(self.finish({'6': 'Blocked by door', '7': 'Blocked by door'}, False), [])

    def test_skipped_room_is_failure(self):
        self.observe([6], [7])
        self.assertEqual(self.finish(), ['a'])

    def test_no_observed_start_no_auto_result(self):
        self.assertIsNone(self.finish({'6': 'Blocked by door', '7': 'Blocked by door'}))

    def test_previous_history_not_used(self):
        self.observe([6, 7])
        self.assertIsNone(self.finish(history=self.before['history']))

    def test_counter_jump_invalidates(self):
        self.observe([6, 7])
        self.assertIsNone(self.finish(count=294))
        self.assertTrue(self.batch['evidence']['invalid'])

    def test_map_change_invalidates(self):
        self.observe([6, 7], map_id=178)
        self.assertTrue(self.batch['evidence']['invalid'])
        self.assertIsNone(self.finish())

    def test_different_active_job_invalidates(self):
        self.observe(active_segments=[6])
        self.assertTrue(self.batch['evidence']['invalid'])

    def test_malformed_blocked_rooms_does_not_confirm(self):
        self.observe([6, 7])
        self.assertIsNone(self.finish({'bad': 'Blocked by door'}))

    def test_interrupted_run_not_marked_success(self):
        self.observe([6, 7])
        self.assertIsNone(self.finish(completed=False))

    def test_stale_segment_list_refuses_baseline(self):
        self.assertIsNone(self.c.baseline({**self.before, 'completed_segments': [6]}, 2))

    def test_uncertain_dispatch_never_confirmed(self):
        self.observe([6, 7])
        self.batch['status'] = 'uncertain'
        self.assertIsNone(self.finish())


class MapAndMonitorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mod, self.clock = fixtures.load_manager()
        self.rooms = {'a': {'name':'Kitchen', 'vacuum':'vacuum.one', 'segment':6, 'map_id':2, 'map_name':'1OG'},
                      'b': {'name':'Closet', 'vacuum':'vacuum.one', 'segment':6, 'map_id':178, 'map_name':'DG'},
                      'c': {'name':'Bath', 'vacuum':'vacuum.one', 'segment':7, 'map_id':2, 'map_name':'1OG'}}
        self.hass = SimpleNamespace(state=fixtures.CoreState.running, states=Mock())
        self.hass.states.get.return_value = SimpleNamespace(state='docked', attributes=deepcopy(ATTRS))
        self.entry = SimpleNamespace(entry_id='test', data={'rooms':self.rooms}, options={'batch_policies':{'vacuum.one':{'enabled':False}}})
        self.m = self.mod.Manager(self.hass, self.entry, self.rooms)
        self.before = {'state':'docked', 'map_id':2, 'count':292, 'history':{'old':{'timestamp':fixtures.SLOT.timestamp()-3600}}}
        self.m.adapter = SimpleNamespace(ready=Mock(return_value=True), send=AsyncMock(), telemetry=Mock(return_value=self.before))
        await self.m.load()
        await self.m.enable(True)

    async def test_only_active_floor_sent(self):
        for key in self.rooms:
            await self.m.request(key)
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [6, 7])
        self.assertIsNotNone(self.m.state['rooms']['b']['pending'])

    async def test_legacy_mapping_blocked_on_numeric_maps(self):
        self.assertFalse(self.m.mapping_valid({'vacuum':'vacuum.one', 'segment':6}))

    async def test_map_rename_does_not_lose_id_binding(self):
        attrs = self.hass.states.get.return_value.attributes
        attrs['maps'][0]['name'] = attrs['selected_map'] = 'Renamed'
        attrs['rooms']['Renamed'] = attrs['rooms'].pop('1OG')
        self.assertTrue(self.m.mapping_valid(self.rooms['a']))

    async def test_monitor_resolves_and_preserves_new_request(self):
        await self.m.request('a')
        await self.m.request('c')
        await self.m.tick(fixtures.SLOT)
        await self.m.request('a')
        self.m.adapter.telemetry.return_value = {**self.before, 'state':'cleaning', 'active_segments':[6,7], 'completed_segments':[6]}
        await self.m.monitor(fixtures.SLOT)
        self.m.adapter.telemetry.return_value = {**self.before, 'count':293, 'task_status':'completed',
            'history':{'new':{'timestamp':fixtures.SLOT.timestamp()+1,'status':'Room cleaning','completed':True,'blocked_rooms':{'7':'Blocked by door'}}}}
        self.clock.utcnow.return_value = fixtures.SLOT + timedelta(minutes=10)
        await self.m.monitor(fixtures.SLOT)
        self.assertFalse(self.m.state['active'])
        self.assertIsNotNone(self.m.state['rooms']['a']['last_success'])
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertIsNotNone(self.m.state['rooms']['c']['pending'])
        self.assertIsNone(self.m.state['rooms']['c']['last_success'])
        self.m.adapter.send.assert_awaited_once()

    async def test_restart_disables_unobserved_automatic_resolution(self):
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        new = self.mod.Manager(self.hass,self.entry,self.rooms)
        new.store = self.m.store
        await new.load()
        self.assertTrue(new.state['active']['vacuum.one']['evidence']['invalid'])

    async def test_counter_changes_during_reservation_no_send(self):
        await self.m.request('a')
        def change(data):
            if data['active']:
                self.m.adapter.telemetry.return_value = {**self.before, 'count':293}
        self.m.store.on_save = change
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_monitor_storage_failure_keeps_batch(self):
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.telemetry.return_value = {**self.before,'state':'cleaning','active_segments':[6],'completed_segments':[6]}
        self.m.store.fail = True
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.monitor(fixtures.SLOT)
        self.assertFalse(self.m.state['active']['vacuum.one']['evidence']['matched'])
