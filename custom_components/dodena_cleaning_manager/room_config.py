"""Pure room mapping and lifecycle helpers; no HA imports."""
from itertools import combinations
from copy import deepcopy
from uuid import uuid4
from . import model
from .optimizer import integer


def mappings(config):
    """Ordered primary and optional fallback assignments, compatible with v0.1.3."""
    primary = [{key: config[key] for key in ('vacuum', 'segment', 'map_name', 'map_id')
                if key in config}]
    return [item for item in primary + config.get('alternatives', []) if item['vacuum']]


def conflicts(rooms):
    """Same robot/segment may coexist only on proven distinct numeric maps."""
    items = [item for room in rooms.values() for item in mappings(room)]
    result = set()
    for first, second in combinations(items, 2):
        pair = first['vacuum'], first['segment']
        if pair != (second['vacuum'], second['segment']):
            continue
        left, right = first.get('map_id'), second.get('map_id')
        if type(left) is not int or type(right) is not int or left == right:
            result.add(pair)
    return result


def can_remove(state, key):
    return (key in state['rooms'] and not model.in_flight(state, key)
            and state['rooms'][key]['pending'] is None
            and key not in state.get('immediate_requests', {})
            and not any(item.get('key') == key for item in state.get('interruptions', {}).values()))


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


def stage_interval(config, hours, current):
    """Record an explicit change for the next successful options reload.

    The live interval remains in the queue store, not in the options. A token
    makes an options update idempotent, including after a later Number edit.
    """
    hours = integer(hours, 0, 720)
    if hours != current:
        config['interval_update'] = {'id': uuid4().hex, 'hours': hours, 'previous_hours': current}


def apply_interval_updates(state, rooms):
    """Apply each configuration update once, in the same commit as room setup."""
    for key, config in rooms.items():
        if 'interval_update' not in config:
            continue
        update = config['interval_update']
        if not isinstance(update, dict) or not isinstance(update.get('id'), str) or not update['id']:
            raise ValueError('Invalid interval update')
        hours = integer(update.get('hours'), 0, 720)
        room = state['rooms'][key]
        if room.get('interval_update_id') != update['id']:
            room.update(interval=hours, interval_update_id=update['id'])
