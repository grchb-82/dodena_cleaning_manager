"""Read-only, language-independent timeline data for the Lovelace card."""
from datetime import timedelta
from . import due_forecast, model, room_learning, map_learning, resource_config as rc, detergents
from .completion import MOP_CHANGE_WAIT, informational_wait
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


def snapshot(manager, now):
    state = manager.state
    active = {}
    for robot, batch in state['active'].items():
        status = ('interrupting' if robot in state.get('interruptions', {}) else
                  'review' if review_required(batch) else
                  'station' if station_wait(batch) else 'active')
        for key in batch['jobs']:
            if key not in batch.get('settled', {}):
                active[key] = status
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
            result['resources'].append({'robot': robot, 'replacement': replacement,
                'detergent_channels': detergents.estimates(record, cfg)})
    return result
