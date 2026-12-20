"""Durable, explicit manual preemption; called only under the coordinator lock."""
from copy import deepcopy
import asyncio
import logging

from . import robot_health
from . import batch_recovery, completion, model, room_config, room_results, door_access

_LOGGER = logging.getLogger(__name__)
DOCK_SECONDS = 5
MAX_GAP_SECONDS = 90
RETRY_SECONDS = 60
MAX_ATTEMPTS = 2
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


def eligible_requests(manager, state):
    """Blocked priority requests stay queued but cannot claim a robot."""
    return {key: item for key, item in requests(state).items()
            if door_access.room_permits(manager, key)}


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


def capture_completed(batch, snapshot, now):
    """Retain only positively correlated, nonconflicting pre-stop room evidence."""
    if not batch or not completion.recorded_segment_command(batch):
        return []
    candidate = deepcopy(batch)
    requested = {job['segment'] for job in batch['jobs'].values()}
    active = completion.segment_set(snapshot.get('active_segments'))
    if snapshot.get('state') in ('cleaning', 'paused') and (not active or not active <= requested
            or snapshot.get('task_status') not in ('room_cleaning', 'room_cleaning_paused', 'room_mopping_paused')):
        return []
    completion.evaluate(candidate, snapshot, now)
    evidence = candidate.get('evidence') or {}
    if (not completion.valid_evidence(candidate, evidence) or evidence.get('invalid')
            or not evidence.get('matched') or snapshot.get('map_id') != evidence['map_id']
            or snapshot.get('count') not in (evidence['count'], evidence['count'] + 1)):
        return []
    done = set(evidence['completed']) - set(evidence['skipped']) - set(evidence.get('blocked', []))
    return [key for key, job in batch['jobs'].items()
            if key not in batch.get('settled', {}) and job['segment'] in done]


def reconcile(manager, state, robot, snapshot, now):
    """Return true if intentional interruption owns this reservation."""
    marker = interruptions(state).get(robot)
    if marker is None:
        return False
    if unattempted(marker) and (marker['key'] not in requests(state)
                                or not door_access.room_permits(manager, marker['key'])):
        # No control command was even attempted. Return ownership to normal
        # observation rather than waiting for an unnecessary interruption.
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


async def command(manager, robot, key, marker, kind, now):
    """Persist intent before the service. An uncertain reply is not confirmation."""
    method = getattr(manager.adapter, kind, None)
    if method is None or not attempt_allowed(marker, kind, now):
        return
    # A new return to base for priority cleaning also requires access.
    # A return after an already attempted interruption is safe recovery.
    requires_access = kind == 'stop_cleaning' or unattempted(marker)
    if requires_access and not door_access.room_permits(manager, key):
        return
    state = deepcopy(manager.state)
    item = state['interruptions'][robot]
    previous = deepcopy(item.get(kind))
    prior_resources = deepcopy(state.get('resources', {}).get(robot))
    had_resources = robot in state.get('resources', {})
    manager.resources.invalidate(state, robot)
    item[kind] = {'at': now, 'attempts': item.get(kind, {}).get('attempts', 0) + 1}
    await manager.commit(state)
    try:
        manager.check_manual()
        if requires_access and not door_access.room_permits(manager, key):
            # The save yielded before the control call. Undo only this proven
            # unsent control intent; earlier potentially sent commands remain.
            state = deepcopy(manager.state)
            item = state['interruptions'][robot]
            if previous is None:
                item.pop(kind, None)
            else:
                item[kind] = previous
            if unattempted(item):
                del state['interruptions'][robot]
            if had_resources:
                state.setdefault('resources', {})[robot] = prior_resources
            elif 'resources' in state:
                state['resources'].pop(robot, None)
            await manager.commit(state)
            return
        snapshot = manager.telemetry(robot)
        if (snapshot.get('map_id') != item['map_id']
                or (kind == 'stop_cleaning' and not safe_to_stop(snapshot))
                or (kind == 'return_to_base' and not safe_to_return(snapshot))):
            return
        # A later external run must not be stopped by a stale retry.
        if (kind == 'stop_cleaning' and snapshot.get('count') != item['count']
                or kind == 'return_to_base' and snapshot.get('count') not in (item['count'], item['count'] + 1)):
            return
        async with asyncio.timeout(20):
            await method(robot)
    except Exception as exc:
        _LOGGER.warning('Immediate cleaning: %s failed for %s: %s', kind, robot, type(exc).__name__)
        state = deepcopy(manager.state)
        manager.record_start_error(state, robot, 'immediate_interruption_failed',
                                   type(exc).__name__, [key])
        await manager.commit(state)


async def advance(manager, now, only_robot=None):
    """Advance durable manual requests without waiting for the regular scheduler."""
    if manager.closing or manager.configuration_pending or not manager.configuration_is_current():
        return
    # Resume in FIFO order. Only one request per robot is processed per pass.
    seen = set()
    # Cancellation withdraws the immediate target, not the already attempted
    # stop. If it left the robot idle away from the dock, complete the return.
    for robot, marker in list(interruptions(manager.state).items()):
        if only_robot is not None and robot != only_robot:
            continue
        if unattempted(marker) and (marker['key'] not in requests(manager.state)
                                    or not door_access.room_permits(manager, marker['key'])):
            state = deepcopy(manager.state)
            del state['interruptions'][robot]
            await manager.commit(state)
            continue
        if robot not in {intent['robot'] for intent in eligible_requests(manager, manager.state).values()}:
            snapshot = manager.telemetry(robot)
            if snapshot.get('map_id') == marker['map_id'] and safe_to_return(snapshot):
                await command(manager, robot, marker['key'], marker, 'return_to_base', now)
    for key, intent in sorted(requests(manager.state).items(), key=lambda pair: pair[1]['at']):
        robot = intent['robot']
        if (robot in seen or (only_robot is not None and robot != only_robot)
                or not door_access.room_permits(manager, key)):
            continue
        seen.add(robot)
        mapping = mapping_for(manager, key, robot)
        if (mapping is None or not manager.mapping_valid(mapping)
                or any(item[0] == robot for item in room_config.conflicts(manager.rooms))):
            continue
        batch = manager.state['active'].get(robot)
        snapshot = manager.telemetry(robot)
        marker = interruptions(manager.state).get(robot)
        if marker is not None:
            if snapshot.get('map_id') == marker['map_id']:
                if safe_to_stop(snapshot):
                    await command(manager, robot, key, marker, 'stop_cleaning', now)
                elif safe_to_return(snapshot):
                    await command(manager, robot, key, marker, 'return_to_base', now)
            continue
        # A durable reservation of this exact single room already satisfies it.
        if batch and batch.get('release_reason') == 'immediate':
            if set(batch['jobs']) == {key}:
                # A crash before service confirmation must not lose the intent.
                if batch.get('status') == 'sent':
                    state = deepcopy(manager.state)
                    state['immediate_requests'].pop(key, None)
                    await manager.commit(state)
                continue
            previous_at = completion.aware_time(batch.get('command_at') or batch.get('at'))
            requested_at = completion.aware_time(intent['at'])
            if previous_at and requested_at and requested_at <= previous_at:
                continue  # Do not interrupt an earlier queued immediate request.

        ready = getattr(manager.adapter, 'immediate_ready', manager.adapter.ready)
        if batch or not ready(robot):
            # No control of a robot unless the mapped floor and device are known.
            if (not (safe_to_stop(snapshot) or safe_to_return(snapshot) or batch_recovery.safely_docked(snapshot))
                    or type(snapshot.get('map_id')) is not int or snapshot['map_id'] <= 0
                    or type(snapshot.get('count')) is not int or snapshot['count'] < 0):
                continue
            state = deepcopy(manager.state)
            state.setdefault('interruptions', {})[robot] = {
                'key': key, 'at': now, 'map_id': snapshot['map_id'], 'count': snapshot['count'],
                'batch_id': batch['id'] if batch else None,
                'completed': capture_completed(batch, snapshot, now),
            }
            await manager.commit(state)
            marker = interruptions(manager.state)[robot]
            if not door_access.room_permits(manager, key):
                state = deepcopy(manager.state)
                del state['interruptions'][robot]
                await manager.commit(state)
                continue
            if safe_to_stop(snapshot):
                await command(manager, robot, key, marker, 'stop_cleaning', now)
            elif safe_to_return(snapshot):
                await command(manager, robot, key, marker, 'return_to_base', now)
            continue
        if model.in_flight(manager.state, key):
            continue
        if not manager.state['rooms'][key]['pending']:
            state = deepcopy(manager.state)
            model.request(state, key, intent['at'])
            await manager.commit(state)
        await manager.dispatch(only_robot=robot, only_rooms={key}, force=True)
