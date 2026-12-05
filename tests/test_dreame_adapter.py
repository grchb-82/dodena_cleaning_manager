"""Exercise the actual read-only adapter with a simulated entity registry."""
import importlib
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import test_manager as fixtures


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        def entry(entity_id, device='one', config='config', platform='dreame_vacuum', **extra):
            return SimpleNamespace(entity_id=entity_id, device_id=device,
                config_entry_id=config, platform=platform, **extra)
        self.entry = entry
        self.vacuum = entry('vacuum.robot')
        self.registry = Mock()
        self.registry.async_get.return_value = self.vacuum
        self.entries = [entry('sensor.renamed_counter', translation_key='cleaning_count'),
                        entry('sensor.robot_cleaning_history'),
                        entry('sensor.robot_task_status'),
                        entry('sensor.other_cleaning_count', device='two'),
                        entry('sensor.foreign_cleaning_count', config='different'),
                        entry('sensor.fake_cleaning_count', platform='template'),
                        entry('select.renamed_room', translation_key='cleaning_mode', unique_id='mac_room_6_cleaning_mode'),
                        entry('select.robot_cleaning_mode')]
        self.values = {'vacuum.robot': SimpleNamespace(state='docked', attributes={'selected_map_id': 2}),
                       'sensor.renamed_counter': SimpleNamespace(state='292', attributes={}),
                       'sensor.robot_cleaning_history': SimpleNamespace(state='2026-12-05', attributes={'old': {'timestamp': 1}}),
                       'sensor.robot_task_status': SimpleNamespace(state='completed', attributes={}),
                       'select.robot_cleaning_mode': SimpleNamespace(state='sweeping', attributes={})}
        self.hass = SimpleNamespace(states=Mock(), services=Mock())
        self.hass.states.get.side_effect = self.values.get
        er = fixtures.module('entity_registry', async_get=lambda _: self.registry,
                             async_entries_for_device=lambda *_: self.entries)
        package = '_real_dreame_adapter_test'
        mocks = {package: fixtures.module(package, __path__=[str(fixtures.ROOT)]),
                 'homeassistant': fixtures.module('homeassistant'),
                 'homeassistant.helpers': fixtures.module('helpers', entity_registry=er)}
        # Import afresh to avoid retaining another test's registry closure.
        sys.modules.pop(package+'.adapters.dreame', None)
        with patch.dict(sys.modules, mocks):
            mod = importlib.import_module(package+'.adapters.dreame')
        self.adapter = mod.DreameAdapter(self.hass)

    def test_device_scoped_read_only_snapshot(self):
        data = self.adapter.telemetry('vacuum.robot')
        self.assertEqual(data['count'], 292)
        self.assertEqual(data['task_status'], 'completed')
        self.assertEqual(data['cleaning_mode'], 'sweeping')
        self.assertEqual(data['map_id'], 2)
        self.hass.services.assert_not_called()
        self.assertEqual(self.hass.services.mock_calls, [])

    def test_ambiguous_count_is_not_guessed(self):
        self.entries.append(self.entry('sensor.another_cleaning_count'))
        self.assertNotIn('count', self.adapter.telemetry('vacuum.robot'))

    def test_unavailable_history_not_guessed(self):
        self.values['sensor.robot_cleaning_history'].state = 'unavailable'
        self.assertNotIn('history', self.adapter.telemetry('vacuum.robot'))

    def test_foreign_vacuum_rejected(self):
        self.vacuum.platform = 'matter'
        self.assertEqual(self.adapter.telemetry('vacuum.robot'), {})
