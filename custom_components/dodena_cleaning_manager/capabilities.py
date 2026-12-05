"""Read-only Dreame map catalogue and supported-feature summaries."""
from collections import Counter
from .optimizer import integer


def map_catalog(attributes):
    """Join named room lists to unique numeric map IDs; reject ambiguous data."""
    maps, rooms = attributes.get('maps'), attributes.get('rooms')
    if not isinstance(maps, list) or not isinstance(rooms, dict):
        return {}
    entries = [m for m in maps if isinstance(m, dict)
               and type(m.get('id')) is int and isinstance(m.get('name'), str)]
    if len(entries) != len(maps):
        return {}
    ids = Counter(m['id'] for m in entries)
    names = Counter(m['name'] for m in entries)
    result = {}
    for item in entries:
        name, map_id = item['name'], item['id']
        if not name or ids[map_id] != 1 or names[name] != 1:
            continue
        segments = rooms.get(name)
        if not isinstance(segments, list):
            continue
        parsed = {}
        try:
            for room in segments:
                if not isinstance(room, dict):
                    raise ValueError('Malformed room')
                segment = integer(room.get('id'), 1, 255)
                if segment in parsed:
                    raise ValueError('Duplicate segment')
                label = room.get('name')
                parsed[segment] = {'name': label if isinstance(label, str) and label else str(segment)}
                if isinstance(room.get('icon'), str):
                    parsed[segment]['icon'] = room['icon']
        except ValueError:
            continue
        result[map_id] = {'name': name, 'segments': parsed}
    return result


def shortcut_profiles(attributes):
    """Expose room profiles, not zone coordinates or unrelated shortcut payloads."""
    result = []
    shortcuts = attributes.get('shortcuts')
    if not isinstance(shortcuts, dict):
        return result
    allowed = ('segment_id', 'order', 'suction_level', 'water_volume', 'cleaning_times',
               'cleaning_mode', 'wetness_level', 'mopping_settings', 'cleaning_route')
    for shortcut in shortcuts.values():
        if not isinstance(shortcut, dict) or type(shortcut.get('id')) is not int:
            continue
        tasks = shortcut.get('tasks')
        if not isinstance(tasks, list):
            continue
        profiles = []
        for group in tasks:
            if not isinstance(group, list):
                continue
            for task in group:
                if (isinstance(task, dict) and task.get('task_type') == 1
                        and type(task.get('segment_id')) is int):
                    profiles.append({k: task[k] for k in allowed if type(task.get(k)) is int})
        if profiles:
            result.append({'id': shortcut['id'], 'name': str(shortcut.get('name', '')),
                           'map_id': shortcut.get('map_id') if type(shortcut.get('map_id')) is int else None,
                           'profiles': profiles})
    return result
