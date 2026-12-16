"""Plan one safe Dreame batch per robot from independent mop queues."""
from copy import deepcopy
from datetime import datetime, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from . import model, mop_sequence, optimizer, profiles, room_timing, windows
from .adapters.room_profiles import ProfileError
from .queue_overview import scheduled_slots


def can_collect(state, rooms, group_rooms, current, policy, zone, deadline, has_matching_mop):
    """Look for a room that can join at a real dispatch check before the deadline."""
    candidates = {
        key: room for key, room in rooms.items()
        if state['rooms'][key]['pending'] or model.due(state, key, deadline.isoformat(), room)
    }
    if not candidates or deadline <= current:
        return False
    forecast = deepcopy(state)
    for slot in scheduled_slots(current + timedelta(microseconds=1), zone, until=deadline):
        if (not windows.allows(policy, slot, zone.key)
                or not any(room_timing.window_allows(room, slot, zone.key) for room in group_rooms)):
            continue
        model.collect_due(forecast, candidates, slot.isoformat())
        for key, room in candidates.items():
            pending = forecast['rooms'][key]['pending']
            if (pending and has_matching_mop(key, pending)
                    and room_timing.retry_allows(state['rooms'][key], room, slot)
                    and room_timing.window_allows(room, slot, zone.key)):
                return True
    return False


def plan_for_robot(manager, robot, rooms, future_rooms, keys, now, *, manual=False, force=False):
    """Return one dispatchable group, its mop type, and rooms with unknown assignments."""
    state = manager.state
    attrs, map_id, _, _ = mop_sequence.map_snapshot(manager, robot)
    if not mop_sequence.multiple_mops(attrs):
        plan = (optimizer.BatchPlan(tuple(keys), reason='immediate') if force else
                optimizer.plan_batch(state, rooms, robot, keys, now, manager.policies, manual=manual))
        return plan, None, []
    if attrs.get('has_temporary_map') is True or map_id is None:
        return optimizer.BatchPlan(()), None, list(keys)

    @cache
    def room_type(key, sweeping):
        room = future_rooms[key]
        if room.get('map_id') != map_id:
            return None
        try:
            mode = mop_sequence.SWEEPING if sweeping else 'inherit'
            return mop_sequence.room_mop_type(manager, robot, {**room, 'cleaning_mode': mode})
        except ProfileError:
            return None

    def job_type(key, job):
        profile = profiles.for_job(future_rooms[key], job)
        return room_type(key, profile.get('cleaning_mode') == mop_sequence.SWEEPING)

    groups, unavailable = {}, []
    for key in keys:
        mop_type = job_type(key, state['rooms'][key]['pending'])
        if mop_type is None:
            unavailable.append(key)
        else:
            groups.setdefault(mop_type, []).append(key)
    if not groups:
        return optimizer.BatchPlan(()), None, unavailable
    if force:
        mop_type, members = next(iter(groups.items()))
        return optimizer.BatchPlan(tuple(members), reason='immediate'), mop_type, unavailable

    policy = optimizer.policy_for(manager.policies, robot)
    current = datetime.fromisoformat(now)
    order = {key: position for position, key in enumerate(keys)}
    plans = []
    for mop_type, members in groups.items():
        early_keys = ()
        if not manual and policy['enabled'] and policy['lookahead_hours']:
            early_keys = tuple(key for key, room in rooms.items()
                               if room['vacuum'] == robot and not state['rooms'][key]['pending']
                               and job_type(key, {}) == mop_type)
        plan = optimizer.plan_batch(state, rooms, robot, members, now, manager.policies,
                                    manual=manual, early_keys=early_keys)
        if not plan.pending and mop_type in mop_sequence.MOP_TYPES:
            deadline = min(optimizer.collection_deadline(state['rooms'][key]['pending'], rooms[key], policy)
                           for key in members)
            candidates = {key: room for key, room in future_rooms.items()
                          if room['vacuum'] == robot and key not in members and room_type(key, False) == mop_type}
            zone = ZoneInfo(manager.hass.config.time_zone)
            group_rooms = [rooms[key] for key in members]
            if not can_collect(state, candidates, group_rooms, current, policy, zone, deadline,
                               lambda key, job: job_type(key, job) == mop_type):
                plan = optimizer.plan_batch(state, rooms, robot, members, now, manager.policies,
                                            early_keys=early_keys, release_without_more_rooms=True)
        if plan.pending:
            first = plan.pending[0]
            priority = (order[first] if manual or not policy['enabled'] else
                        optimizer.priority(state, rooms, first, current, policy))
            plans.append((priority, plan, mop_type))
    if not plans:
        return optimizer.BatchPlan(()), None, unavailable
    _, plan, mop_type = min(plans, key=lambda value: value[0])
    return plan, mop_type, unavailable
