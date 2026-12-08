"""Reconcile only room devices and entities owned by this config entry."""
import re

from homeassistant.helpers import device_registry as dr, entity_registry as er
from .const import DOMAIN

# Exact unique IDs, not prefix matching (room 'a' must not match 'a_b').
ROOM_KINDS = ('last_request', 'last_success', 'last_cancel', 'pending', 'active',
              'due', 'interval', 'request', 'cancel', 'room_enabled', 'room_clean_now',
              'last_vacuum', 'last_mop', 'last_result', 'last_failure', 'last_failed_attempt',
              'consecutive_failures', 'next_retry', 'due_at', 'vacuum_due_at', 'mop_due_at',
              'earliest_start_at', 'remaining_hours', 'overdue_hours')


def reconcile_removed_rooms(hass, entry, manager):
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    removed = set(manager.state['rooms']) - set(manager.rooms)
    if not removed:
        return
    retired_ids = {f'{entry.entry_id}_{key}_{kind}' for key in removed for kind in ROOM_KINDS}
    # Include disabled or detached entities, and never rely only on a device link.
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        if (entity.config_entry_id == entry.entry_id and entity.platform == DOMAIN
                and entity.unique_id in retired_ids):
            entities.async_remove(entity.entity_id)
    for key in removed:
        device = devices.async_get_device_by_identifier((DOMAIN, f'{entry.entry_id}_{key}'), entry.entry_id)
        if not device or device.config_entry_id != entry.entry_id:
            continue
        # Never delete a device associated with any remaining entity.
        if not er.async_entries_for_device(entities, device.id, include_disabled_entities=True):
            devices.async_remove_device(device.id)


def reconcile_removed_cost_sensors(hass, entry):
    """Retire only this entry's former per-vacuum cost sensor identities."""
    entities = er.async_get(hass)
    pattern = re.compile(re.escape(entry.entry_id) +
                         r'_resource_vacuum\.[a-z0-9_]+_resource_cost(?:_30|_365)?')
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        if (entity.config_entry_id == entry.entry_id and entity.platform == DOMAIN
                and entity.entity_id.startswith('sensor.')
                and pattern.fullmatch(entity.unique_id)):
            entities.async_remove(entity.entity_id)
