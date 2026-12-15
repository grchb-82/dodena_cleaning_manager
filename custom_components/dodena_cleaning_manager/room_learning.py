"""Bounded room observations. Never learn a room from an aggregate batch total."""
import math
from statistics import median
from . import completion, model, profiles, room_config

MAX_SAMPLES = 12
MAX_PROFILES = 24


def measure(value, unit):
    if not completion.positive_measure(value, unit):
        return None
    return float(value.removesuffix(unit).strip()) if isinstance(value, str) else float(value)


def identity(robot, map_id, segment):
    return [robot, map_id, segment]


def mapped(config, binding):
    return any(identity(m['vacuum'], m.get('map_id'), m['segment']) == binding
               for m in room_config.mappings(config))


def observations(room, config):
    raw = room.get('room_learning', [])
    if not isinstance(raw, list):
        return []
    result = []
    for item in raw[-MAX_PROFILES * MAX_SAMPLES:]:
        if (isinstance(item, dict) and isinstance(item.get('binding'), list)
                and mapped(config, item['binding']) and isinstance(item.get('mode'), str)
                and item['mode'] in (*model.MODE_TASKS, 'inherit')
                and isinstance(item.get('profile'), list) and len(item['profile']) == len(profiles.DEFAULTS)
                and isinstance(item.get('batch'), str) and model.room_timestamp(item.get('at'))
                and type(item.get('area')) in (int, float) and measure(item['area'], 'm²') is not None
                and (item.get('minutes') is None or
                     type(item['minutes']) in (int, float) and measure(item['minutes'], 'min') is not None)):
            result.append(item)
    return result


def record(state, configs, robot, batch, snapshot, successful, now):
    ev = batch.get('evidence') or {}
    command = model.room_timestamp(batch.get('command_at'))
    if (set(successful) != set(batch['jobs'])
            or not completion.recorded_segment_command(batch) or not ev.get('matched')
            or ev.get('invalid')
            or command is None or snapshot.get('map_id') != ev['map_id']
            or snapshot.get('count') != ev['count'] + 1):
        return 'unverified_completion'
    rows = [r for r in completion.history_entries(snapshot)
            if r['timestamp'] > ev['history_at'] and math.floor(command.timestamp()) <= r['timestamp'] <= now.timestamp()]
    if len(rows) != 1:
        return 'missing_history'
    row = rows[0]
    if (not completion.room_history(row) or row.get('completed') is not True
            or completion.history_interrupted(row) or row.get('blocked_rooms')
            or snapshot.get('error') != 'no_error'):
        return 'unverified_history'
    area, minutes = measure(row.get('cleaned_area'), 'm²'), measure(row.get('cleaning_time'), 'min')
    if area is None:
        return 'missing_area'
    values, source = attributed_measures(batch, area, minutes)
    if not values:
        return 'unattributed_batch'
    saved = False
    for key, (room_area, room_minutes) in values.items():
        job = batch['jobs'][key]
        mode = batch.get('learning_modes', {}).get(key, job.get('executed_mode'))
        if key not in configs:
            continue
        if not isinstance(mode, str) or mode not in model.MODE_TASKS:
            mode = 'inherit'  # area remains useful; no mode-specific duration inferred
        binding = identity(robot, ev['map_id'], job['segment'])
        if not mapped(configs[key], binding):
            continue
        profile = batch.get('learning_profiles', {}).get(key)
        if not isinstance(profile, list) or len(profile) != len(profiles.DEFAULTS):
            continue
        save_sample(state['rooms'][key], configs[key], binding, mode, profile,
                    room_area, room_minutes, batch['id'], now, source, row['timestamp'])
        saved = True
    return None if saved else 'missing_mapping_or_profile'


def save_sample(room, config, binding, mode, profile, area, minutes, batch_id, now, source, history_at):
    data = observations(room, config)
    if any(item['batch'] == batch_id or (item['binding'] == binding and item.get('history_at') == history_at)
           for item in data):
        return
    group = [item for item in data if (item['binding'], item['mode'], item['profile']) == (binding, mode, profile)]
    data = [item for item in data if item not in group[:-MAX_SAMPLES+1]]
    data.append({'binding': binding, 'mode': mode, 'profile': profile,
                 'area': area, 'minutes': minutes, 'batch': batch_id, 'at': now.isoformat(),
                 'source': source, 'history_at': history_at})
    room['room_learning'] = data[-MAX_PROFILES * MAX_SAMPLES:]
    room.pop('room_learning_issue', None)


def summary(room, config, *, robot=None, map_id=None, segment=None):
    data = observations(room, config)
    if robot is None:
        robot, map_id, segment = config.get('vacuum'), config.get('map_id'), config.get('segment')
    data = [item for item in data if item['binding'] == identity(robot, map_id, segment)]
    desired = list(profiles.profile(config).values())
    managed = [item for item in data if item.get('source') != 'external_single_room_history']
    current = [item for item in managed if item['profile'] == desired]
    # Keep the binding and configured pass count. Prefer matching profiles.
    area_data = current or [item for item in managed if item['profile'][1:] == desired[1:]]
    # Area is independent of suction/wetness/route, but not repeated passes.
    if not area_data:
        area_data = [item for item in data if item['profile'][3] == desired[3]
                     and item.get('source') != 'external_single_room_history']
    if not area_data and desired[3] == 0:
        area_data = [item for item in data if item.get('source') == 'external_single_room_history']
    durations = {}
    for mode in model.MODE_TASKS:
        group = [item for item in data if item['mode'] == mode and item['profile'][1:] == desired[1:]
                 and item.get('minutes') is not None]
        if group:
            durations[mode] = round(median(item['minutes'] for item in group), 1)
    mode = desired[0]
    if mode == 'inherit' and area_data:
        mode = area_data[-1]['mode']
        area_data = [item for item in area_data if item['mode'] == mode]
    return {'area': round(median(item['area'] for item in area_data), 2) if area_data else None,
            'minutes': durations.get(mode), 'durations': durations,
            'samples': len(area_data), 'last_sample': area_data[-1]['at'] if area_data else None,
            'configured_area': config.get('area') or None,
            'source': area_data[-1].get('source') if area_data else None,
            'issue': room.get('room_learning_issue') if isinstance(room.get('room_learning_issue'), str) else None}


def profile_values(config, job):
    return list(profiles.profile(profiles.for_job(config, job)).values())


def observe_phase(batch, snapshot, now):
    """Record observed room/phase transitions, not fabricated exact durations."""
    if batch.get('status') != 'sent' or not batch.get('learning_profiles') or batch.get('learning_interrupted'):
        return
    ev = batch.get('evidence') or {}
    if ev.get('invalid') or snapshot.get('map_id') != ev.get('map_id') or snapshot.get('state') in ('unknown', 'unavailable', None):
        batch['learning_interrupted'] = True
        return
    if snapshot.get('wash_status') in completion.WASH_ACTIVE:
        phase = 'wash'
    elif snapshot.get('empty_status') == 'active':
        phase = 'empty'
    elif snapshot.get('state') == 'cleaning' and snapshot.get('docked') is not True:
        phase = 'cleaning'
    elif snapshot.get('state') in ('docked', 'idle', 'returning', 'paused'):
        phase = snapshot['state']
    else:
        phase = 'other'
    segment = snapshot.get('current_segment') if phase == 'cleaning' else None
    if type(segment) is not int or segment not in {job['segment'] for job in batch['jobs'].values()}:
        segment = None
    transitions = batch.setdefault('learning_transitions', [])
    if len(transitions) >= 512:
        batch['learning_interrupted'] = True
        return
    if not transitions or (transitions[-1]['phase'], transitions[-1]['segment']) != (phase, segment):
        transitions.append({'at': now.isoformat(), 'phase': phase, 'segment': segment})


def phase_summary(batch):
    transitions = batch.get('learning_transitions', [])
    if not transitions or batch.get('learning_interrupted'):
        return None
    seconds = {}
    for a, b in zip(transitions, transitions[1:]):
        start, end = model.room_timestamp(a['at']), model.room_timestamp(b['at'])
        if not start or not end or end < start:
            return None
        seconds[a['phase']] = seconds.get(a['phase'], 0) + (end-start).total_seconds()
    return {'minutes_by_phase': {key: round(value/60, 1) for key, value in seconds.items()},
            'transitions': len(transitions), 'source': 'observed_state_transitions'}


def capture_profiles(manager, robot, effective, batch, snapshot):
    """Retain the requested profile; resolve inherited mode only from local entities."""
    values, modes = {}, {}
    for key, job in batch['jobs'].items():
        values[key] = profile_values(effective[key], job)
        mode = job.get('executed_mode')
        if not isinstance(mode, str) or mode not in model.MODE_TASKS:
            try:
                if manager.room_profiles.customized(robot):
                    mode = manager.room_profiles.current_mode(robot, job['segment'])
                elif snapshot.get('customized_cleaning') in ('off', False):
                    mode = snapshot.get('cleaning_mode')
            except Exception:
                mode = None
        if isinstance(mode, str) and mode in model.MODE_TASKS:
            modes[key] = mode
    return values, modes


def refresh_modes(manager, robot, batch, snapshot):
    modes = batch.setdefault('learning_modes', {})
    for key, job in batch['jobs'].items():
        if key in modes:
            continue
        mode = (manager.room_profiles.current_mode(robot, job['segment'])
                if manager.room_profiles.customized(robot) else
                snapshot.get('cleaning_mode') if snapshot.get('customized_cleaning') in ('off', False) else None)
        if isinstance(mode, str) and mode in model.MODE_TASKS:
            modes[key] = mode


def counter(value):
    """HA numeric state of a per-run counter; zero is required at the start."""
    try:
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            return None
        value = float(value)
        return value if math.isfinite(value) and 0 <= value < 1e9 else None
    except (ValueError, OverflowError):
        return None


def observe_counters(batch, snapshot, now):
    """Strictly attribute cumulative deltas across stable segment observations.

    If the segment and counters change in the same observation, or a gap
    obscures a boundary, reject the split. No arbitrary division of totals.
    The eventual history must reconcile exactly with the observed counters.
    """
    if len(batch['jobs']) < 2 or not batch.get('learning_profiles') or batch.get('learning_interrupted'):
        return
    ev = batch.get('evidence') or {}
    if not ev.get('matched') or ev.get('invalid') or snapshot.get('map_id') != ev.get('map_id'):
        return
    if batch.get('status') != 'sent':
        return
    if completion.terminal_state(snapshot) and snapshot.get('count') == ev['count']+1:
        return  # terminal counters may reset; history must match the last observation
    segments = {job['segment']: key for key, job in batch['jobs'].items()}
    active = (snapshot.get('state') == 'cleaning' and snapshot.get('docked') is not True
              and snapshot.get('wash_status') not in completion.WASH_ACTIVE
              and snapshot.get('empty_status') != 'active')
    segment = snapshot.get('current_segment')
    key = segments.get(segment) if active and type(segment) is int else None
    area, minutes = counter(snapshot.get('cleaned_area')), counter(snapshot.get('cleaning_time'))
    tracking = batch.get('learning_counters')
    if not tracking:
        if key is not None:
            batch['learning_counters'] = {'last': [area, minutes], 'room': key, 'deltas': {},
                                          'invalid': area != 0 or minutes != 0, 'boundary_at': now.isoformat()}
        return
    if tracking['invalid']:
        return
    if area is None or minutes is None:
        tracking['invalid'] = True
        return
    old_area, old_minutes = tracking['last']
    da, dm = area-old_area, minutes-old_minutes
    boundary = model.room_timestamp(tracking.get('boundary_at'))
    last_delta = model.room_timestamp(tracking.get('last_delta_at'))
    # HA entities from a single vendor update may be published sequentially.
    # Reject deltas around a room boundary rather than treating event order
    # as a reliable timestamp of the physical transition.
    near_boundary = boundary is not None and (now-boundary).total_seconds() <= 3
    near_delta = last_delta is not None and (now-last_delta).total_seconds() <= 3
    if (min(da, dm) < 0 or (da or dm) and (key is None or key != tracking['room'] or near_boundary)
            or key != tracking['room'] and near_delta):
        tracking['invalid'] = True
        return
    if key is not None and (da or dm):
        totals = tracking['deltas'].setdefault(key, [0.0, 0.0])
        totals[0] += da
        totals[1] += dm
        tracking['last_delta_at'] = now.isoformat()
    if key != tracking['room']:
        tracking['boundary_at'] = now.isoformat()
    tracking.update(last=[area, minutes], room=key)


def attributed_measures(batch, area, minutes):
    if len(batch['jobs']) == 1:
        return {next(iter(batch['jobs'])): [area, minutes]}, 'single_room_history'
    if batch.get('learning_interrupted') or batch.get('evidence', {}).get('recovered') or minutes is None:
        return {}, None
    tracking = batch.get('learning_counters') or {}
    totals = tracking.get('deltas', {})
    if (tracking.get('invalid', True) or set(totals) != set(batch['jobs'])
            or tracking.get('last') != [area, minutes]
            or any(not isinstance(v, list) or len(v) != 2 or min(v) <= 0 for v in totals.values())
            or not math.isclose(sum(v[0] for v in totals.values()), area, abs_tol=1e-6)
            or not math.isclose(sum(v[1] for v in totals.values()), minutes, abs_tol=1e-6)):
        return {}, None
    return totals, 'reconciled_segment_counters'
