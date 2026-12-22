"""Read-only queue explanations and bounded calendar forecasts.

A forecast describes temporal eligibility for an automatic quarter-hour check,
not a reservation, a promised start or proof of a usable profile.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from . import completion, model, optimizer, room_config, room_timing, windows, dispatch_recovery, manual_queue, immediate, mop_sequence, door_access
from .diagnostic_messages import describe
from .const import DISPATCH_MINUTES


LABELS = {
    'interrupting': 'Wiederherstellung nach früherer Unterbrechung',
    'immediate_pending': 'Sofortreinigung vorgemerkt',
    'priority_start_failed': 'Sofortauftrag: Startfehler',
    'paused': 'Raum pausiert', 'reserved': 'Vorheriger Auftrag noch nicht geklärt',
    'room_window_closed': 'Raumzeitfenster geschlossen', 'retry_delay': 'Wiederholungswartezeit',
    'no_assignment': 'Kein Roboter zugeordnet', 'duplicate_mapping': 'Mehrdeutige Raumzuordnung',
    'robot_reserved': 'Roboter für anderen Auftrag reserviert', 'robot_window_closed': 'Roboterzeitfenster geschlossen',
    'map_mismatch': 'Karte oder Zuordnung nicht verfügbar', 'robot_not_ready': 'Roboter nicht startbereit',
    'auto_disabled': 'Automatischer Versand ausgeschaltet', 'eligible': 'Für Sammelprüfung freigegeben',
    'invalid_timing': 'Zeitkonfiguration ungültig', 'invalid_policy': 'Sammelregeln ungültig',
    'dispatching': 'Auftrag wird vorbereitet', 'sent': 'Auftrag gesendet / Abschluss ausstehend',
    'review_required': 'Auftragsabschluss muss geprüft werden',
    'robot_identity_missing': 'Roboterzuordnung fehlt', 'robot_unavailable': 'Roboter nicht verfügbar',
    'robot_state_busy': 'Roboter beschäftigt oder nicht verfügbar', 'service_missing': 'Dreame-Reinigungsaktion fehlt',
    'mop_change_busy': 'Moppwechsel läuft', 'health_blocking': 'Roboter meldet Betriebsstörung',
    'health_unknown': 'Fehlerstatus unbekannt', 'station_busy': 'Roboter oder Station beschäftigt',
    'undocked_idle': 'Roboter steht außerhalb der Station', 'station_clean_water': 'Frischwassertank prüfen',
    'station_dirty_water': 'Schmutzwassertank prüfen', 'station_low_water_warning': 'Wasserversorgung prüfen',
    'station_dust_bag_status': 'Staubbeutel prüfen', 'station_detergent': 'Reinigungsmittel prüfen', 'dispatch_cooldown': 'Schnittstellen-Wiederholungswartezeit',
    'sequence_restore': 'Reinigungsreihenfolge wird wiederhergestellt', 'priority_reserved': 'Roboter für Sofortauftrag reserviert',
    'manual_retry': 'Manuelle Wiederholungswartezeit', 'manual_wait': 'Manuelle Abarbeitung vorgemerkt',
    'collecting': 'Sammelbedingungen noch nicht erfüllt',
    'door_closed': 'Wartet auf Türöffnung', 'door_sensor_unavailable': 'Türsensor nicht verfügbar',

}


def label(code, language):
    if str(language).lower().startswith('de'):
        return LABELS.get(code, code)
    if code == 'priority_start_failed':
        return 'Priority request: start failed'
    if code == door_access.CLOSED:
        return 'Waiting for door to open'
    if code == door_access.UNKNOWN:
        return 'Door sensor unavailable'
    return code.replace('_', ' ').capitalize()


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


def next_check(now, zone):
    """Next regular global check, independent of room and robot windows."""
    if zone is None:
        return None
    return next(scheduled_slots(now + timedelta(microseconds=1), zone), None)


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
        self.manual = manual_queue.valid(self.state, manager.rooms)
        self.priority_robots = immediate.reserved_robots(self.state, manager)

    def policy(self, robot):
        if robot not in self.policies:
            try:
                self.policies[robot] = optimizer.policy_for(self.manager.policies, robot)
            except ValueError:
                self.policies[robot] = None
        return self.policies[robot]

    def assignment(self, item, *, drain=False):
        robot = item['vacuum']
        codes = []
        if robot in self.conflicts:
            codes.append('duplicate_mapping')
        if robot in self.state['active']:
            codes.append('robot_reserved')
        if robot in self.priority_robots:
            codes.append('priority_reserved')
        if robot in mop_sequence.records(self.state):
            codes.append('sequence_restore')
        if not dispatch_recovery.retry_allowed(self.state.get('dispatch_cooldowns', {}).get(robot, {}), self.now.isoformat()):
            codes.append('dispatch_cooldown')
        policy = self.policy(robot)
        if policy is None:
            codes.append('invalid_policy')
        elif robot not in self.windows:
            self.windows[robot] = self.zone is not None and windows.allows(policy, self.now, self.zone.key)
        if policy is not None and not drain and not self.windows[robot]:
            codes.append('robot_window_closed')
        if not self.manager.mapping_valid(item):
            codes.append('map_mismatch')
        cache_key = (robot, drain)
        if cache_key not in self.ready:
            adapter = self.manager.adapter
            reader = getattr(adapter, 'readiness_status', None)
            result = reader(robot) if callable(reader) else None
            if isinstance(result, tuple) and len(result) == 2 and isinstance(result[0], str):
                self.ready[cache_key] = result[0]
            elif callable(reader) and result is None and not drain:
                self.ready[cache_key] = None
            else:
                ready = getattr(adapter, 'immediate_ready', adapter.ready) if drain else adapter.ready
                self.ready[cache_key] = None if ready(robot) else 'robot_not_ready'
        if self.ready[cache_key]:
            codes.append(self.ready[cache_key])
        return {**deepcopy(item), 'blockers': codes}

    def pending(self, key, config, room, job):
        access = door_access.status(self.manager.hass, config)
        blockers = [access] if access in door_access.BLOCKERS else []
        failure = immediate.start_failure(self.state, key)
        if failure is not None:
            blockers.insert(0, 'priority_start_failed')
        intent = self.manual.get(key)
        drain = intent is not None
        if not model.room_enabled(self.state, key):
            blockers.append('paused')
        if model.in_flight(self.state, key):
            blockers.append('reserved')
        try:
            if self.zone is None:
                raise ValueError('Invalid timezone')
            if not drain and not room_timing.window_allows(config, self.now, self.zone.key):
                blockers.append('room_window_closed')
            if not drain and not room_timing.retry_allows(room, config, self.now):
                blockers.append('retry_delay')
        except (ValueError, TypeError, OverflowError, ZoneInfoNotFoundError):
            blockers.append('invalid_timing')
        if drain and not manual_queue.attempt_allowed(intent, self.now.isoformat()):
            blockers.append('manual_retry')
        assignments = [self.assignment(item, drain=drain) for item in room_config.mappings(config)
                       if not drain or intent.get('robot') in (None, item['vacuum'])]
        if not assignments:
            blockers.append('no_assignment')
        elif all(item['blockers'] for item in assignments):
            blockers.extend(dict.fromkeys(code for item in assignments for code in item['blockers']))
        manual_eligible = not blockers
        if not drain and not self.state['enabled']:
            blockers.append('auto_disabled')
        # An eligible room is not guaranteed to be selected by the optimizer.
        # Only display a collection decision made for this exact queued request.
        collection = getattr(self.manager, '_collection_waits', {}).get(key, {})
        collecting = not blockers and collection.get('id') == job.get('id') and bool(collection.get('at'))
        status = blockers[0] if blockers else 'manual_wait' if drain else 'collecting' if collecting else 'eligible'
        queued = model.room_timestamp(model.waiting_since(job))
        result = {
            'status': status, 'status_message': label(status, self.language),
            'door_access': access,
            'blockers': blockers, 'blocker_messages': [label(code, self.language) for code in blockers],
            'assignment_status': assignments,
            'manual_batch_eligible': manual_eligible,
            'automatic_batch_eligible': not blockers and not drain,
            'priority': 'urgent' if job.get('urgent', False) else 'normal',
            'last_collection_check': collection.get('at') if collecting else None,
        }
        policies = [self.policy(item['vacuum']) for item in assignments if item['vacuum'] not in self.conflicts]
        policies = [policy for policy in policies if policy is not None]
        # Cache shared room calendars per snapshot; never calculate from robot I/O.
        if not drain and self.zone is not None and policies and model.room_enabled(self.state, key):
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
        check = next_check(self.now, self.zone) if self.state['enabled'] else None
        result['next_check'] = check.isoformat() if check else None
        errors = [issue for issue in self.state.get('start_errors', {}).values()
                  if key in issue.get('rooms', []) and model.room_timestamp(issue.get('at')) is not None]
        if failure is not None:
            latest = {field: failure[field] for field in ('at', 'code', 'detail')}
            result['last_start_error'] = {**latest, 'message': describe(latest, self.language)}
        elif errors:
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
            issue = self.state.get('completion_errors', {}).get(robot, {})
            if review_required(batch) and issue.get('batch_id') == batch['id'] and not issue.get('recovered'):
                review = issue.get('code') or review
            status = ('interrupting' if robot in self.state.get('interruptions', {}) else
                      'review_required' if review_required(batch) else batch['status'])
            for key, job in batch['jobs'].items():
                if key in batch.get('settled', {}):
                    continue
                rooms[key] = {'name': self.manager.rooms[key]['name'], 'robot': robot,
                              'batch_id': batch['id'], 'segment': job['segment'],
                              'status': status, 'status_message': label(status, self.language),
                              'reserved_at': batch['at'], 'command_at': batch.get('command_at'),
                              'review': review,
                              'review_message': describe({'code': review}, self.language) if isinstance(review, str) else None}
        return rooms
