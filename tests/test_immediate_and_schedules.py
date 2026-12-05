"""Regression and safety tests for scoped dispatch, schedules and job profiles."""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import test_manager as fixtures
import test_optimizer as pure
import test_interval_configuration as intervals
import test_discovery_flow as flow_fixtures


class ImmediateTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.ManagerTests.asyncSetUp

    def configure(self, key='a', **settings):
        self.m.rooms[key].update(settings)
        self.entry.options['rooms'] = deepcopy(self.m.rooms)

    def explicit(self, **settings):
        self.configure(map_id=2, cleaning_mode='sweeping_and_mopping',
                       suction_level='standard', wetness_level=14, **settings)
        self.m.mapping_valid = Mock(return_value=True)
        self.m.room_profiles = SimpleNamespace(apply=AsyncMock(), confirmed=Mock(return_value=True))

    async def resolve(self, successful):
        batch = self.m.state['active']['vacuum.one']
        await self.m.resolve('vacuum.one', batch['id'], successful)

    async def test_single_does_not_dispatch_other_pending_rooms(self):
        await self.m.enable(False)
        await self.m.request('b')
        await self.m.request('c')
        await self.m.clean_room_now('a')
        self.m.adapter.send.assert_awaited_once_with('vacuum.one', [1])
        self.assertTrue(all(self.m.state['rooms'][k]['pending'] for k in ('b','c')))
        self.assertIsNone(self.m.state['last_slot'])

    async def test_single_busy_keeps_queue_and_deduplicates(self):
        self.m.adapter.ready.return_value = False
        await self.m.clean_room_now('a')
        job = deepcopy(self.m.state['rooms']['a']['pending'])
        await self.m.clean_room_now('a')
        self.assertEqual(self.m.state['rooms']['a']['pending'], job)
        self.m.adapter.send.assert_not_awaited()

    async def test_concurrent_single_all_and_queue_no_duplicate(self):
        await asyncio.gather(self.m.clean_room_now('a'), self.m.clean_all_now(), self.m.clean_now())
        self.assertEqual([x.args for x in self.m.adapter.send.await_args_list],
                         [('vacuum.one',[1]), ('vacuum.two',[1])])
        self.assertIsNone(self.m.state['rooms']['a']['pending'])
        self.assertIsNotNone(self.m.state['rooms']['b']['pending'])

    async def test_single_paused_unknown_and_unassigned(self):
        await self.m.room_enable('a',False)
        self.configure('b',vacuum='',segment=0)
        for key in ('a','b','missing'):
            with self.assertRaises(fixtures.HomeAssistantError):
                await self.m.clean_room_now(key)
        self.m.adapter.send.assert_not_awaited()
        self.assertTrue(all(not r['pending'] for r in self.m.state['rooms'].values()))

    async def test_all_queues_only_enabled_assigned_rooms(self):
        self.configure('b', vacuum='', segment=0)
        await self.m.room_enable('c', False)
        await self.m.clean_all_now()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one',[1])
        self.assertIsNone(self.m.state['rooms']['b']['pending'])
        self.assertIsNone(self.m.state['rooms']['c']['pending'])

    async def test_all_respects_cap(self):
        self.m.policies['vacuum.one'] = {'min_rooms':1,'max_rooms':1}
        self.entry.options['batch_policies'] = deepcopy(self.m.policies)
        await self.m.clean_all_now()
        self.assertEqual(self.m.adapter.send.await_args_list[0].args, ('vacuum.one',[1]))
        self.assertIsNotNone(self.m.state['rooms']['b']['pending'])

    async def test_single_store_failure_no_send(self):
        self.m.store.fail=True
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.clean_room_now('a')
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNone(self.m.state['rooms']['a']['pending'])

    async def test_shutdown_refuses_new_work(self):
        self.hass.state = fixtures.CoreState.stopping
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.clean_all_now()
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.clean_room_now('a')
        self.m.adapter.send.assert_not_awaited()

    async def test_override_applies_only_to_one_job_then_normal(self):
        self.explicit()
        original = deepcopy(self.m.rooms)
        await self.m.clean_room_now('a', {'cleaning_mode':'mopping','wetness_level':20})
        actual = self.m.room_profiles.apply.await_args.args[1][0]
        self.assertEqual((actual['cleaning_mode'],actual['wetness_level']), ('mopping',20))
        self.assertEqual(self.m.rooms,original)
        await self.resolve(['a'])
        self.assertIsNone(self.m.state['rooms']['a'].get('last_vacuum'))
        self.assertEqual(self.m.state['rooms']['a']['last_mop'], fixtures.SLOT.isoformat())
        await self.m.clean_room_now('a')
        actual = self.m.room_profiles.apply.await_args.args[1][0]
        self.assertEqual((actual['cleaning_mode'],actual['wetness_level']), ('sweeping_and_mopping',14))

    async def test_override_unknown_and_inherited_values_rejected(self):
        self.explicit()
        for value in ({'segment':9}, {'suction_level':'inherit'}, {'cleaning_times':2},
                      {'wetness_level':True}, {'wetness_level':33}, {}, [], {'water_volume':'high'}):
            with self.subTest(value=value), self.assertRaises(fixtures.HomeAssistantError):
                await self.m.clean_room_now('a',value)
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNone(self.m.state['rooms']['a']['pending'])

    async def test_override_preparation_failure_persists_exact_job(self):
        self.explicit()
        self.m.room_profiles.confirmed.return_value = False
        await self.m.clean_room_now('a', {'wetness_level':20})
        self.m.adapter.send.assert_not_awaited()
        pending = deepcopy(self.m.state['rooms']['a']['pending'])
        self.assertEqual(pending['profile_override']['wetness_level'],20)
        self.assertNotIn('executed_mode',pending)
        new = self.mod.Manager(self.hass,self.entry,self.m.rooms)
        new.store = self.m.store
        await new.load()
        self.assertEqual(new.state['rooms']['a']['pending'],pending)
        self.m.room_profiles.confirmed.return_value=True
        await self.m.clean_now()
        self.m.adapter.send.assert_awaited_once_with('vacuum.one',[1])

    async def test_override_conflicting_new_request_does_not_replace(self):
        self.explicit()
        self.m.adapter.ready.return_value=False
        await self.m.clean_room_now('a',{'wetness_level':20})
        pending=deepcopy(self.m.state['rooms']['a']['pending'])
        for fn in (self.m.request('a'), self.m.clean_room_now('a',{'wetness_level':22})):
            with self.assertRaises(fixtures.HomeAssistantError):
                await fn
        self.assertEqual(self.m.state['rooms']['a']['pending'],pending)

    async def test_active_special_rejects_followup_and_failed_job_preserved(self):
        self.explicit()
        await self.m.clean_room_now('a',{'wetness_level':20})
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.request('a')
        await self.m.clean_room_now('a')
        self.assertIsNone(self.m.state['rooms']['a']['pending'])
        await self.resolve([])
        self.assertEqual(self.m.state['rooms']['a']['pending']['profile_override']['wetness_level'],20)
        self.assertIsNone(self.m.state['rooms']['a'].get('last_mop'))

    async def test_pending_override_blocks_normal_profile_edit(self):
        self.explicit()
        self.m.adapter.ready.return_value=False
        await self.m.clean_room_now('a',{'wetness_level':20})
        changed=deepcopy(self.m.rooms)
        changed['a']['wetness_level']=18
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration(changed)

    async def test_separate_intervals_combine_then_mop_only_due(self):
        self.explicit(vacuum_interval_hours=48,mop_interval_hours=24)
        await self.m.tick(fixtures.SLOT)
        self.assertEqual(self.m.state['active']['vacuum.one']['jobs']['a']['executed_mode'],'sweeping_and_mopping')
        await self.resolve(['a'])
        self.clock.utcnow.return_value = fixtures.SLOT + timedelta(hours=24)
        await self.m.tick(self.clock.utcnow.return_value)
        self.assertEqual(self.m.state['active']['vacuum.one']['jobs']['a']['executed_mode'],'mopping')
        await self.resolve(['a'])
        room=self.m.state['rooms']['a']
        self.assertEqual(room['last_vacuum'],fixtures.SLOT.isoformat())
        self.assertEqual(room['last_mop'],self.clock.utcnow.return_value.isoformat())

    async def test_override_rejected_if_separate_tasks_pending(self):
        self.explicit(vacuum_interval_hours=24)
        await self.m.enable(False)
        await self.m.tick(fixtures.SLOT)
        pending=deepcopy(self.m.state['rooms']['a']['pending'])
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.clean_room_now('a',{'wetness_level':20})
        self.assertEqual(self.m.state['rooms']['a']['pending'],pending)

    async def test_window_rechecked_after_reservation(self):
        self.hass.config=SimpleNamespace(time_zone='Europe/Berlin')
        self.m.policies['vacuum.one']={'enabled':False,'window_enabled':True,'window_start':'11:00','window_end':'11:31'}
        self.entry.options['batch_policies']=deepcopy(self.m.policies)
        def delay(data):
            if data['active']:
                self.clock.utcnow.return_value = fixtures.SLOT + timedelta(minutes=1)
        self.m.store.on_save=delay
        await self.m.clean_room_now('a')
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.assertFalse(self.m.state['active'])

    async def test_window_blocks_automatic_and_manual_but_collects(self):
        self.hass.config=SimpleNamespace(time_zone='Europe/Berlin')
        self.m.policies['vacuum.one']={'enabled':False,'window_enabled':True,'window_start':'12:00','window_end':'20:00'}
        self.entry.options['batch_policies']=deepcopy(self.m.policies)
        await self.m.interval('a',1)
        await self.m.tick(fixtures.SLOT)
        await self.m.clean_now()
        await self.m.clean_room_now('a')
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])
        self.clock.utcnow.return_value = fixtures.SLOT+timedelta(hours=1)
        await self.m.tick(self.clock.utcnow.return_value)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one',[1])

    async def test_queued_override_batches_with_normal_rooms(self):
        self.explicit()
        self.configure('b',map_id=2,cleaning_mode='sweeping')
        await self.m.request('a',True,{'wetness_level':20})
        await self.m.request('b')
        self.m.adapter.send.assert_not_awaited()
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_awaited_once_with('vacuum.one',[1,2])
        jobs=self.m.state['active']['vacuum.one']['jobs']
        self.assertEqual(jobs['a']['profile_override']['wetness_level'],20)
        self.assertTrue(jobs['a']['urgent'])
        self.assertNotIn('profile_override',jobs['b'])

    async def test_separate_schedule_waits_while_override_is_pending(self):
        self.explicit(vacuum_interval_hours=24,mop_interval_hours=48)
        await self.m.enable(False)
        await self.m.request('a',override={'cleaning_mode':'mopping'})
        old=deepcopy(self.m.state['rooms']['a']['pending'])
        await self.m.tick(fixtures.SLOT)
        self.assertEqual(self.m.state['rooms']['a']['pending'],old)
        await self.m.clean_now()
        await self.resolve(['a'])
        self.clock.utcnow.return_value=fixtures.SLOT+timedelta(hours=1)
        await self.m.tick(self.clock.utcnow.return_value)
        self.assertEqual(self.m.state['rooms']['a']['pending']['tasks'],['vacuum'])

    async def test_failed_separate_request_keeps_tasks(self):
        self.explicit(vacuum_interval_hours=24)
        self.m.room_profiles.confirmed.return_value=False
        await self.m.tick(fixtures.SLOT)
        self.m.adapter.send.assert_not_awaited()
        self.assertEqual(self.m.state['rooms']['a']['pending']['tasks'],['vacuum'])
        self.assertIsNone(self.m.state['rooms']['a'].get('last_vacuum'))

    async def test_window_closes_during_profile_preparation(self):
        self.explicit()
        self.hass.config=SimpleNamespace(time_zone='Europe/Berlin')
        self.m.policies['vacuum.one']={'enabled':False,'window_enabled':True,'window_start':'11:00','window_end':'11:31'}
        self.entry.options['batch_policies']=deepcopy(self.m.policies)
        async def change(*args):
            self.clock.utcnow.return_value=fixtures.SLOT+timedelta(minutes=1)
        self.m.room_profiles.apply.side_effect=change
        await self.m.clean_room_now('a')
        self.m.adapter.send.assert_not_awaited()
        self.assertIsNotNone(self.m.state['rooms']['a']['pending'])

    async def test_both_due_prefers_configured_sequential_mode(self):
        self.explicit(vacuum_interval_hours=24,mop_interval_hours=48)
        self.configure(cleaning_mode='mopping_after_sweeping')
        await self.m.tick(fixtures.SLOT)
        job=self.m.state['active']['vacuum.one']['jobs']['a']
        self.assertEqual(job['executed_mode'],'mopping_after_sweeping')
        await self.resolve(['a'])
        self.assertEqual(self.m.state['rooms']['a']['last_vacuum'],self.m.state['rooms']['a']['last_mop'])

    async def test_staged_interval_cannot_overwrite_number_change(self):
        await self.m.interval('a',24)
        changed=deepcopy(self.m.rooms)
        self.mod.room_config.stage_interval(changed['a'],72,24)
        await self.m.interval('a',48)
        with self.assertRaises(fixtures.HomeAssistantError):
            await self.m.prepare_configuration(changed)
        self.assertEqual(self.m.state['rooms']['a']['interval'],48)
        self.assertFalse(self.m.configuration_pending)


class PureScheduleTests(unittest.TestCase):
    def setUp(self):
        self.model=pure.model
        self.rooms=deepcopy(pure.ROOMS)
        self.state=self.model.new_state()
        self.model.ensure_rooms(self.state,self.rooms)
        self.now=pure.NOW.isoformat()
        self.room=self.state['rooms']['a']
        self.config=self.rooms['a']
        self.config.update(cleaning_mode='sweeping_and_mopping',vacuum_interval_hours=24,mop_interval_hours=48)

    def test_separate_due_precedes_general_interval(self):
        self.room.update(interval=1,last_vacuum=self.now,last_mop=self.now)
        self.assertFalse(self.model.due(self.state,'a',self.now,self.config))
        self.model.collect_due(self.state,self.rooms,self.now)
        self.assertIsNone(self.room['pending'])

    def test_independent_tasks_and_queue_age(self):
        self.room['last_mop']=self.now
        self.model.collect_due(self.state,self.rooms,self.now)
        job=deepcopy(self.room['pending'])
        self.assertEqual(job['tasks'],['vacuum'])
        later=(pure.NOW+timedelta(hours=48)).isoformat()
        self.model.collect_due(self.state,self.rooms,later)
        self.assertEqual(self.room['pending'],dict(job,tasks=['vacuum','mop']))

    def test_cancellation_does_not_fake_individual_success(self):
        self.model.collect_due(self.state,self.rooms,self.now)
        self.model.cancel(self.state,'a',self.now)
        self.assertFalse(self.model.due_tasks(self.state,'a',self.now,self.config))
        self.assertIsNone(self.room.get('last_mop'))

    def test_invalid_schedule_values_and_inherit(self):
        for bad in (-1,721,1.5,True,float('nan'),'24'):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                self.model.separate_intervals(dict(self.config,vacuum_interval_hours=bad))
        with self.assertRaises(ValueError):
            self.model.separate_intervals(dict(self.config,cleaning_mode='inherit'))

    def test_no_guessed_legacy_timestamp(self):
        self.room['last_success']=self.now
        self.assertEqual(self.model.due_tasks(self.state,'a',self.now,self.config),('vacuum','mop'))

    def test_cap_while_optimization_disabled(self):
        for key in 'abc':
            self.model.request(self.state,key,self.now)
        plan=pure.optimizer.plan_batch(self.state,self.rooms,pure.ROBOT,list('abc'),self.now,
                       {pure.ROBOT:{'enabled':False,'min_rooms':1,'max_rooms':1}})
        self.assertEqual(plan.pending,('a',))

    def test_lookahead_does_not_guess_special_profile(self):
        self.model.request(self.state,'b',self.now)
        self.room.update(interval=2,last_success=(pure.NOW-timedelta(hours=1)).isoformat())
        plan=pure.optimizer.plan_batch(self.state,self.rooms,pure.ROBOT,['b'],self.now,
                       {pure.ROBOT:{'min_rooms':1,'lookahead_hours':10}})
        self.assertEqual(plan.early,())

    def test_offset_anchors_are_compared_chronologically(self):
        self.assertFalse(self.model.interval_due(2,'2026-12-05T12:00:00+02:00',
                         '2026-12-05T11:00:00+00:00','2026-12-05T12:00:00+00:00'))

    def test_window_half_open_overnight_and_dst(self):
        w=pure.optimizer.windows
        policy={'window_enabled':True,'window_start':'22:00','window_end':'06:00'}
        for utc,expected in [('2026-12-05T21:00:00+00:00',True),('2026-12-06T04:59:00+00:00',True),('2026-12-06T05:00:00+00:00',False)]:
            self.assertEqual(w.allows(policy,datetime.fromisoformat(utc),'Europe/Berlin'),expected)
        repeated={'window_enabled':True,'window_start':'02:00','window_end':'03:00'}
        for utc in ('2026-10-25T00:30:00+00:00','2026-10-25T01:30:00+00:00'):
            self.assertTrue(w.allows(repeated,datetime.fromisoformat(utc),'Europe/Berlin'))

    def test_window_validation(self):
        for changes in ({'window_enabled':True,'window_start':'08:00','window_end':'08:00'},
                        {'window_start':'24:00'},{'window_end':'8:00'},{'window_enabled':1}):
            with self.assertRaises(ValueError):
                pure.optimizer.policy_for({pure.ROBOT:changes},pure.ROBOT)


class DialogTests(unittest.IsolatedAsyncioTestCase):
    setUp=flow_fixtures.DiscoveryFlowTests.setUp
    choose=flow_fixtures.DiscoveryFlowTests.choose
    set_interval=intervals.IntervalDialogTests.set_interval
    room_input=intervals.IntervalDialogTests.room_input

    async def test_stale_unchanged_interval_preserves_newer_number(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        self.set_interval(24)
        await self.flow.room_form('room','a',None)
        self.set_interval(48)
        await self.flow.room_form('room','a',self.room_input(interval_hours=24))
        saved=self.flow.save_options.await_args.args[0]['a']
        self.assertNotIn('interval_update',saved)

    async def test_conflicting_interval_change_refused(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        self.set_interval(24)
        await self.flow.room_form('room','a',None)
        self.set_interval(48)
        result=await self.flow.room_form('room','a',self.room_input(interval_hours=72))
        self.assertEqual(result['errors']['interval_hours'],'interval_conflict')
        self.flow.save_options.assert_not_awaited()

    async def test_separate_schedule_survives_map_selection(self):
        result=await self.flow.room_form('room','a',self.room_input(cleaning_mode='sweeping',vacuum_interval_hours=24,mop_interval_hours=72))
        self.assertEqual(result['step_id'],'discover_map')
        await self.flow.async_step_discover_map({'map':'2'})
        await self.flow.async_step_discover_room({'segment':'6'})
        saved=self.flow.save_options.await_args.args[0]['a']
        self.assertEqual((saved['vacuum_interval_hours'],saved['mop_interval_hours']),(24,72))

    async def test_separate_schedule_requires_mode(self):
        result=await self.flow.room_form('room','a',self.room_input(vacuum_interval_hours=24))
        self.assertEqual(result['errors']['base'],'invalid_schedule')
        self.flow.save_options.assert_not_awaited()

    async def test_numeric_capability_hides_only_unset_water(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        with patch.object(self.mod.RoomProfiles,'entity',return_value='number.wet'):
            form=await self.flow.room_form('room','a',None)
            self.assertNotIn('water_volume',form['data_schema'])
            self.assertIn('wetness_level',form['data_schema'])
            self.rooms['a']['water_volume']='medium'
            form=await self.flow.room_form('room','a',None)
            self.assertIn('water_volume',form['data_schema'])

    async def test_coarse_and_unknown_capability(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        def entity(robot,segment,field):
            if field=='wetness_level':
                raise self.mod.MissingRoomEntity('absent')
            return 'select.water'
        with patch.object(self.mod.RoomProfiles,'entity',side_effect=entity):
            form=await self.flow.room_form('room','a',None)
            self.assertNotIn('wetness_level',form['data_schema'])
            self.assertIn('water_volume',form['data_schema'])
        self.rooms['a']['map_id']=178
        form=await self.flow.room_form('room','a',None)
        self.assertIn('wetness_level',form['data_schema'])
        self.assertIn('water_volume',form['data_schema'])

    async def test_direct_discovery_schedule(self):
        self.rooms['a'].update(map_id=2,map_name='1OG')
        await self.choose(178,6,name='Closet',cleaning_mode='mopping',mop_interval_hours=48)
        self.assertEqual(self.flow.save_options.await_args.args[0]['closet']['mop_interval_hours'],48)

    async def test_window_policy_dialog_and_validation(self):
        self.flow.robot='vacuum.one'
        form=await self.flow.async_step_batch_policy()
        self.assertIn('window_start',form['data_schema'])
        invalid=await self.flow.async_step_batch_policy({'window_enabled':True,'window_start':'24:00','window_end':'06:00'})
        self.assertEqual(invalid['errors']['base'],'invalid_policy')
        self.flow.save_options.assert_not_awaited()
        await self.flow.async_step_batch_policy({'window_enabled':True,'window_start':'22:00','window_end':'06:00'})
        saved=self.flow.save_options.await_args.kwargs['batch_policies']['vacuum.one']
        self.assertEqual((saved['window_start'],saved['window_end']),('22:00','06:00'))
