"""Pure queue logic; no Home Assistant dependencies."""
from datetime import datetime
from copy import deepcopy
from uuid import uuid4
from . import usage


def new_state():
    return {'enabled': False, 'rooms': {}, 'active': {}, 'last_slot': None}


def ensure_rooms(state, rooms):
    for key in rooms:
        state['rooms'].setdefault(key, {'interval': 0, 'pending': None,
            'last_request': None, 'last_success': None, 'last_cancel': None})


def in_flight(state, key):
    return any(key in batch['jobs'] for batch in state['active'].values())


def unresolved(state, key):
    return any(key in batch['jobs'] and key not in batch.get('settled', {})
               for batch in state['active'].values())


def waiting_since(job):
    """Original queue age, including a failed earlier attempt."""
    return job.get('queued_at', job['at'])


TASKS = ('vacuum', 'mop')
MODE_TASKS = {
    'sweeping': ('vacuum',), 'mopping': ('mop',),
    'sweeping_and_mopping': TASKS, 'mopping_after_sweeping': TASKS,
}


def separate_intervals(config):
    result = {}
    for task in TASKS:
        value = config.get(f'{task}_interval_hours', 0)
        if type(value) not in (int, float) or not 0 <= value <= 720 or int(value) != value:
            raise ValueError('Invalid separate cleaning interval')
        result[task] = int(value)
    if any(result.values()) and config.get('cleaning_mode', 'inherit') not in MODE_TASKS:
        raise ValueError('Separate intervals require an explicit default cleaning mode')
    return result


def special(job):
    return bool(job and (job.get('tasks') or 'profile_override' in job))


def active_job(state, key):
    return next((batch['jobs'][key] for batch in state['active'].values()
                 if key in batch['jobs']), None)


def request(state, key, now, urgent=False, *, tasks=()):
    room = state['rooms'][key]
    if room['pending'] is not None:
        pending = room['pending']
        before = deepcopy(pending)
        if 'profile_override' not in pending:
            if tasks:
                if 'tasks' not in pending:
                    pending['regular'] = True
                pending['tasks'] = [task for task in TASKS if task in set(tasks) | set(pending.get('tasks', []))]
            elif 'tasks' in pending:
                pending['regular'] = True
        if urgent:
            pending['urgent'] = True
        return pending != before
    room['pending'] = {'id': uuid4().hex, 'at': now}
    if tasks:
        room['pending']['tasks'] = [task for task in TASKS if task in tasks]
    if urgent:
        room['pending']['urgent'] = True
    room['last_request'] = now
    return True


def cancel(state, key, now):
    room = state['rooms'][key]
    if room['pending'] is None:
        return False
    room['pending'] = None
    room['last_cancel'] = now
    return True


def room_enabled(state, key):
    """Legacy rooms are enabled unless explicitly paused."""
    return state['rooms'][key].get('enabled', True)


ROOM_TIMESTAMPS = ('last_request', 'last_success', 'last_cancel', 'last_vacuum', 'last_mop', 'last_failed_attempt')


def room_timestamp(value):
    """A valid aware timestamp, or None for unknown/damaged room history."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def interval_due(hours, success, cancelled, now):
    if not hours:
        return False
    # Cancellation removes a request, not the physical cleaning requirement.
    anchor = room_timestamp(success)
    return anchor is None or (datetime.fromisoformat(now) - anchor).total_seconds() >= hours * 3600


def due_tasks(state, key, now, config):
    if not room_enabled(state, key):
        return ()
    room = state['rooms'][key]
    return tuple(task for task, hours in separate_intervals(config).items()
                 if hours and (interval_due(hours, room.get(f'last_{task}'), room['last_cancel'], now)
                               or usage_due(room, config, task, now)))


def usage_due(room, config, task, now):
    reached = usage.due_time(room, config, task) if config is not None else None
    return reached is not None and reached <= datetime.fromisoformat(now)


def due(state, key, now, config=None):
    room = state['rooms'][key]
    if not room_enabled(state, key):
        return False
    if config is not None and any(separate_intervals(config).values()):
        return bool(due_tasks(state, key, now, config))
    return bool(room['interval'] and (interval_due(room['interval'], room['last_success'], room['last_cancel'], now)
                                      or usage_due(room, config, 'general', now)))


def collect_due(state, rooms, now):
    for key, config in rooms.items():
        if in_flight(state, key):
            continue
        pending = state['rooms'][key]['pending']
        if pending and 'profile_override' in pending:
            continue  # Do not silently change a deliberately overridden job.
        if any(separate_intervals(config).values()):
            tasks = due_tasks(state, key, now, config)
            if tasks:
                request(state, key, now, tasks=tasks)
        elif due(state, key, now, config):
            request(state, key, now)


def groups(state, rooms):
    result = {}
    for key, config in rooms.items():
        robot = config['vacuum']
        job = state['rooms'][key]['pending']
        if room_enabled(state, key) and robot and config['segment'] > 0 and job and not in_flight(state, key) and robot not in state['active']:
            result.setdefault(robot, []).append(key)
    for keys in result.values():
        keys.sort(key=lambda key: datetime.fromisoformat(waiting_since(state['rooms'][key]['pending'])))
    return result


def reserve(state, rooms, robot, keys, now):
    if robot in state['active']:
        raise ValueError('Robot already has an active batch')
    jobs = {k: dict(state['rooms'][k]['pending'], segment=rooms[k]['segment']) for k in keys}
    batch = {'id': uuid4().hex, 'at': now, 'status': 'dispatching', 'jobs': jobs}
    state['active'][robot] = batch
    for key in keys:
        state['rooms'][key]['pending'] = None
    return batch


def resolve(state, robot, batch_id, successful, now, *, outcomes=None, partial=False):
    """Settle known rooms exactly once. Keep original command membership for correlation.

    Partial batches retain their robot and room reservations until the remaining
    outcomes are resolved. Known failures are requeued immediately, but cannot
    be dispatched again while the original batch is still unresolved.
    Calls without outcomes restore unsent work or preserve the legacy API.
    """
    batch = state['active'].get(robot)
    if batch is None or batch['id'] != batch_id:
        raise ValueError('Unknown or stale batch ID')
    if not set(successful) <= set(batch['jobs']):
        raise ValueError('Successful rooms must belong to this batch')
    settled = batch.get('settled', {})
    if any(key in successful and outcome['result'] == 'failed' for key, outcome in settled.items()):
        raise ValueError('A previously settled failed room cannot be confirmed again')
    if outcomes is not None:
        if not set(outcomes) <= set(batch['jobs']):
            raise ValueError('Outcome room not in batch')
        if any(outcomes[key]['result'] != settled[key]['result']
               for key in set(outcomes) & set(settled)):
            raise ValueError('Conflicting previously settled room outcome')
        keys = set(outcomes) - set(settled)
        if any(outcomes[key]['result'] not in ('success', 'failed')
               or (outcomes[key]['result'] == 'success') != (key in successful)
               for key in keys):
            raise ValueError('Inconsistent room outcomes')
        if not partial and keys | set(settled) != set(batch['jobs']):
            raise ValueError('Missing terminal room outcome')
    else:
        if partial:
            raise ValueError('Partial resolution needs explicit outcomes')
        keys = set(batch['jobs']) - set(settled)
    for key in keys:
        job = batch['jobs'][key]
        if key not in successful and special(job) and state['rooms'][key]['pending'] is not None:
            raise ValueError('Conflicting pending request for a specialized active job')
    for key, job in batch['jobs'].items():
        if key not in keys:
            continue
        room = state['rooms'][key]
        stamp = outcomes[key]['at'] if outcomes is not None else now
        if key in successful:
            room['last_success'] = stamp
            tasks = MODE_TASKS.get(job.get('executed_mode'), ())
            for task in tasks:
                room[f'last_{task}'] = stamp
            usage.reset(room, tasks)
        elif room['pending'] is None:
            room['pending'] = {k: v for k, v in job.items() if k not in ('segment', 'executed_mode')}
        else:
            pending = room['pending']
            oldest = min((waiting_since(job), waiting_since(pending)), key=datetime.fromisoformat)
            if oldest != pending['at']:
                pending['queued_at'] = oldest
            if job.get('urgent', False):
                pending['urgent'] = True
        if outcomes is not None:
            record_result(room, outcomes[key])
            batch.setdefault('settled', {})[key] = dict(outcomes[key])
    if not partial or set(batch.get('settled', {})) == set(batch['jobs']):
        del state['active'][robot]


def record_result(room, outcome):
    room['last_result'] = dict(outcome)
    if outcome['result'] == 'success':
        room['consecutive_failures'] = 0
    else:
        room['last_failure'] = dict(outcome)
        room['last_failed_attempt'] = outcome['at']
        room['consecutive_failures'] = min(1000000, room.get('consecutive_failures', 0) + 1)
