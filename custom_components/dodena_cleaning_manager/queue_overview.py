"""Read-only queue explanations and bounded calendar forecasts.

A forecast describes temporal eligibility for an automatic quarter-hour check,
not a reservation, a promised start or proof of a usable profile.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from . import completion, model, optimizer, room_config, room_timing, windows
from .diagnostic_messages import describe
from .const import DISPATCH_MINUTES


LABELS = {
    'interrupting': 'Laufender Auftrag wird unterbrochen',
    'immediate_pending': 'Sofortreinigung vorgemerkt',
    'paused': 'Raum pausiert', 'reserved': 'Vorheriger Auftrag noch nicht geklärt',
    'room_window_closed': 'Raumzeitfenster geschlossen', 'retry_delay': 'Wiederholungswartezeit',
    'no_assignment': 'Kein Roboter zugeordnet', 'duplicate_mapping': 'Mehrdeutige Raumzuordnung',
    'robot_reserved': 'Roboter für anderen Auftrag reserviert', 'robot_window_closed': 'Roboterzeitfenster geschlossen',
    'map_mismatch': 'Karte oder Zuordnung nicht verfügbar', 'robot_not_ready': 'Roboter nicht startbereit',
    'auto_disabled': 'Automatischer Versand ausgeschaltet', 'eligible': 'Für Sammelprüfung freigegeben',
    'invalid_timing': 'Zeitkonfiguration ungültig', 'invalid_policy': 'Sammelregeln ungültig',
    'dispatching': 'Auftrag wird vorbereitet', 'sent': 'Auftrag gesendet / Abschluss ausstehend',
    'review_required': 'Auftragsabschluss muss geprüft werden',
}


def label(code, language):
    return LABELS.get(code, code) if str(language).lower().startswith('de') else code.replace('_', ' ').capitalize()


def review_required(batch):
    evidence = batch.get('evidence') or {}
    if not isinstance(evidence, dict):
        return True
    review = batch.get('completion_review') or evidence.get('review')
    wait = batch.get('completion_wait') or {}
    return bool(batch.get('status') == 'uncertain' or evidence.get('invalid')
                or (review and (not isinstance(review, str) or review not in completion.WAIT_REVIEWS))
                or (isinstance(wait, dict) and wait.get('stalled') is True))


def scheduled_slots(start, zone, *, until=None):
    """Yield actual local quarter-hour instants in UTC, up to the supplied deadline.

    Search by UTC hour and the offsets at its two ends, so repeated or
    skipped hours (and fractional-hour timezones) are handled correctly.
    """
    start = start.astimezone(timezone.utc)
    hour = start.replace(minute=0, second=0, microsecond=0)
    hours = 193 if until is None else (until - hour) // timedelta(hours=1) + 1
    for _ in range(hours):
        offsets = {hour.astimezone(zone).utcoffset(),
                   (hour + timedelta(minutes=59, seconds=59)).astimezone(zone).utcoffset()}
        minutes = {(minute - int(offset.total_seconds() // 60)) % 60
                   for offset in offsets for minute in DISPATCH_MINUTES}
        for minute in sorted(minutes):
            at = hour + timedelta(minutes=minute)
            if at >= start and (until is None or at <= until) and at.astimezone(zone).minute in DISPATCH_MINUTES:
                yield at
        hour += timedelta(hours=1)


def earliest_slot(config, room, policies, now, zone):
    """Time-only forecast, irrespective of readiness or collection thresholds."""
    if not policies:
        return None
    try:
        retry = room_timing.next_retry(room, config)
        # Never suggest an already reached check, even during its dispatch minute.
        start = max(now + timedelta(microseconds=1), retry or now)
        for at in scheduled_slots(start, zone):
            if (room_timing.window_allows(config, at, zone.key)
                    and any(windows.allows(policy, at, zone.key) for policy in policies)):
                return at.isoformat()
    except (ValueError, TypeError, OverflowError, AttributeError, ZoneInfoNotFoundError):
        return None
    return None


class QueueOverview:
    """One read-only view with per-robot caches; never calls vendor services."""

    def __init__(self, manager, now):
        self.manager = manager
        self.now = now
        self.state = manager.state
        ha_config = getattr(manager.hass, 'config', None)
        self.language = getattr(ha_config, 'language', 'en')
        try:
            self.zone = ZoneInfo(getattr(ha_config, 'time_zone', 'UTC'))
        except (ValueError, TypeError, ZoneInfoNotFoundError):
            self.zone = None
        self.conflicts = {robot for robot, _ in room_config.conflicts(manager.rooms)}
        self.policies = {}
        self.ready = {}
        self.windows = {}
        self.forecasts = {}

    def policy(self, robot):
        if robot not in self.policies:
            try:
                self.policies[robot] = optimizer.policy_for(self.manager.policies, robot)
            except ValueError:
                self.policies[robot] = None
        return self.policies[robot]

    def assignment(self, item):
        robot = item['vacuum']
        codes = []
        if robot in self.conflicts:
            codes.append('duplicate_mapping')
        if robot in self.state['active']:
            codes.append('robot_reserved')
        policy = self.policy(robot)
        if policy is None:
            codes.append('invalid_policy')
        elif robot not in self.windows:
            self.windows[robot] = self.zone is not None and windows.allows(policy, self.now, self.zone.key)
        if policy is not None and not self.windows[robot]:
            codes.append('robot_window_closed')
        if not self.manager.mapping_valid(item):
            codes.append('map_mismatch')
        if robot not in self.ready:
            self.ready[robot] = self.manager.adapter.ready(robot)
        if not self.ready[robot]:
            codes.append('robot_not_ready')
        return {**deepcopy(item), 'blockers': codes}

    def pending(self, key, config, room, job):
        blockers = []
        if not model.room_enabled(self.state, key):
            blockers.append('paused')
        if model.in_flight(self.state, key):
            blockers.append('reserved')
        try:
            if self.zone is None:
                raise ValueError('Invalid timezone')
            if not room_timing.window_allows(config, self.now, self.zone.key):
                blockers.append('room_window_closed')
            if not room_timing.retry_allows(room, config, self.now):
                blockers.append('retry_delay')
        except (ValueError, TypeError, OverflowError, ZoneInfoNotFoundError):
            blockers.append('invalid_timing')
        assignments = [self.assignment(item) for item in room_config.mappings(config)]
        if not assignments:
            blockers.append('no_assignment')
        elif all(item['blockers'] for item in assignments):
            blockers.extend(dict.fromkeys(code for item in assignments for code in item['blockers']))
        manual_eligible = not blockers
        if not self.state['enabled']:
            blockers.append('auto_disabled')
        status = blockers[0] if blockers else 'eligible'
        queued = model.room_timestamp(model.waiting_since(job))
        result = {
            'status': status, 'status_message': label(status, self.language),
            'blockers': blockers, 'blocker_messages': [label(code, self.language) for code in blockers],
            'assignment_status': assignments,
            'manual_batch_eligible': manual_eligible,
            'automatic_batch_eligible': not blockers,
            'priority': 'urgent' if job.get('urgent', False) else 'normal',
        }
        policies = [self.policy(item['vacuum']) for item in assignments if item['vacuum'] not in self.conflicts]
        policies = [policy for policy in policies if policy is not None]
        # Cache shared room calendars per snapshot; never calculate from robot I/O.
        if self.zone is not None and policies and model.room_enabled(self.state, key):
            try:
                retry = room_timing.next_retry(room, config)
                cache_key = (config.get('room_window_enabled', False), config.get('room_windows'),
                             retry, tuple((p['window_enabled'], p['window_start'], p['window_end']) for p in policies))
                if cache_key not in self.forecasts:
                    self.forecasts[cache_key] = earliest_slot(config, room, policies, self.now, self.zone)
                result['earliest_scheduled_check'] = self.forecasts[cache_key]
            except (ValueError, TypeError, OverflowError):
                result['earliest_scheduled_check'] = None
        else:
            result['earliest_scheduled_check'] = None
        errors = [issue for issue in self.state.get('start_errors', {}).values()
                  if key in issue.get('rooms', []) and model.room_timestamp(issue.get('at')) is not None]
        if errors:
            latest = max(errors, key=lambda issue: model.room_timestamp(issue['at']))
            # Historical information, not an assertion that the error still applies.
            if queued is None or model.room_timestamp(latest['at']) >= queued:
                result['last_start_error'] = {**deepcopy(latest), 'message': describe(latest, self.language)}
        return result

    def active_rooms(self):
        rooms = {}
        for robot, batch in self.state['active'].items():
            evidence = batch.get('evidence') or {}
            review = batch.get('completion_review') or evidence.get('review')
            status = ('interrupting' if robot in self.state.get('interruptions', {}) else
                      'review_required' if review_required(batch) else batch['status'])
            for key, job in batch['jobs'].items():
                if key in batch.get('settled', {}):
                    continue
                rooms[key] = {'name': self.manager.rooms[key]['name'], 'robot': robot,
                              'batch_id': batch['id'], 'segment': job['segment'],
                              'status': status, 'status_message': label(status, self.language),
                              'reserved_at': batch['at'], 'command_at': batch.get('command_at'),
                              'review': review}
        return rooms
