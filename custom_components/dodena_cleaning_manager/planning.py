"""Read-only, language-independent timeline data for the Lovelace card."""
from datetime import timedelta
from . import due_forecast, model, room_learning, map_learning, resource_config as rc, detergents
from .completion import MOP_CHANGE_WAIT, informational_wait, segment_set, mop_change_phase, recharging, aware_time
from .queue_overview import review_required

SCHEMA = 'dodena_cleaning_plan_v1'
STATION_WAIT = 'waiting_for_terminal_idle'


def station_wait(batch):
    """Only a positively classified normal wait, not an ambiguous reservation."""
    return (informational_wait(batch) and not review_required(batch)
            and batch['evidence']['review'] in (STATION_WAIT, MOP_CHANGE_WAIT))


def station_waits(state):
    return {robot: {'code': batch['evidence']['review'],
                    'rooms': [key for key in batch['jobs'] if key not in batch.get('settled', {})]}
            for robot, batch in state['active'].items()
            if station_wait(batch) and robot not in state.get('interruptions', {})}


def iso(value):
    return value.isoformat() if value is not None else None


def room_activity(batch, snapshot, key, *, interrupting=False, now=None):
    if interrupting:
        return 'interrupting'
    if review_required(batch):
        return 'review'
    evidence = batch.get('evidence') or {}
    segment = batch['jobs'][key]['segment']
    # A vendor room result is not yet a booked successful cleaning.
    if segment in (segment_set(evidence.get('completed')) or set()):
        return 'reported_complete'
    if segment in (segment_set(evidence.get('skipped')) or set()):
        return 'reported_skipped'
    if station_wait(batch) or mop_change_phase(snapshot) or recharging(snapshot):
        return 'station'
    requested = {job['segment'] for job in batch['jobs'].values()}
    active = segment_set(snapshot.get('active_segments'))
    command = aware_time(batch.get('command_at'))
    progress_at = snapshot.get('progress_at')
    if (batch.get('status') == 'sent' and evidence.get('matched') is True
            and evidence.get('invalid') is not True
            and type(evidence.get('map_id')) is int and snapshot.get('map_id') == evidence['map_id']
            and snapshot.get('state') == 'cleaning' and snapshot.get('running') is True
            and snapshot.get('segment_cleaning') is True and snapshot.get('error') == 'no_error'
            and snapshot.get('robot_state') in ('sweeping', 'mopping', 'sweeping_and_mopping', 'second_cleaning')
            and not any(snapshot.get(flag) is True for flag in
                        ('paused', 'returning', 'returning_to_wash', 'returning_to_empty', 'washing'))
            and active and active <= requested and segment in active
            and snapshot.get('current_segment') == segment
            and snapshot.get('progress_segment') == segment
            and command is not None and type(progress_at) in (int, float)
            and command.timestamp() <= progress_at
            and (now is None or progress_at <= now.timestamp())):
        return 'cleaning'
    return 'active'  # reserved for the running batch, not necessarily cleaning now


def robot_label(manager, robot):
    """Normalize only exact duplicated labels; prefer the stable entity display name."""
    state = getattr(manager.hass, 'states', {}).get(robot)
    name = getattr(state, 'name', None) or robot
    words = name.split() if isinstance(name, str) else []
    half = len(words) // 2
    if half and len(words) == 2 * half and [w.casefold() for w in words[:half]] == [w.casefold() for w in words[half:]]:
        return ' '.join(words[:half])
    return ' '.join(words) or robot


def snapshot(manager, now):
    state = manager.state
    active = {}
    for robot, batch in state['active'].items():
        reader = getattr(manager, 'telemetry', None)
        telemetry = reader(robot) if reader else {}
        for key in batch['jobs']:
            if key not in batch.get('settled', {}):
                active[key] = room_activity(batch, telemetry, key,
                    interrupting=robot in state.get('interruptions', {}), now=now)
    rows = []
    for key, config in manager.rooms.items():
        room = state['rooms'][key]
        f = due_forecast.forecast(manager, key, now)
        tasks, due = due_forecast.dates(room, config)
        # The interval may be anchored to a cancellation or a separate task.
        # Do not present a cancellation or a different task as a cleaning event.
        intervals = model.separate_intervals(config)
        anchor = None
        if due is not None:
            task = next(task for task, date in tasks.items() if date == due)
            hours = room['interval'] if task == 'general' else intervals[task]
            anchor = due - timedelta(hours=hours)
        rows.append({'id': key, 'name': config['name'],
                     'last_cleaning': iso(model.room_timestamp(room.get('last_success'))),
                     'last_vacuum': iso(model.room_timestamp(room.get('last_vacuum'))),
                     'last_mop': iso(model.room_timestamp(room.get('last_mop'))),
                     'interval_start': iso(anchor), 'due': iso(due),
                     'earliest_start': iso(f['earliest_start']),
                     'vacuum_due': iso(f['vacuum_due']), 'mop_due': iso(f['mop_due']),
                     'interval_enabled': bool(tasks), 'due_unknown': f['immediately_due_unknown'],
                     'paused': f['paused'], 'pending': f['pending'],
                     'immediate': key in state.get('immediate_requests', {}),
                     'manual_drain': key in state.get('manual_queue', {}) and bool(room.get('pending')),
                     'activity': active.get(key), 'automatic_enabled': f['automatic_enabled'],
                     'overdue_hours': f['overdue_hours'],
                     'last_result': (room.get('last_result') or {}).get('result'),
                     'learning': map_learning.display_geometry(manager, config, room_learning.summary(room, config))})
    result = {'schema': SCHEMA, 'rooms': rows, 'timezone': getattr(manager.hass.config, 'time_zone', 'UTC')}
    result['observed_phases'] = {robot: dict(phase, minutes_by_phase=dict(phase['minutes_by_phase']))
                                 for robot, phase in state.get('last_observed_phases', {}).items()
                                 if isinstance(phase, dict) and isinstance(phase.get('minutes_by_phase'), dict)}
    runtime = getattr(manager, 'resources', None)
    if runtime is not None:
        result['resources'] = []
        for robot in runtime.robots():
            cfg = runtime.configs[robot]
            record = state.get('resources', {}).get(robot)
            if not record:
                continue
            warnings = record.get('warnings', [])
            replacement = {}
            for key in rc.TRACKED_REPLACEMENTS:
                codes = [code for code in warnings if code.startswith(key+':')]
                required = any(code.endswith((':vendor_threshold', ':estimated_threshold')) for code in codes)
                replacement[key] = {'required': required, 'warnings': codes,
                                    'last_confirmation': record['maintenance'].get(key, {}).get('at')}
            result['resources'].append({'robot': robot, 'label': robot_label(manager, robot), 'replacement': replacement,
                'detergent_channels': detergents.estimates(record, cfg)})
    return result
