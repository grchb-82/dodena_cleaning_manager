"""Pure batch policy tests, with no Home Assistant dependencies."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib
from pathlib import Path
import sys
from types import ModuleType
import unittest

PKG = '_cleaning_optimizer_test'
package = ModuleType(PKG)
package.__path__ = [str(Path(__file__).parents[1] / 'custom_components/dodena_cleaning_manager')]
sys.modules[PKG] = package
model = importlib.import_module(PKG + '.model')
optimizer = importlib.import_module(PKG + '.optimizer')
NOW = datetime(2026, 12, 5, 10, 30, tzinfo=timezone.utc)
ROBOT = 'vacuum.one'
ROOMS = {key: {'vacuum': ROBOT, 'segment': n, 'area': 10} for n, key in enumerate('abcd', 1)}
ROOMS['other'] = {'vacuum': 'vacuum.two', 'segment': 1, 'area': 100}
ROOMS['unmapped'] = {'vacuum': '', 'segment': 0, 'area': 100}


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        self.state = model.new_state()
        self.rooms = deepcopy(ROOMS)
        model.ensure_rooms(self.state, self.rooms)
        self.policies = {}

    def request(self, *keys, age=0, urgent=False):
        for key in keys:
            model.request(self.state, key, (NOW - timedelta(hours=age)).isoformat(), urgent)

    def plan(self, **policy):
        policies = {ROBOT: policy} if policy else self.policies
        keys = model.groups(self.state, self.rooms).get(ROBOT, [])
        before = deepcopy(self.state)
        result = optimizer.plan_batch(self.state, self.rooms, ROBOT, keys, NOW.isoformat(), policies)
        self.assertEqual(self.state, before, 'Planning must be side-effect free')
        return result

    def test_default_collects_until_three_rooms(self):
        self.request('a')
        self.assertFalse(self.plan().pending)
        self.request('b')
        self.assertFalse(self.plan().pending)
        self.request('c')
        self.assertEqual(self.plan().pending, ('a', 'b', 'c'))
        self.assertEqual(self.plan().reason, 'rooms')

    def test_wait_boundary_and_oldest_deadline(self):
        self.request('a', age=3.999)
        self.assertFalse(self.plan().pending)
        self.request('b', age=4)
        self.assertEqual(self.plan().pending, ('b', 'a'))
        self.assertEqual(self.plan().reason, 'deadline')

    def test_room_specific_deadline(self):
        self.rooms['a']['max_wait_hours'] = 1
        self.request('a', age=1)
        self.assertEqual(self.plan().reason, 'deadline')

    def test_longer_room_override(self):
        self.rooms['a']['max_wait_hours'] = 6
        self.request('a', age=4)
        self.assertFalse(self.plan().pending)

    def test_urgent_upgrade_does_not_replace_request(self):
        self.request('a', age=1)
        original = deepcopy(self.state['rooms']['a']['pending'])
        self.request('a', urgent=True)
        job = self.state['rooms']['a']['pending']
        self.assertEqual(job, dict(original, urgent=True))
        self.assertEqual(self.plan().reason, 'urgent')
        self.assertFalse(self.plan(allow_urgent=False).pending)

    def test_area_releases_independently_of_count(self):
        self.request('a', 'b')
        self.assertFalse(self.plan(min_area=21).pending)
        self.assertEqual(self.plan(min_area=20).reason, 'area')

    def test_unknown_area_does_not_inflate_total(self):
        del self.rooms['a']['area']
        self.request('a', 'b')
        self.assertFalse(self.plan(min_area=11).pending)

    def test_robot_and_unmapped_isolation(self):
        self.request('a', 'other', 'unmapped')
        self.assertFalse(self.plan(min_area=20).pending)

    def test_cap_uses_deadline_then_urgency_and_keeps_remaining(self):
        self.request('a', age=4)
        self.request('b', urgent=True)
        self.request('c', 'd', age=1)
        result = self.plan(min_rooms=2, max_rooms=2)
        self.assertEqual(result.pending, ('a', 'b'))
        self.assertIsNotNone(self.state['rooms']['c']['pending'])

    def test_expired_jobs_ordered_by_deadline_not_urgency(self):
        self.request('a', age=6)
        self.request('b', age=4, urgent=True)
        self.assertEqual(self.plan(min_rooms=1, max_rooms=1).pending, ('a',))

    def test_disabled_policy_legacy(self):
        self.request('a')
        self.assertEqual(self.plan(enabled=False).pending, ('a',))

    def test_lookahead_only_fills_a_released_batch(self):
        self.request('a')
        self.state['rooms']['b'].update(last_success=(NOW - timedelta(hours=2)).isoformat(), interval=3)
        self.assertFalse(self.plan(lookahead_hours=1).pending)
        result = self.plan(min_rooms=1, lookahead_hours=1)
        self.assertEqual(result.pending, ('a',))
        self.assertEqual(result.early, ('b',))

    def test_lookahead_respects_cap(self):
        self.request('a')
        for key in ('b', 'c'):
            self.state['rooms'][key].update(last_success=(NOW - timedelta(hours=2)).isoformat(), interval=3)
        result = self.plan(min_rooms=1, max_rooms=2, lookahead_hours=1)
        self.assertEqual(result.early, ('b',))

    def test_lookahead_excludes_cancelled_unmapped_other_and_disabled(self):
        self.request('a')
        for key in ('b', 'c', 'other', 'unmapped'):
            self.state['rooms'][key].update(last_success=(NOW - timedelta(hours=2)).isoformat(), interval=3)
        self.state['rooms']['b']['last_cancel'] = NOW.isoformat()
        self.state['rooms']['c']['interval'] = 0
        self.assertFalse(self.plan(min_rooms=1, lookahead_hours=4).early)

    def test_lookahead_never_creates_a_batch_from_nothing(self):
        self.state['rooms']['b'].update(last_success=(NOW - timedelta(hours=2)).isoformat(), interval=3)
        self.assertFalse(self.plan(min_rooms=1, lookahead_hours=2).pending)

    def test_failed_urgent_requeue_retains_age_and_urgency(self):
        self.request('a', age=4, urgent=True)
        old = deepcopy(self.state['rooms']['a']['pending'])
        batch = model.reserve(self.state, self.rooms, ROBOT, ['a'], NOW.isoformat())
        self.request('a')
        newer = deepcopy(self.state['rooms']['a']['pending'])
        model.resolve(self.state, ROBOT, batch['id'], [], NOW.isoformat())
        self.assertEqual(self.state['rooms']['a']['pending'], dict(newer, queued_at=old['at'], urgent=True))
        self.assertEqual(self.plan().reason, 'deadline')

    def test_failed_without_followup_preserves_urgent_flag(self):
        self.request('a', urgent=True)
        old = deepcopy(self.state['rooms']['a']['pending'])
        batch = model.reserve(self.state, self.rooms, ROBOT, ['a'], NOW.isoformat())
        model.resolve(self.state, ROBOT, batch['id'], [], NOW.isoformat())
        self.assertEqual(self.state['rooms']['a']['pending'], old)

    def test_invalid_policy_rejected(self):
        for policy in ({'min_rooms': 0}, {'max_wait_hours': 0}, {'min_area': -1},
                       {'min_rooms': 3, 'max_rooms': 2}, {'enabled': 1},
                       {'allow_urgent': 'true'}, {'lookahead_hours': 1.5},
                       {'min_rooms': float('nan')}, {'min_rooms': True}):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                optimizer.policy_for({ROBOT: policy}, ROBOT)

    def test_legacy_config_and_integer_validation(self):
        self.assertEqual(optimizer.policy_for({}, ROBOT), optimizer.DEFAULT_POLICY)
        self.assertEqual(optimizer.integer(3.0, 0, 10), 3)
        for value in (True, '3', float('inf'), -1, 2.5, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                optimizer.integer(value, 0, 10)

    def test_malformed_policy_mapping_rejected(self):
        for policies in (None, [], {ROBOT: None}, {ROBOT: []}):
            with self.subTest(policies=policies), self.assertRaises(ValueError):
                optimizer.policy_for(policies, ROBOT)
