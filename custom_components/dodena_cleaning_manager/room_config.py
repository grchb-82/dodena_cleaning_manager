"""Pure room mapping and lifecycle helpers; no HA imports."""
from collections import Counter
from copy import deepcopy
from . import model
from .optimizer import integer


def mappings(config):
    """Ordered primary and optional fallback assignments, compatible with v0.1.3."""
    primary = [{key: config[key] for key in ('vacuum', 'segment', 'map_name', 'map_id')
                if key in config}]
    return [item for item in primary + config.get('alternatives', []) if item['vacuum']]


def conflicts(rooms):
    """Conservatively reject duplicate robot/segment pairs, even on different maps."""
    counts = Counter((item['vacuum'], item['segment'])
                     for room in rooms.values() for item in mappings(room))
    return {pair for pair, count in counts.items() if count > 1}


def can_remove(state, key):
    return (key in state['rooms'] and not model.in_flight(state, key)
            and state['rooms'][key]['pending'] is None)


def effective_rooms(rooms, state, ready, valid):
    """Pick one assignment per room. Prefer the primary; no parallel duplicate cleaning.

    Never reroute a reserved job. Fallback only if a preferred robot cannot
    accept work at the beginning of this dispatch window.
    """
    result = deepcopy(rooms)
    duplicate_robots = {robot for robot, _ in conflicts(rooms)}
    availability = {}
    for key, room in result.items():
        room.update(vacuum='', segment=0)
        if not model.room_enabled(state, key) or model.in_flight(state, key):
            continue
        choices = mappings(rooms[key])
        for item in choices:
            robot, segment = item['vacuum'], item['segment']
            if robot in duplicate_robots or robot in state['active'] or not valid(item):
                continue
            if len(choices) > 1:
                if robot not in availability:
                    availability[robot] = ready(robot)
                if not availability[robot]:
                    continue
            room.update(item)
            # Do not inherit a primary map constraint on a manual fallback.
            for field in ('map_name', 'map_id'):
                if field not in item:
                    room.pop(field, None)
            break
    return result


def discovered_segments(attributes):
    """Read only the explicitly selected Dreame map; never guess across floors."""
    name = attributes.get('selected_map')
    rooms = attributes.get('rooms')
    if not isinstance(name, str) or not name or not isinstance(rooms, dict):
        return None, {}
    maps = attributes.get('maps')
    if isinstance(maps, list) and sum(isinstance(m, dict) and m.get('name') == name for m in maps) > 1:
        return None, {}
    entries = rooms.get(name)
    if not isinstance(entries, list):
        return None, {}
    result = {}
    for item in entries:
        if not isinstance(item, dict):
            return None, {}
        try:
            segment = integer(item.get('id'), 1, 255)
        except ValueError:
            return None, {}
        if segment in result:
            return None, {}
        label = item.get('name')
        result[segment] = label if isinstance(label, str) and label.strip() else str(segment)
    return name, result


def map_identity(attributes):
    """Use a numeric stable map ID when exposed, without requiring newer firmware."""
    value = attributes.get('selected_map_id')
    return value if type(value) is int else None
