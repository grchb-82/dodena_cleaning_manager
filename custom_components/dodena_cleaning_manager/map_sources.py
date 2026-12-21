"""Discover Dreame floor-map cameras by registry identity, never by display name."""
import re

FLOOR_MAP = re.compile(r'_map_(map|[1-9][0-9]*)$')


def cameras(hass, robots):
    # Planning is also used without HA in offline tests.
    try:
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(hass)
        entries_for_device = er.async_entries_for_device
    except (ImportError, AttributeError):
        return []
    result = []
    for robot in sorted(set(robots)):
        vacuum = registry.async_get(robot)
        if not vacuum or vacuum.platform != 'dreame_vacuum' or not vacuum.device_id:
            continue
        matches = {}
        for entry in entries_for_device(registry, vacuum.device_id):
            if (entry.platform != 'dreame_vacuum' or not entry.entity_id.startswith('camera.')
                    or getattr(entry, 'disabled_by', None) is not None
                    or getattr(entry, 'config_entry_id', None) != getattr(vacuum, 'config_entry_id', None)):
                continue
            unique = entry.unique_id
            match = FLOOR_MAP.search(unique) if isinstance(unique, str) else None
            if (not match or '_wifi_map_' in unique or '_map_wifi_' in unique):
                continue
            index = 0 if match[1] == 'map' else int(match[1])
            matches.setdefault(index, []).append(entry.entity_id)
        for index, ids in sorted(matches.items()):
            if len(ids) == 1:
                result.append({'robot': robot, 'entity': ids[0], 'index': index})
    return result
