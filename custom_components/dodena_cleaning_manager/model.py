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


def request(state, key, now):
    room = state['rooms'][key]
    if room['pending'] is not None:
        return False
    room['pending'] = {'id': uuid4().hex, 'at': now}
    room['last_request'] = now
    return True


def cancel(state, key, now):
    room = state['rooms'][key]
    if room['pending'] is None:
        return False
    room['pending'] = None
    room['last_cancel'] = now
    return True


def due(state, key, now):
    room = state['rooms'][key]
    if not room['interval']:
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
        if robot and config['segment'] > 0 and job and not in_flight(state, key) and robot not in state['active']:
            result.setdefault(robot, []).append(key)
    for keys in result.values():
        keys.sort(key=lambda key: state['rooms'][key]['pending']['at'])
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
            room['pending'] = {'id': job['id'], 'at': job['at']}
    del state['active'][robot]
