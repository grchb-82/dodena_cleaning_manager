"""Map-derived estimates are separate from directly measured observations."""
from statistics import median
from . import model, profiles, room_config
from .room_learning import measure

MAX_SAMPLES = 12


def binding(config):
    return [config.get('vacuum'), config.get('map_id'), config.get('segment')]


def record(state, configs, robot, batch, row, area):
    """Normalize historical room geometry to a verified one-pass batch total.

    This is proportional allocation, not measured per-room cleaning coverage.
    Repeated passes, mixed modes and overrides are intentionally excluded.
    """
    if row.get('cached_history_verified') is not True:
        return
    geometry = row.get('cached_geometry')
    actual = row.get('cached_room_profiles')
    if not isinstance(geometry, dict) or not isinstance(actual, dict):
        return
    members = {}
    for key, job in batch['jobs'].items():
        segment = job['segment']
        config = configs.get(key)
        if config is None or 'profile_override' in job or job.get('tasks'):
            return
        wanted = list(profiles.profile(config).values())
        observed = actual.get(segment, {})
        if (observed.get('passes') != 1 or observed.get('mode') not in model.MODE_TASKS
                or wanted[3] not in (0, 1) or wanted[0] not in ('inherit', observed['mode'])
                or wanted != batch.get('learning_profiles', {}).get(key)
                or not any(m.get('vacuum') == robot and m.get('map_id') == row['saved_map_id']
                           and m.get('segment') == segment for m in room_config.mappings(config))):
            return
        size = measure(geometry.get(segment), 'm²')
        if size is None:
            return
        members[key] = (segment, wanted, observed['mode'], size)
    if not members or len({v[2] for v in members.values()}) != 1:
        return
    total = sum(v[3] for v in members.values())
    ratio = area / total
    if not 0.3 <= ratio <= 1.5:
        return
    for key, (segment, wanted, mode, size) in members.items():
        room = state['rooms'][key]
        ident = [robot, row['saved_map_id'], segment]
        data = room.get('room_map_samples', [])
        if not isinstance(data, list):
            data = []
        data = [v for v in data[-MAX_SAMPLES:] if isinstance(v, dict)]
        if any(v.get('binding') == ident and v.get('history_at') == row['timestamp'] for v in data):
            continue
        data.append({'binding': ident, 'profile': wanted, 'mode': mode,
                     'area': round(size * ratio, 2), 'history_at': row['timestamp']})
        room['room_map_samples'] = data[-MAX_SAMPLES:]


def calibrated(room, ident, desired):
    raw = room.get('room_map_samples', [])
    if not isinstance(raw, list):
        return None, 0
    data = [v for v in raw[-MAX_SAMPLES:] if isinstance(v, dict)
            and v.get('binding') == ident and v.get('profile') == desired
            and v.get('mode') in model.MODE_TASKS and measure(v.get('area'), 'm²') is not None]
    if not data:
        return None, 0
    # Do not combine inherited profiles that changed actual mode.
    values = [v['area'] for v in data if v['mode'] == data[-1]['mode']]
    return round(median(values), 2), len(values)


def display_geometry(manager, config, learning):
    """Live saved-map geometry is a display fallback, not persisted as a sample."""
    if learning.get('area') is not None or learning.get('area_estimate') is not None:
        return learning
    getter = getattr(getattr(manager, 'adapter', None), 'map_geometry', None)
    robot, map_id, segment = binding(config)
    if not getter or not robot or type(map_id) is not int or type(segment) is not int:
        return learning
    try:
        areas = getter(robot, map_id)
        area = areas.get(segment) if isinstance(areas, dict) else None
        if measure(area, 'm²') is not None:
            learning.update(area_estimate=area, estimate_samples=0, area_quality='geometry')
    except (AttributeError, TypeError, ValueError, KeyError):
        pass
    return learning
