"""Check that published batch attributes cannot mutate the manager's queue."""
from copy import deepcopy
import importlib
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1] / 'custom_components/dodena_cleaning_manager'
PKG = '_cleaning_sensor_test'


def module(name, **attrs):
    result = ModuleType(name)
    result.__dict__.update(attrs)
    return result


def load_sensor():
    """Use isolated HA doubles; import the real sensor and queue modules."""
    class ManagerEntity:
        def __init__(self, manager, *args):
            self.manager = manager

    class SensorEntity:
        pass

    mocks = {
        PKG: module(PKG, __path__=[str(ROOT)]),
        PKG + '.entity': module('entity', ManagerEntity=ManagerEntity),
        'homeassistant': module('homeassistant'),
        'homeassistant.components': module('components'),
        'homeassistant.components.sensor': module(
            'sensor', SensorEntity=SensorEntity,
            SensorDeviceClass=SimpleNamespace(TIMESTAMP='timestamp')),
    }
    with patch.dict(sys.modules, mocks):
        return importlib.import_module(PKG + '.sensor')


class BatchSensorTests(unittest.TestCase):
    def setUp(self):
        self.active = {'vacuum.one': {'id': 'batch1', 'status': 'sent',
                       'jobs': {'kitchen': {'segment': 1}}, 'early_rooms': []}}
        self.sensor = load_sensor().BatchSensor(
            SimpleNamespace(state={'active': self.active}))

    def test_published_attributes_are_isolated(self):
        before = deepcopy(self.active)
        published = self.sensor.extra_state_attributes['batches']
        published['vacuum.one']['jobs']['kitchen']['segment'] = 99
        published['vacuum.one']['early_rooms'].append('other')
        published.clear()
        self.assertEqual(self.active, before)
        self.assertEqual(self.sensor.native_value, 1)

    def test_snapshot_does_not_change_with_manager(self):
        published = self.sensor.extra_state_attributes['batches']
        self.active['vacuum.one']['status'] = 'uncertain'
        self.assertEqual(published['vacuum.one']['status'], 'sent')
        self.assertEqual(self.sensor.extra_state_attributes['batches']['vacuum.one']['status'], 'uncertain')
