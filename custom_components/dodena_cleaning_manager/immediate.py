"""Durable non-preempting priority requests and legacy interruption recovery."""
from copy import deepcopy
import asyncio
import logging

from . import robot_health
from . import batch_recovery, completion, model, room_config, door_access

_LOGGER = logging.getLogger(__name__)
DOCK_SECONDS = 5
MAX_GAP_SECONDS = 90
RETRY_SECONDS = 60
MAX_ATTEMPTS = 2
PREPARATION_FAILURES = frozenset((
    'invalid_policy', 'invalid_profile', 'invalid_segments',
    'profile_preparation_failed', 'profile_not_confirmed', 'profile_timeout',
    'mop_sequence_not_confirmed',
))
STATION_FLAGS = ('returning', 'returning_paused', 'washing', 'washing_paused', 'returning_to_wash',
                 'returning_to_wash_paused', 'returning_to_empty',
                 'returning_to_empty_paused', 'mapping', 'cruising')


def requests(state):
    return state.get('immediate_requests', {})


def interruptions(state):
    return state.get('interruptions', {})


def mapping_for(manager, key, robot):
    return next((item for item in room_config.mappings(manager.rooms[key])
                 if item['vacuum'] == robot), None)


def chosen_robot(manager, key):
    choices = room_config.mappings(manager.rooms[key])
    active = next((robot for robot, batch in manager.state['active'].items()
                   if key in batch['jobs']), None)
    if active:
        return active
    valid = [item for item in choices if manager.mapping_valid(item)]
    return (valid or choices)[0]['vacuum']


def start_failure(state, key):
    """A suspended priority intent retains its original request and reason."""
    return requests(state).get(key, {}).get('start_failure')


def retry_from_tag(state, key, scanned_at):
    """Rearm the exact failed, unsent request for a fresh priority scan.

    Keep the original FIFO position and job, including any one-time profile.
    A scan fired before the failure (even if handled later) is not a retry.
    The normal dispatcher must recheck all guards and prepare the profile.
    """
    failure = start_failure(state, key)
    if failure is None or model.in_flight(state, key) or not model.room_enabled(state, key):
        return False
    pending = state['rooms'][key]['pending']
    scanned = completion.aware_time(scanned_at)
    failed = completion.aware_time(failure['at'])
    if (not pending or pending['id'] != failure['pending_id']
            or scanned is None or failed is None or scanned <= failed):
        return False
    intent = requests(state)[key]
    del intent['start_failure']
    intent['source'] = 'tag'
    state['rooms'][key]['last_request'] = scanned_at
    return True


def suspend_failed(state, robot, error):
    """Suspend only a known pre-dispatch failure for the exact pending intent."""
    if (error.get('code') not in PREPARATION_FAILURES
            or robot in state['active']):
        return
    failed_at = completion.aware_time(error.get('at'))
    for key in error.get('rooms', ()):
        intent = requests(state).get(key)
        pending = state['rooms'].get(key, {}).get('pending')
        if not intent or intent.get('robot') != robot or not pending:
            continue
        requested_at = completion.aware_time(intent.get('at'))
        if requested_at is None or failed_at is None or failed_at < requested_at:
            continue
        intent['start_failure'] = {
            'at': error['at'], 'code': error['code'],
            'detail': str(error.get('detail', ''))[:240],
            'pending_id': pending['id'],
        }


def intent_eligible(manager, state, key, item):
    if (start_failure(state, key) is not None
            or not door_access.room_permits(manager, key)
            or (item.get('source') == 'tag' and not model.room_enabled(state, key))):
        return False
    mapping = mapping_for(manager, key, item['robot'])
    return (mapping is not None and manager.mapping_valid(mapping)
            and not any(robot == item['robot'] for robot, _ in room_config.conflicts(manager.rooms)))


def eligible_requests(manager, state):
    """Blocked priority requests stay queued but cannot claim a robot."""
    return {key: item for key, item in requests(state).items()
            if intent_eligible(manager, state, key, item)}


def reserved_robots(state, manager):
    return {item['robot'] for item in eligible_requests(manager, state).values()} | set(interruptions(state))


def unattempted(marker):
    return not any(kind in marker for kind in ('stop_cleaning', 'return_to_base'))


def validate_state(state, rooms):
    for field in ('immediate_requests', 'interruptions'):
        if field in state and not isinstance(state[field], dict):
            raise ValueError(f'Invalid persisted {field}')
    for key, intent in requests(state).items():
        if (key not in rooms or not isinstance(intent, dict)
                or completion.aware_time(intent.get('at')) is None
                or not any(item['vacuum'] == intent.get('robot') for item in room_config.mappings(rooms[key]))):
            raise ValueError('Invalid persisted immediate request')
        if 'start_failure' in intent:
            failure = intent['start_failure']
            pending = state['rooms'][key].get('pending')
            if (not isinstance(failure, dict)
                    or not isinstance(failure.get('code'), str)
                    or failure.get('code') not in PREPARATION_FAILURES
                    or completion.aware_time(failure.get('at')) is None
                    or completion.aware_time(failure['at']) < completion.aware_time(intent['at'])
                    or not isinstance(failure.get('detail'), str)
                    or len(failure['detail']) > 240
                    or not isinstance(pending, dict)
                    or not isinstance(failure.get('pending_id'), str)
                    or failure['pending_id'] != pending.get('id')):
                raise ValueError('Invalid persisted priority start failure')
    for robot, item in interruptions(state).items():
        if (not isinstance(item, dict) or item.get('key') not in rooms
                or not any(m['vacuum'] == robot for m in room_config.mappings(rooms[item['key']]))
                or type(item.get('map_id')) is not int or item['map_id'] <= 0
                or type(item.get('count')) is not int or item['count'] < 0
                or completion.aware_time(item.get('at')) is None
                or not isinstance(item.get('completed'), list)
                or not all(isinstance(k, str) for k in item['completed'])):
            raise ValueError('Invalid persisted interruption')
        batch = state['active'].get(robot)
        if batch is not None and (item.get('batch_id') != batch['id']
                or not set(item['completed']) <= set(batch['jobs'])):
            raise ValueError('Interrupted reservation identity mismatch')
        for kind in ('stop_cleaning', 'return_to_base'):
            if kind in item:
                attempt = item[kind]
                if (not isinstance(attempt, dict) or completion.aware_time(attempt.get('at')) is None
                        or type(attempt.get('attempts')) is not int or not 1 <= attempt['attempts'] <= MAX_ATTEMPTS):
                    raise ValueError('Invalid persisted interruption attempt')


def reset_observations(state):
    for item in interruptions(state).values():
        item.pop('dock', None)


def dock_confirmed(marker, snapshot, now):
    current = completion.aware_time(now)
    if (current is None or not batch_recovery.safely_docked(snapshot)
            or snapshot['map_id'] != marker['map_id']):
        marker.pop('dock', None)
        return False
    previous = marker.get('dock', {})
    first = completion.aware_time(previous.get('first'))
    last = completion.aware_time(previous.get('last'))
    if (first is None or last is None or not first <= last <= current
            or (current-last).total_seconds() > MAX_GAP_SECONDS
            or previous.get('count') != snapshot['count']):
        first = current
    marker['dock'] = {'first': first.isoformat(), 'last': now, 'count': snapshot['count']}
    return (current-first).total_seconds() >= DOCK_SECONDS


def safe_to_stop(snapshot):
    """Never abort mapping, cruising, station motion or a faulted robot."""
    return (snapshot.get('state') in ('cleaning', 'paused')
            and completion.mop_change_phase(snapshot) is None
            and robot_health.permits(snapshot)
            and snapshot.get('docked') is False
            and all(snapshot.get(flag) is False for flag in STATION_FLAGS)
            and snapshot.get('wash_status') in ('idle', 'drying')
            and snapshot.get('empty_status') == 'idle'
            and (snapshot.get('started') is True or snapshot.get('running') is True
                 or snapshot.get('paused') is True))


def safe_to_return(snapshot):
    return (snapshot.get('state') == 'idle' and snapshot.get('docked') is False
            and completion.mop_change_phase(snapshot) is None
            and robot_health.permits(snapshot)
            and snapshot.get('task_status') == 'completed'
            and all(snapshot.get(flag) is False for flag in completion.BUSY_FLAGS)
            and snapshot.get('wash_status') in ('idle', 'drying')
            and snapshot.get('empty_status') == 'idle')


def reconcile(manager, state, robot, snapshot, now):
    """Return true if intentional interruption owns this reservation."""
    marker = interruptions(state).get(robot)
    if marker is None:
        return False
    if unattempted(marker) or snapshot.get('state') in ('cleaning', 'paused'):
        # Retire unissued interruption intents and let a still-running job
        # complete under normal observation. Never issue a new stop.
        del state['interruptions'][robot]
        return False
    if not dock_confirmed(marker, snapshot, now):
        return True
    batch = state['active'].get(robot)
    if batch is not None:
        if batch['id'] != marker.get('batch_id'):
            return True  # Never release a different reservation.
        successful = [key for key in marker.get('completed', [])
                      if snapshot['count'] in (marker['count'], marker['count'] + 1)
                      and key in batch['jobs'] and key not in batch.get('settled', {})]
        if successful:
            outcomes = {key: {'result': 'success', 'code': 'none',
                              'at': marker['at'], 'source': 'dreame'} for key in successful}
            model.resolve(state, robot, batch['id'], successful, now,
                          outcomes=outcomes, partial=True)
        if robot in state['active']:
            # No failure result, cooldown or failure streak for a deliberate stop.
            model.resolve(state, robot, batch['id'], [], now)
        state.get('completion_errors', {}).pop(robot, None)
    manager.resources.invalidate(state, robot)
    del state['interruptions'][robot]
    return True


def attempt_allowed(marker, kind, now):
    previous = marker.get(kind, {})
    last = completion.aware_time(previous.get('at'))
    current = completion.aware_time(now)
    return (current is not None and previous.get('attempts', 0) < MAX_ATTEMPTS
            and (last is None or (current-last).total_seconds() >= RETRY_SECONDS))


async def recover_legacy_return(manager, robot, marker, now):
    """Only finish docking after a previously attempted interruption.

    No stop or return is issued to a cleaning or paused robot. No new
    interruption marker is created by this release.
    """
    kind = 'return_to_base'
    method = getattr(manager.adapter, kind, None)
    if unattempted(marker) or method is None or not attempt_allowed(marker, kind, now):
        return
    state = deepcopy(manager.state)
    item = state['interruptions'][robot]
    item[kind] = {'at': now, 'attempts': item.get(kind, {}).get('attempts', 0) + 1}
    await manager.commit(state)
    try:
        manager.check_manual()
        snapshot = manager.telemetry(robot)
        if (snapshot.get('map_id') != item['map_id'] or not safe_to_return(snapshot)
                or snapshot.get('count') not in (item['count'], item['count'] + 1)):
            return
        async with asyncio.timeout(20):
            await method(robot)
    except Exception as exc:
        _LOGGER.warning('Legacy interruption recovery: return failed for %s: %s',
                        robot, type(exc).__name__)
        state = deepcopy(manager.state)
        manager.record_start_error(state, robot, 'immediate_interruption_failed',
                                   type(exc).__name__, [item['key']])
        await manager.commit(state)


async def advance(manager, now, only_robot=None):
    """Process eligible priority requests FIFO only after current work ends."""
    if manager.closing or manager.configuration_pending or not manager.configuration_is_current():
        return
    for robot, marker in list(interruptions(manager.state).items()):
        if only_robot is not None and robot != only_robot:
            continue
        snapshot = manager.telemetry(robot)
        if unattempted(marker) or snapshot.get('state') in ('cleaning', 'paused'):
            state = deepcopy(manager.state)
            del state['interruptions'][robot]
            await manager.commit(state)
        elif snapshot.get('map_id') == marker['map_id'] and safe_to_return(snapshot):
            await recover_legacy_return(manager, robot, marker, now)

    seen = set()
    for key, intent in sorted(requests(manager.state).items(), key=lambda pair: pair[1]['at']):
        robot = intent['robot']
        if (robot in seen or (only_robot is not None and robot != only_robot)
                or not intent_eligible(manager, manager.state, key, intent)):
            continue
        seen.add(robot)
        batch = manager.state['active'].get(robot)
        if batch:
            # Previously confirmed delivery satisfies the exact priority request.
            if (batch.get('release_reason') == 'immediate' and set(batch['jobs']) == {key}
                    and batch.get('status') == 'sent'):
                state = deepcopy(manager.state)
                state['immediate_requests'].pop(key, None)
                await manager.commit(state)
            continue
        if robot in interruptions(manager.state) or model.in_flight(manager.state, key):
            continue
        ready = getattr(manager.adapter, 'immediate_ready', manager.adapter.ready)
        if not ready(robot):
            continue  # Including external cleaning: never interrupt or recall.
        if not manager.state['rooms'][key]['pending']:
            state = deepcopy(manager.state)
            model.request(state, key, intent['at'])
            await manager.commit(state)
        await manager.dispatch(only_robot=robot, only_rooms={key}, force=True)
