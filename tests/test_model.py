import importlib.util
from pathlib import Path
import unittest
from copy import deepcopy

path = Path(__file__).parents[1] / 'custom_components/dodena_cleaning_manager/model.py'
spec = importlib.util.spec_from_file_location('queue_model', path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
NOW = '2026-12-05T10:00:00+00:00'
LATER = '2026-12-05T11:00:00+00:00'
ROOMS = {'a': {'vacuum': 'vacuum.one', 'segment': 1}, 'b': {'vacuum': 'vacuum.one', 'segment': 2}, 'c': {'vacuum': 'vacuum.two', 'segment': 1}, 'd': {'vacuum': '', 'segment': 0}}


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.s = m.new_state()
        m.ensure_rooms(self.s, ROOMS)

    def reserve(self, *keys):
        for k in keys:
            m.request(self.s, k, NOW)
        return m.reserve(self.s, ROOMS, 'vacuum.one', keys, NOW)

    def test_default_disabled(self):
        self.assertFalse(self.s['enabled'])
        self.assertFalse(m.due(self.s, 'a', NOW))

    def test_duplicate_requests(self):
        self.assertTrue(m.request(self.s, 'a', NOW))
        self.assertFalse(m.request(self.s, 'a', LATER))
        self.assertEqual(self.s['rooms']['a']['last_request'], NOW)

    def test_group_by_robot(self):
        for k in ROOMS:
            m.request(self.s, k, NOW)
        self.assertEqual(m.groups(self.s, ROOMS), {'vacuum.one': ['a','b'], 'vacuum.two': ['c']})

    def test_oldest_first(self):
        m.request(self.s, 'a', LATER)
        m.request(self.s, 'b', NOW)
        self.assertEqual(m.groups(self.s, ROOMS)['vacuum.one'], ['b','a'])

    def test_active_blocks_robot(self):
        self.reserve('a')
        m.request(self.s, 'b', LATER)
        self.assertEqual(m.groups(self.s, ROOMS), {})

    def test_followup_survives_success(self):
        batch = self.reserve('a')
        m.request(self.s, 'a', LATER)
        pending = deepcopy(self.s['rooms']['a']['pending'])
        m.resolve(self.s, 'vacuum.one', batch['id'], ['a'], LATER)
        self.assertEqual(self.s['rooms']['a']['pending'], pending)
        self.assertEqual(self.s['rooms']['a']['last_success'], LATER)

    def test_partial_completion(self):
        batch = self.reserve('a','b')
        m.resolve(self.s, 'vacuum.one', batch['id'], ['a'], LATER)
        self.assertIsNone(self.s['rooms']['a']['pending'])
        self.assertEqual(self.s['rooms']['b']['pending']['id'], batch['jobs']['b']['id'])
        self.assertIsNone(self.s['rooms']['b']['last_success'])

    def test_failed_followup_preserved(self):
        batch = self.reserve('a')
        m.request(self.s, 'a', LATER)
        pending = deepcopy(self.s['rooms']['a']['pending'])
        m.resolve(self.s, 'vacuum.one', batch['id'], [], LATER)
        self.assertEqual(self.s['rooms']['a']['pending'], dict(pending, queued_at=NOW))

    def test_stale_batch_refused(self):
        batch = self.reserve('a')
        before = deepcopy(self.s)
        with self.assertRaises(ValueError):
            m.resolve(self.s, 'vacuum.one', 'wrong', ['a'], LATER)
        self.assertEqual(before, self.s)
        with self.assertRaises(ValueError):
            m.resolve(self.s, 'vacuum.one', batch['id'], ['b'], LATER)
        self.assertEqual(before, self.s)

    def test_interval_boundary(self):
        room = self.s['rooms']['a']
        room['interval'] = 1
        room['last_success'] = NOW
        self.assertFalse(m.due(self.s, 'a', NOW))
        self.assertTrue(m.due(self.s, 'a', LATER))
        m.collect_due(self.s, ROOMS, LATER)
        self.assertIsNotNone(room['pending'])

    def test_cancel_does_not_fake_success(self):
        room = self.s['rooms']['a']
        room['interval'] = 1
        m.request(self.s, 'a', NOW)
        m.cancel(self.s, 'a', NOW)
        self.assertIsNone(room['last_success'])
        self.assertFalse(m.due(self.s, 'a', NOW))
        self.assertTrue(m.due(self.s, 'a', LATER))

    def test_active_room_no_automatic_followup(self):
        self.s['rooms']['a']['interval'] = 1
        self.reserve('a')
        m.collect_due(self.s, ROOMS, LATER)
        self.assertIsNone(self.s['rooms']['a']['pending'])

    def test_restart_roundtrip(self):
        import json
        batch = self.reserve('a')
        m.request(self.s, 'b', LATER)
        restored = json.loads(json.dumps(self.s))
        m.ensure_rooms(restored, ROOMS)
        self.assertEqual(restored, self.s)
        self.assertEqual(restored['active']['vacuum.one']['id'], batch['id'])
        self.assertEqual(m.groups(restored, ROOMS), {})


if __name__ == '__main__':
    unittest.main()
