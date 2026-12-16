"""Pure, deterministic batch policy; independent of the robot integration."""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from . import model, windows


DEFAULT_POLICY = {
    'enabled': True,
    'min_rooms': 3,
    'max_wait_hours': 4,
    'min_area': 0,
    'max_rooms': 0,
    'allow_urgent': True,
    'lookahead_hours': 0,
    'auto_customized': False,
    'strict_route': False,
    **windows.DEFAULTS,
}
POLICY_LIMITS = {
    'min_rooms': (1, 255),
    'max_wait_hours': (1, 720),
    'min_area': (0, 10000),
    'max_rooms': (0, 255),
    'lookahead_hours': (0, 720),
}


def integer(value, minimum, maximum):
    """Reject bool, fractional numbers, NaN and out-of-range values."""
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not minimum <= value <= maximum or int(value) != value):
        raise ValueError(f'Expected an integer between {minimum} and {maximum}')
    return int(value)


def policy_for(policies, robot):
    if not isinstance(policies, Mapping):
        raise ValueError('Invalid policy configuration')
    overrides = policies.get(robot, {})
    if not isinstance(overrides, Mapping):
        raise ValueError('Invalid robot policy')
    policy = {**DEFAULT_POLICY, **overrides}
    for key in ('enabled', 'allow_urgent', 'auto_customized', 'strict_route'):
        if type(policy[key]) is not bool:
            raise ValueError(f'Invalid boolean policy: {key}')
    for key, limits in POLICY_LIMITS.items():
        policy[key] = integer(policy[key], *limits)
    if policy['max_rooms'] and policy['max_rooms'] < policy['min_rooms']:
        raise ValueError('Maximum room count cannot be below minimum room count')
    windows.validate(policy)
    return policy


@dataclass(frozen=True)
class BatchPlan:
    pending: tuple[str, ...]
    early: tuple[str, ...] = ()
    reason: str = 'collecting'


def collection_deadline(job, config, policy):
    requested = datetime.fromisoformat(model.waiting_since(job))
    override = integer(config.get('max_wait_hours', 0), 0, 720)
    return requested + timedelta(hours=override or policy['max_wait_hours'])


def priority(state, rooms, key, current, policy):
    job = state['rooms'][key]['pending']
    requested = datetime.fromisoformat(model.waiting_since(job))
    deadline = collection_deadline(job, rooms[key], policy)
    urgent = policy['allow_urgent'] and job.get('urgent', False)
    expired = current >= deadline
    # Already overdue work precedes new urgent requests, preventing starvation.
    return (not expired, not urgent if not expired else False, deadline, requested, key)


def plan_batch(state, rooms, robot, keys, now, policies, *, manual=False,
               early_keys=None, release_without_more_rooms=False):
    """Gate a batch using actual pending work; optional early rooms fill spare capacity.

    This function never mutates the queue. A deadline is a release criterion,
    not permission to bypass the scheduled window or robot safety checks.
    """
    policy = policy_for(policies, robot)
    if not keys:
        return BatchPlan(())
    if manual:
        # No due collection or speculative rooms. Honor the configured batch cap.
        limit = policy['max_rooms'] or len(keys)
        return BatchPlan(tuple(keys[:limit]), reason='manual')
    if not policy['enabled']:
        return BatchPlan(tuple(keys[:policy['max_rooms'] or len(keys)]), reason='disabled')
    current = datetime.fromisoformat(now)

    priorities = {key: priority(state, rooms, key, current, policy) for key in keys}
    ordered = sorted(keys, key=priorities.__getitem__)
    area = sum(integer(rooms[key].get('area', 0), 0, 10000) for key in ordered)
    if any(not priorities[key][0] for key in ordered):
        reason = 'deadline'
    elif policy['allow_urgent'] and any(
        state['rooms'][key]['pending'].get('urgent', False) for key in ordered
    ):
        reason = 'urgent'
    elif len(ordered) >= policy['min_rooms']:
        reason = 'rooms'
    elif policy['min_area'] and area >= policy['min_area']:
        reason = 'area'
    elif release_without_more_rooms:
        reason = 'no_more_rooms_for_mop'
    else:
        return BatchPlan(())

    limit = policy['max_rooms'] or len(rooms)
    selected = ordered[:limit]
    early = []
    if policy['lookahead_hours'] and len(selected) < limit:
        future = (current + timedelta(hours=policy['lookahead_hours'])).isoformat()
        for key in rooms if early_keys is None else early_keys:
            config = rooms[key]
            if config['vacuum'] != robot or config['segment'] <= 0:
                continue
            room = state['rooms'][key]
            success = model.room_timestamp(room['last_success'])
            if room['pending'] or model.in_flight(state, key) or success is None:
                continue
            # A cancellation must not be bypassed by speculative cleaning.
            cancelled = model.room_timestamp(room['last_cancel'])
            if cancelled is not None and cancelled >= success:
                continue
            if not any(model.separate_intervals(config).values()) and model.due(state, key, future):
                early.append(key)
        early.sort(key=lambda key: (
            model.room_timestamp(state['rooms'][key]['last_success'])
            + timedelta(hours=state['rooms'][key]['interval']), key))
    return BatchPlan(tuple(selected), tuple(early[:limit-len(selected)]), reason)
