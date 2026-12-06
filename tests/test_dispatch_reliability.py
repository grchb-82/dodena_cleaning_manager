"""Regression coverage for dispatch diagnostics and mode-dependent controls."""
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import test_manager as fixtures
import test_room_profiles as profile_fixtures
import test_dreame_capabilities as completion_fixtures
import test_dreame_adapter as adapter_fixtures
import test_sensor as sensor_fixtures


class ModeTransitionTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = profile_fixtures.ProfileAdapterTests.asyncSetUp
    entry = staticmethod(profile_fixtures.ProfileAdapterTests.entry)

    async def test_mop_control_unlocked_by_mode_change(self):
        wet = self.values['number.room_wet']
        wet.state = 'unavailable'
        original = self.hass.services.async_call.side_effect

        async def change(domain, service, data, **kwargs):
            await original(domain, service, data, **kwargs)
            if data['entity_id'] == 'select.renamed_mode':
                wet.state = '20'

        self.hass.services.async_call.side_effect = change
        await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.assertTrue(self.adapter.confirmed('vacuum.one', [self.room]))
        self.assertEqual(wet.state, '14')
        self.assertEqual(self.hass.services.async_call.await_args_list[0].args[2]['entity_id'],
                         'select.renamed_mode')

    async def test_suction_unlocked_by_switching_from_mop(self):
        self.values['select.renamed_mode'].state = 'mopping'
        self.entries.append(self.entry('select.suction', 'mac_room_6_suction_level'))
        suction = SimpleNamespace(state='unavailable', attributes={'options': ['unavailable']})
        self.values['select.suction'] = suction
        original = self.hass.services.async_call.side_effect

        async def change(domain, service, data, **kwargs):
            await original(domain, service, data, **kwargs)
            if data['entity_id'] == 'select.renamed_mode':
                suction.state = 'standard'
                suction.attributes['options'] = ['standard', 'strong']

        self.hass.services.async_call.side_effect = change
        room = {'segment': 6, 'cleaning_mode': 'sweeping', 'suction_level': 'strong'}
        await self.adapter.apply('vacuum.one', [room], lambda: True)
        self.assertEqual(suction.state, 'strong')

    async def test_delayed_availability_waits_without_unverified_write(self):
        wet = self.values['number.room_wet']
        wet.state = 'unavailable'
        async def unlock(_):
            wet.state = '20'
        with patch.object(self.module.asyncio, 'sleep', side_effect=unlock):
            await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.assertEqual(wet.state, '14')

    async def test_control_still_unavailable_blocks_start_preparation(self):
        self.values['number.room_wet'].state = 'unavailable'
        with patch.object(self.module.asyncio, 'sleep', new=AsyncMock()):
            with self.assertRaisesRegex(self.module.ProfileError, 'number.room_wet'):
                await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.assertEqual(self.hass.services.async_call.await_count, 1)

    async def test_unavailable_without_mode_change_preflight_is_strict(self):
        self.values['select.renamed_mode'].state = self.room['cleaning_mode']
        self.values['number.room_wet'].state = 'unavailable'
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_disabled_entity_is_not_deferred(self):
        self.entries[2].disabled_by = 'user'
        self.values['number.room_wet'].state = 'unavailable'
        with self.assertRaises(self.module.ProfileError):
            await self.adapter.apply('vacuum.one', [self.room], lambda: True)
        self.hass.services.async_call.assert_not_awaited()

    async def test_customized_switch_fallback_and_conflict(self):
        self.values['vacuum.one'].attributes.pop('customized_cleaning')
        self.entries.append(self.entry('switch.renamed_custom', 'mac_customized_cleaning'))
        self.values['switch.renamed_custom'] = SimpleNamespace(state='on', attributes={})
        self.assertTrue(self.adapter.customized('vacuum.one'))
        self.values['vacuum.one'].attributes['customized_cleaning'] = False
        self.assertFalse(self.adapter.customized('vacuum.one'))
        self.values['vacuum.one'].attributes['customized_cleaning'] = True
        self.values['switch.renamed_custom'].state = 'off'
        self.assertFalse(self.adapter.customized('vacuum.one'))
        self.hass.services.async_call.assert_not_awaited()

    async def test_foreign_switch_is_not_used(self):
        self.values['vacuum.one'].attributes.clear()
        self.entries.append(self.entry('switch.foreign', 'mac_customized_cleaning', device_id='other'))
        self.values['switch.foreign'] = SimpleNamespace(state='on', attributes={})
        self.assertFalse(self.adapter.customized('vacuum.one'))


class DispatchDiagnosticTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ManagerTests.asyncSetUp
    request = fixtures.ManagerTests.request

    async def test_profile_error_persisted_and_queue_restored(self):
        self.m.rooms['a'].update(map_id=2, cleaning_mode='mopping')
        self.entry.options['rooms'] = deepcopy(self.m.rooms)
        self.m.mapping_valid = Mock(return_value=True)
        self.m.room_profiles = SimpleNamespace(apply=AsyncMock(side_effect=self.mod.ProfileError('Room setting unavailable: select.one_room_1_cleaning_mode')),
                                               confirmed=Mock(return_value=True))
        await self.request('a')
        before = deepcopy(self.m.state['rooms']['a']['pending'])
        await self.m.tick(fixtures.SLOT)
        issue = self.m.state['start_errors']['vacuum.one']
        self.assertEqual(issue['code'], 'profile_preparation_failed')
        self.assertIn('select.one_room_1_cleaning_mode', issue['detail'])
        self.assertEqual(issue['segments'], [1])
        self.assertEqual(self.m.state['rooms']['a']['pending'], before)
        self.assertEqual(self.m.state, self.m.store.disk)
        self.m.adapter.send.assert_not_awaited()
        self.m.room_profiles.apply.side_effect = None
        await self.m.clean_now('vacuum.one')
        self.assertNotIn('vacuum.one', self.m.state['start_errors'])
        self.assertEqual(self.m.state['active']['vacuum.one']['dispatch_service'],
                         'dreame_vacuum.vacuum_clean_segment')

    async def test_expired_slot_diagnostic(self):
        await self.request('a')
        def expire(data):
            if data['active']:
                self.clock.utcnow.return_value = fixtures.SLOT + timedelta(minutes=1)
        self.m.store.on_save = expire
        await self.m.tick(fixtures.SLOT)
        self.assertEqual(self.m.state['start_errors']['vacuum.one']['code'], 'dispatch_minute_expired')
        self.m.adapter.send.assert_not_awaited()

    async def test_uncertain_send_diagnostic_survives_later_tick(self):
        await self.request('a')
        self.m.adapter.send.side_effect = RuntimeError('sensitive vendor message')
        await self.m.tick(fixtures.SLOT)
        issue = deepcopy(self.m.state['start_errors']['vacuum.one'])
        self.assertEqual(issue['code'], 'dispatch_uncertain')
        self.assertNotIn('sensitive', issue['detail'])
        await self.request('b')
        self.clock.utcnow.return_value = fixtures.SLOT + timedelta(hours=1)
        await self.m.tick(self.clock.utcnow.return_value)
        self.assertEqual(self.m.state['start_errors']['vacuum.one'], issue)
        self.assertEqual(self.m.adapter.send.await_count, 1)

    async def test_invalid_segment_stays_queued_without_reservation(self):
        self.m.rooms['a']['segment'] = True
        self.entry.options['rooms'] = deepcopy(self.m.rooms)
        await self.request('a')
        await self.m.clean_now('vacuum.one')
        self.assertEqual(self.m.state['start_errors']['vacuum.one']['code'], 'invalid_segments')
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertFalse(self.m.state['active'])
        self.m.adapter.send.assert_not_awaited()

    async def test_bad_stored_room_timestamp_normalized(self):
        self.m.store.disk['rooms']['a'].update(interval=1, last_success='unknown',
            last_cancel='unavailable', last_request=15, last_vacuum='invalid', last_mop='2026-01-01')
        await self.m.load()
        self.assertTrue(all(self.m.state['rooms']['a'][f] is None for f in self.mod.model.ROOM_TIMESTAMPS))
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])

    async def test_bad_success_keeps_valid_cancel_anchor(self):
        now = fixtures.SLOT.isoformat()
        self.assertFalse(self.mod.model.interval_due(1, 'unknown', now, now))
        self.assertTrue(self.mod.model.interval_due(1, 'unknown', 'unavailable', now))

    async def test_sensor_attributes_snapshot(self):
        await self.request('a')
        self.m.adapter.ready.return_value = False
        await self.m.clean_now('vacuum.one')
        sensor = sensor_fixtures.load_sensor().StartErrorSensor(self.m)
        self.assertEqual(sensor.native_value, 'robot_not_ready')
        published = sensor.extra_state_attributes
        published['robots']['vacuum.one']['rooms'].clear()
        self.assertEqual(self.m.state['start_errors']['vacuum.one']['rooms'], ['a'])


class CompletionReliabilityTests(unittest.TestCase):
    setUp = completion_fixtures.CompletionTests.setUp
    observe = completion_fixtures.CompletionTests.observe
    finish = completion_fixtures.CompletionTests.finish

    def test_fractional_command_timestamp_accepts_whole_second_history(self):
        self.batch['at'] = self.batch['command_at'] = (fixtures.SLOT + timedelta(microseconds=500000)).isoformat()
        self.observe([6, 7])
        self.assertEqual(self.finish(history={'fresh': {'timestamp': self.now, 'status': 'Room cleaning',
                                                        'completed': True}}), ['a', 'b'])

    def test_zone_task_invalidates_even_if_segment_attributes_match(self):
        self.observe([6, 7], task_status='zone_cleaning')
        self.assertTrue(self.batch['evidence']['invalid'])
        self.assertEqual(self.batch['evidence']['review'], 'non_room_task')
        self.assertIsNone(self.finish())

    def test_stale_non_room_status_at_dock_does_not_invalidate(self):
        self.assertIsNone(self.c.evaluate(self.batch, {**self.before, 'task_status':'zone_cleaning'}))
        self.assertFalse(self.batch['evidence']['invalid'])

    def test_zone_history_never_confirms(self):
        self.observe([6, 7])
        self.assertIsNone(self.finish(history={'fresh': {'timestamp': self.now+1, 'status':'Zone cleaning', 'completed':True}}))
        self.assertEqual(self.batch['evidence']['review'], 'non_room_history')
        self.assertTrue(self.batch['evidence']['invalid'])

    def test_last_completion_observed_while_returning(self):
        self.observe([6])
        self.observe([6, 7], state='returning')
        self.assertEqual(self.finish(), ['a','b'])

    def test_command_timestamp_rejects_history_before_actual_dispatch(self):
        self.batch['command_at'] = (fixtures.SLOT+timedelta(seconds=10)).isoformat()
        self.observe([6,7])
        self.assertIsNone(self.finish())


class SegmentServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        adapter_fixtures.TelemetryTests.setUp(self)
        self.hass.services.async_call = AsyncMock()

    async def test_only_segment_service_called(self):
        await self.adapter.send('vacuum.robot', [6, 7])
        self.hass.services.async_call.assert_awaited_once_with('dreame_vacuum', 'vacuum_clean_segment',
            {'entity_id':'vacuum.robot','segments':[6,7]}, blocking=True)

    async def test_invalid_segments_never_dispatched(self):
        for segments in ([], [0], [True], [1,1], [[1,2,3,4]], [256], ['6']):
            with self.subTest(segments=segments):
                with self.assertRaises(ValueError):
                    await self.adapter.send('vacuum.robot', segments)
        self.hass.services.async_call.assert_not_awaited()


class MonitorEventTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = completion_fixtures.MapAndMonitorTests.asyncSetUp

    async def test_robot_event_observes_and_rejects_non_room_task(self):
        await self.m.request('a')
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.telemetry.return_value = {**self.before, 'state': 'cleaning',
            'active_segments': [6], 'completed_segments': [6], 'task_status': 'zone_cleaning'}
        await self.m.robot_changed(SimpleNamespace(data={'entity_id':'vacuum.one'}))
        self.assertTrue(self.m.state['active']['vacuum.one']['evidence']['invalid'])
        self.assertEqual(self.m.state['start_errors']['vacuum.one']['code'], 'non_room_task')
        self.assertIsNone(self.m.state['rooms']['a']['last_success'])
        self.m.adapter.send.assert_awaited_once()

    async def test_robot_event_without_active_batch_ignored(self):
        self.m.adapter.telemetry.reset_mock()
        await self.m.robot_changed(SimpleNamespace(data={'entity_id':'vacuum.one'}))
        self.m.adapter.telemetry.assert_not_called()

    async def test_event_subscription_removed_on_stop(self):
        import sys
        unsubscribe = Mock()
        tracker = Mock(return_value=unsubscribe)
        with patch.dict(sys.modules, {'homeassistant.helpers.event': fixtures.module(
                'event', async_track_state_change_event=tracker)}):
            self.m.start()
        tracker.assert_called_once_with(self.m.hass, ['vacuum.one'], self.m.robot_changed)
        await self.m.stop()
        unsubscribe.assert_called_once()
        self.assertIsNone(self.m.state_unsub)


class TimestampSensorTests(unittest.TestCase):
    def test_invalid_room_sensor_state_is_unknown(self):
        sensor = sensor_fixtures.load_sensor().RoomTime(SimpleNamespace(), 'a', 'last_success', 'Last cleaning')
        for value in ('unknown', 'unavailable', 'not a date', '2026-01-01', 12, None):
            sensor.room = {'last_success': value}
            self.assertIsNone(sensor.native_value)
        sensor.room = {'last_success': fixtures.SLOT.isoformat()}
        self.assertEqual(sensor.native_value, fixtures.SLOT)
