"""Read-only interval dates, distinct from dispatch eligibility."""
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from . import model, room_config, optimizer, usage
from .queue_overview import earliest_slot


def interval_date(hours, success, cancelled):
    if not hours:
        return None
    anchor = model.room_timestamp(success)
    if anchor is None:
        return None  # Immediately due, but no invented historical timestamp.
    try:
        return anchor.astimezone(timezone.utc) + timedelta(hours=hours)
    except OverflowError:
        return None


def maximum_dates(room, config):
    separate = model.separate_intervals(config)
    if any(separate.values()):
        tasks = {task: interval_date(hours, room.get('last_' + task), room.get('last_cancel'))
                 for task, hours in separate.items() if hours}
    else:
        tasks = {'general': interval_date(room.get('interval', 0), room.get('last_success'), room.get('last_cancel'))} if room.get('interval') else {}
    return tasks


def dates(room, config):
    tasks = maximum_dates(room, config)
    for task, deadline in tasks.items():
        reached = usage.due_time(room, config, task)
        if deadline is not None and reached is not None:
            tasks[task] = min(deadline, reached)
    overall = min(tasks.values()) if tasks and all(v is not None for v in tasks.values()) else None
    return tasks, overall


def forecast(manager, key, now):
    room, config = manager.state['rooms'][key], manager.rooms[key]
    tasks, overall = dates(room, config)
    due_unknown = any(value is None for value in tasks.values())
    enabled = model.room_enabled(manager.state, key)
    pending = bool(room.get('pending'))
    active = model.in_flight(manager.state, key)
    start = None
    if enabled and manager.state['enabled'] and not active and (tasks or pending):
        try:
            zone = ZoneInfo(manager.hass.config.time_zone)
            policies = [optimizer.policy_for(manager.policies, item['vacuum'])
                        for item in room_config.mappings(config)
                        if not any(robot == item['vacuum'] for robot, _ in room_config.conflicts(manager.rooms))]
            # earliest_slot excludes the current instant. A future exact quarter-hour
            # is eligible, so begin a microsecond before it.
            target = now if pending or due_unknown or overall is None or overall <= now else overall - timedelta(microseconds=2)
            stamp = earliest_slot(config, room, policies, target, zone)
            start = model.room_timestamp(stamp)
        except (ValueError, TypeError, AttributeError, OverflowError, KeyError, ZoneInfoNotFoundError):
            pass
    return {'due': overall, 'vacuum_due': tasks.get('vacuum'), 'mop_due': tasks.get('mop'),
            'earliest_start': start, 'remaining_hours': (0 if due_unknown else max(0, (overall-now).total_seconds()/3600)) if tasks else None,
            'overdue_hours': max(0, (now-overall).total_seconds()/3600) if overall is not None else None,
            'immediately_due_unknown': due_unknown, 'paused': not enabled, 'pending': pending, 'active': active,
            'automatic_enabled': manager.state['enabled']}
