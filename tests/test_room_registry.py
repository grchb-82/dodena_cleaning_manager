"""Verify registry cleanup cannot delete unrelated devices or entities."""
import importlib
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class RegistryTests(unittest.TestCase):
    def setUp(self):
        package = ModuleType('_cleaning_registry_test')
        package.__path__ = [str(Path(__file__).parents[1] / 'custom_components/dodena_cleaning_manager')]
        self.devices = Mock()
        self.entities = Mock()
        self.dr = SimpleNamespace(async_get=lambda hass: self.devices)
        self.er = SimpleNamespace(async_get=lambda hass: self.entities,
                                  async_entries_for_device=Mock(),
                                  async_entries_for_config_entry=Mock(return_value=[]))
        helpers = ModuleType('homeassistant.helpers')
        helpers.device_registry = self.dr
        helpers.entity_registry = self.er
        with patch.dict(sys.modules, {package.__name__: package,
                'homeassistant': ModuleType('homeassistant'), 'homeassistant.helpers': helpers}):
            self.module = importlib.import_module(package.__name__ + '.registry')
        self.manager = SimpleNamespace(state={'rooms': {'old':{},'current':{}}}, rooms={'current':{}})
        self.entry = SimpleNamespace(entry_id='entry')

    def run_cleanup(self):
        self.module.reconcile_removed_rooms(None, self.entry, self.manager)

    def test_only_owned_removed_room_is_cleaned(self):
        self.devices.async_get_device_by_identifier.return_value = SimpleNamespace(id='removed',config_entry_id='entry')
        self.er.async_entries_for_config_entry.return_value = [SimpleNamespace(entity_id='sensor.old',config_entry_id='entry',platform='dodena_cleaning_manager',unique_id='entry_old_last_success')]
        self.er.async_entries_for_device.return_value = []
        self.run_cleanup()
        self.devices.async_get_device_by_identifier.assert_called_once_with(('dodena_cleaning_manager','entry_old'),'entry')
        self.entities.async_remove.assert_called_once_with('sensor.old')
        self.devices.async_remove_device.assert_called_once_with('removed')

    def test_foreign_device_is_never_removed(self):
        self.devices.async_get_device_by_identifier.return_value = SimpleNamespace(id='foreign',config_entry_id='different')
        self.run_cleanup()
        self.entities.async_remove.assert_not_called()
        self.devices.async_remove_device.assert_not_called()

    def test_foreign_entity_blocks_device_removal(self):
        self.devices.async_get_device_by_identifier.return_value = SimpleNamespace(id='removed',config_entry_id='entry')
        foreign = SimpleNamespace(entity_id='sensor.foreign',config_entry_id='other',platform='other')
        self.er.async_entries_for_device.return_value = [foreign]
        self.run_cleanup()
        self.entities.async_remove.assert_not_called()
        self.devices.async_remove_device.assert_not_called()

    def test_exact_unique_id_prevents_prefix_collision(self):
        self.devices.async_get_device_by_identifier.return_value = None
        self.er.async_entries_for_config_entry.return_value = [
            SimpleNamespace(entity_id='sensor.other', config_entry_id='entry',
                            platform='dodena_cleaning_manager', unique_id='entry_old_other_due'),
            SimpleNamespace(entity_id='sensor.detached', config_entry_id='entry',
                            platform='dodena_cleaning_manager', unique_id='entry_old_due'),
        ]
        self.run_cleanup()
        self.entities.async_remove.assert_called_once_with('sensor.detached')
