"""Pure queue logic; no Home Assistant dependencies."""
from datetime import datetime
from uuid import uuid4


def new_state():
    return {'enabled': False, 'rooms': {}, 'active': {}, 'last_slot': None}


def ensure_rooms(state, rooms):
    for key in rooms:
        state['rooms'].setdefault(key, {'interval': 0, 'pending': None,
            'last_request': None, 'last_success': None, 'last_cancel': None})


def in_flight(state, key):
    return any(key in batch['jobs'] for batch in state['active'].values())


def waiting_since(job):
    """Original queue age, including a failed earlier attempt."""
    return job.get('queued_at', job['at'])


def request(state, key, now, urgent=False):
    room = state['rooms'][key]
    if room['pending'] is not None:
        if urgent and not room['pending'].get('urgent', False):
            room['pending']['urgent'] = True
            return True
        return False
    room['pending'] = {'id': uuid4().hex, 'at': now}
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


def due(state, key, now):
    room = state['rooms'][key]
    if not room_enabled(state, key) or not room['interval']:
        return False
    # Cancellation postpones automatic requests without faking a cleaning.
    anchor = max(filter(None, [room['last_success'], room['last_cancel']]), default=None)
    return anchor is None or (datetime.fromisoformat(now) - datetime.fromisoformat(anchor)).total_seconds() >= room['interval'] * 3600


def collect_due(state, rooms, now):
    for key in rooms:
        if not in_flight(state, key) and due(state, key, now):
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


def resolve(state, robot, batch_id, successful, now):
    batch = state['active'].get(robot)
    if batch is None or batch['id'] != batch_id:
        raise ValueError('Unknown or stale batch ID')
    if not set(successful) <= set(batch['jobs']):
        raise ValueError('Successful rooms must belong to this batch')
    for key, job in batch['jobs'].items():
        room = state['rooms'][key]
        if key in successful:
            room['last_success'] = now
        elif room['pending'] is None:
            # Keep all queue metadata, but never leak the reserved segment.
            room['pending'] = {k: v for k, v in job.items() if k != 'segment'}
        else:
            # Keep the newer request ID and timestamp, but not at the expense
            # of the older failed request's deadline or urgency.
            pending = room['pending']
            oldest = min((waiting_since(job), waiting_since(pending)),
                         key=datetime.fromisoformat)
            if oldest != pending['at']:
                pending['queued_at'] = oldest
            if job.get('urgent', False):
                pending['urgent'] = True
    del state['active'][robot]
