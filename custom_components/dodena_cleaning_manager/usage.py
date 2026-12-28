"""Conservative, room-local usage accounting; independent of Home Assistant.

Only completed, observed usage phases earn credits. No interpolation across
restart, unavailable samples, robot activity or observation gaps.
"""
from datetime import datetime
import math
import re

PIR = 'pir_sensors'
RADAR = 'radar_sensors'
SESSION_LIMIT = 'usage_sessions'
MINUTE_LIMIT = 'usage_radar_minutes'
DEFAULTS = {PIR: [], RADAR: [], SESSION_LIMIT: 100, MINUTE_LIMIT: 720}
ACCOUNTS = ('general', 'vacuum', 'mop')
MAX_SENSORS = 32
MAX_GAP = 90
STUCK_SECONDS = {PIR: 30 * 60, RADAR: 6 * 3600}
_ENTITY = re.compile(r'binary_sensor\.[a-z0-9_]+\Z')
MAX_SESSIONS = 1000000
MAX_SECONDS = 1000000000


def validate(config):
    """Return canonical sensor lists and bounded positive usage limits."""
    result = {}
    for field in (PIR, RADAR):
        values = config.get(field, [])
        if (not isinstance(values, list) or len(values) > MAX_SENSORS
                or any(not isinstance(value, str) or not _ENTITY.fullmatch(value) for value in values)
                or len(set(values)) != len(values)):
            raise ValueError('Invalid usage sensor list')
        result[field] = sorted(values)
    if set(result[PIR]) & set(result[RADAR]):
        raise ValueError('A usage sensor cannot be both PIR and radar')
    for field, maximum in ((SESSION_LIMIT, 100000), (MINUTE_LIMIT, 43200)):
        value = config.get(field, DEFAULTS[field])
        if type(value) not in (int, float) or not 1 <= value <= maximum or int(value) != value:
            raise ValueError('Invalid usage threshold')
        result[field] = int(value)
    return result


def settings(config):
    """Malformed persisted optional settings fall back to the time interval."""
    try:
        return validate(config)
    except ValueError:
        return {**DEFAULTS, PIR: [], RADAR: []}


def sources(config):
    cfg = settings(config)
    return {entity: kind for kind in (PIR, RADAR) for entity in cfg[kind]}


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value)
        return result if result.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def account(raw=None):
    raw = raw if isinstance(raw, dict) else {}
    sessions, seconds = raw.get('sessions'), raw.get('radar_seconds')
    return {
        'sessions': sessions if type(sessions) is int and 0 <= sessions <= MAX_SESSIONS else 0,
        'radar_seconds': seconds if type(seconds) in (int, float) and 0 <= seconds <= MAX_SECONDS
        and math.isfinite(seconds) else 0,
        'last_credit': raw.get('last_credit') if timestamp(raw.get('last_credit')) else None,
        'due_at': raw.get('due_at') if timestamp(raw.get('due_at')) else None,
    }


def initialize(room, config):
    """Preserve earned credits on restart; discard only unobserved phases."""
    old = room.get('usage')
    if not sources(config) and old is None:
        return
    old = old if isinstance(old, dict) else {}
    accounts = old.get('accounts')
    accounts = accounts if isinstance(accounts, dict) else {}
    room['usage'] = {
        'accounts': {task: account(accounts.get(task)) for task in ACCOUNTS},
        'last_closed': old.get('last_closed') if timestamp(old.get('last_closed')) else None,
        'status': 'unavailable' if sources(config) else 'disabled',
        'healthy': False,
        'valid_sensors': 0,
    }


def reset(room, tasks):
    """Only confirmed cleaning retires the corresponding earned credits."""
    record = room.get('usage')
    if not isinstance(record, dict):
        return
    for task in ('general', *tasks):
        record['accounts'][task] = account()
    record['last_closed'] = None


def ratio(data, config):
    cfg = settings(config)
    # The independent criteria avoid adding two measurements of the same use.
    return max(data['sessions'] / cfg[SESSION_LIMIT],
               data['radar_seconds'] / (60 * cfg[MINUTE_LIMIT]) if cfg[RADAR] else 0)


def due_time(room, config, task='general'):
    """An observed threshold crossing, never a forecast of future use."""
    record = room.get('usage', {})
    if not sources(config) or record.get('healthy') is not True:
        return None
    data = account(record.get('accounts', {}).get(task))
    if ratio(data, config) < 1:
        return None
    return timestamp(data['due_at']) or timestamp(data['last_credit'])


def summarize(room, config, tasks):
    cfg = settings(config)
    record = room.get('usage', {})
    if not sources(config):
        return None
    result = {}
    for task in tasks:
        data = account(record.get('accounts', {}).get(task))
        result[task] = {'sessions': data['sessions'], 'radar_minutes': round(data['radar_seconds'] / 60, 1),
                        'percent': round(min(100, ratio(data, cfg) * 100), 1),
                        'due': due_time(room, config, task) is not None}
    return {'status': record.get('status', 'unavailable'), 'valid_sensors': record.get('valid_sensors', 0),
            'sensor_count': len(sources(config)), 'session_limit': cfg[SESSION_LIMIT],
            'radar_minute_limit': cfg[MINUTE_LIMIT], 'accounts': result}


class Tracker:
    """Live transient observations; credits are written into the durable room.

    A sensor must report off before it can earn credit for a subsequent on.
    Radar duration is the union of active radar intervals, and each combined
    phase is counted at most once after a 2/5 minute quiet period.
    """

    def __init__(self):
        self.clear()
        self.success = None

    def clear(self):
        self.previous = {}
        self.last = None
        self.phase = None

    def observe(self, room, config, readings, now, *, blocked=False):
        kinds = sources(config)
        if not kinds:
            return
        if 'usage' not in room:
            initialize(room, config)
        record = room['usage']
        anchors = tuple(room.get(k) for k in ('last_success', 'last_vacuum', 'last_mop'))
        elapsed = (now - self.last).total_seconds() if self.last is not None else None
        if (blocked or self.success != anchors or elapsed is None
                or not 0 <= elapsed <= MAX_GAP or set(self.previous) != set(kinds)):
            self.clear()
            elapsed = None
        self.success = anchors
        if blocked:
            record['status'] = 'suspended'
            return

        old = self.previous
        previous_active = {key for key, value in old.items() if value['active']}
        current = {}
        invalid = False
        for key, kind in kinds.items():
            raw, changed = readings.get(key, (None, None))
            before = old.get(key, {})
            # A same-value state with a different change timestamp indicates
            # missed transitions; do not bridge that observation.
            missed = (before.get('raw') == raw and raw in ('on', 'off')
                      and before.get('changed') != changed)
            if raw == 'off':
                active, since, healthy = False, None, True
            elif raw == 'on' and not missed and before.get('raw') == 'off':
                active, since, healthy = True, now, True
            elif raw == 'on' and not missed and before.get('active'):
                since = before['since']
                active = healthy = (now - since).total_seconds() < STUCK_SECONDS[kind]
            else:
                active, since, healthy = False, None, False
            if (key in previous_active and (missed or not healthy
                    or (now - before['since']).total_seconds() >= STUCK_SECONDS[kind])):
                invalid = True
            current[key] = {'raw': raw, 'changed': changed, 'active': active,
                            'since': since, 'healthy': healthy}
        active = {key for key, value in current.items() if value['active']}
        valid = sum(value['healthy'] for value in current.values())
        record.update(healthy=valid > 0, valid_sensors=valid,
                      status='available' if valid == len(kinds) else 'partial' if valid else 'unavailable')

        if invalid:
            self.phase = None  # Interrupted/unconfirmed usage is not credited.
        if self.phase is not None and elapsed is not None:
            if any(kinds[key] == RADAR for key in previous_active):
                self.phase['radar_seconds'] += elapsed
            if not active:
                self.credit(record, config, now)
                self.phase = None
        if active and not previous_active:
            last_closed = timestamp(record.get('last_closed'))
            pause = 300 if RADAR in kinds.values() else 120
            self.phase = {'session': last_closed is None or (now - last_closed).total_seconds() >= pause,
                          'radar_seconds': 0.0}

        self.previous = current
        self.last = now
        for data in record['accounts'].values():
            if ratio(data, config) < 1:
                data['due_at'] = None
            elif data['due_at'] is None and data['last_credit'] is not None:
                data['due_at'] = now.isoformat()

    def credit(self, record, config, now):
        phase = self.phase
        seconds = phase['radar_seconds']
        # A long aggregate phase cannot amplify a stuck sensor or an endless
        # chain of overlapping detections into an unbounded credit.
        seconds = min(seconds, STUCK_SECONDS[RADAR])
        stamp = now.isoformat()
        record['last_closed'] = stamp
        if not phase['session'] and seconds <= 0:
            return
        for data in record['accounts'].values():
            data['sessions'] = min(MAX_SESSIONS, data['sessions'] + int(phase['session']))
            data['radar_seconds'] = min(MAX_SECONDS, data['radar_seconds'] + seconds)
            data['last_credit'] = stamp
            if ratio(data, config) >= 1 and data['due_at'] is None:
                data['due_at'] = stamp
