"""Room-specific local start windows and retry policy (pure logic)."""
from datetime import timedelta
from zoneinfo import ZoneInfo
from . import windows, model
from .optimizer import integer

DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
DAY_ALIASES = dict(zip(('mo', 'di', 'mi', 'do', 'fr', 'sa', 'so'), DAYS))
DAY_ALIASES['täglich'] = 'daily'
DEFAULTS = {'room_window_enabled': False, 'room_windows': 'daily 08:00-22:00',
            'room_manual_override': False, 'retry_minutes': 120, 'failure_threshold': 0}


def parse_schedule(text):
    """One weekday or daily per line, comma-separated HH:MM-HH:MM ranges.

    Explicit weekday lines replace the daily fallback; 'off' closes that day.
    Overnight ranges belong to their starting day and extend into the next.
    """
    if not isinstance(text, str) or len(text) > 2048:
        raise ValueError('Invalid room schedule')
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.strip().lower().split(maxsplit=1)
        if len(parts) != 2:
            raise ValueError('Invalid weekday line')
        day, ranges = parts
        day = DAY_ALIASES.get(day, day)
        if day not in (*DAYS, 'daily') or day in result:
            raise ValueError('Invalid or duplicate weekday')
        parsed = []
        if ranges not in ('off', 'aus'):
            for item in ranges.split(','):
                pair = item.strip().split('-')
                if len(pair) != 2:
                    raise ValueError('Expected HH:MM-HH:MM')
                start, end = map(windows.minute, (value.strip() for value in pair))
                if start == end or len(parsed) >= 12:
                    raise ValueError('Invalid window range')
                parsed.append((start, end))
        result[day] = parsed
    if not result:
        raise ValueError('Schedule is empty')
    return result


def validate(config):
    values = {key: config.get(key, default) for key, default in DEFAULTS.items()}
    for key in ('room_window_enabled', 'room_manual_override'):
        if type(values[key]) is not bool:
            raise ValueError('Invalid room window flag')
    parse_schedule(values['room_windows'])
    values['retry_minutes'] = integer(values['retry_minutes'], 0, 10080)
    values['failure_threshold'] = integer(values['failure_threshold'], 0, 100)
    return values


def window_allows(config, instant, timezone, *, manual=False):
    values = validate(config)
    if not values['room_window_enabled'] or (manual and values['room_manual_override']):
        return True
    local = instant.astimezone(ZoneInfo(timezone))
    current = local.hour * 60 + local.minute
    schedule = parse_schedule(values['room_windows'])
    def ranges(day):
        return schedule.get(DAYS[day], schedule.get('daily', []))
    return (any(start <= current < end if start < end else current >= start
                for start, end in ranges(local.weekday()))
            or any(start > end and current < end
                   for start, end in ranges((local.weekday() - 1) % 7)))


def next_retry(room, config):
    failed = model.room_timestamp(room.get('last_failed_attempt'))
    if room.get('consecutive_failures', 0) <= 0 or failed is None:
        return None
    delay = validate(config)['retry_minutes']
    return failed + timedelta(minutes=delay) if delay else None


def retry_allows(room, config, instant):
    retry = next_retry(room, config)
    return retry is None or instant >= retry
