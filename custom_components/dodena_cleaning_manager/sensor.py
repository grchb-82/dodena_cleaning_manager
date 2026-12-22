from copy import deepcopy
from datetime import datetime, timezone
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from .entity import ManagerEntity
from .model import waiting_since, room_enabled, room_timestamp
from .room_config import mappings
from .diagnostic_messages import describe
from . import room_timing, door_access
from .queue_overview import QueueOverview, next_check, review_required
from . import due_forecast, planning


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    entities = [QueueSensor(m), BatchSensor(m), CapabilitySensor(m), StartErrorSensor(m),
                CompletionErrorSensor(m), StationActivitySensor(m), PlanningSensor(m), ProfileWarningSensor(m),
                RoomNamesSensor(m, False), RoomNamesSensor(m, True), RoomNamesSensor(m, True, review=True)]
    timestamps = [('last_request', 'Letzter Reinigungsauftrag'),
                  ('last_success', 'Letzte erfolgreiche Reinigung'),
                  ('last_cancel', 'Letzte Stornierung'), ('last_vacuum', 'Letztes Saugen'),
                  ('last_mop', 'Letztes Wischen'), ('last_failed_attempt', 'Letzter Fehlversuch')]
    for key in m.rooms:
        entities.extend(RoomTime(m, key, field, label) for field, label in timestamps)
        entities.extend(RoomResult(m, key, field) for field in
                        ('last_result', 'last_failure', 'consecutive_failures'))
        entities.append(RetryTime(m, key))
        entities.extend(RoomForecast(m, key, field) for field in RoomForecast.FIELDS)
    if getattr(m, 'resources', None) and m.resources.robots():
        from .resource_entities import resource_sensors
        entities.extend(resource_sensors(m))
    async_add_entities(entities)


class RoomTime(ManagerEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, m, key, field, name):
        super().__init__(m, key, field, name)
        self.field = field

    @property
    def native_value(self):
        value = self.room.get(self.field)
        return room_timestamp(value)


class RoomResult(ManagerEntity, SensorEntity):
    def __init__(self, m, key, field):
        super().__init__(m, key, field, field)
        self.field = field

    @property
    def native_value(self):
        if self.field == 'consecutive_failures':
            return self.room.get(self.field, 0)
        value = self.room.get(self.field) or {}
        return value.get('result' if self.field == 'last_result' else 'code')

    @property
    def extra_state_attributes(self):
        if self.field == 'consecutive_failures':
            threshold = room_timing.validate(self.manager.rooms[self.key])['failure_threshold']
            return {'notification_threshold': threshold, 'threshold_reached': bool(threshold and self.native_value >= threshold)}
        result = deepcopy(self.room.get(self.field) or {})
        if result:
            if self.field == 'last_failure':
                result['historical'] = True
                result['current_failure'] = bool(self.room.get('consecutive_failures', 0))
            language = getattr(getattr(self.manager.hass, 'config', None), 'language', 'en')
            result['message'] = describe(result, language)
        return result


class RetryTime(ManagerEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, m, key):
        super().__init__(m, key, 'next_retry', 'Nächster Reinigungsversuch')

    @property
    def native_value(self):
        return room_timing.next_retry(self.room, self.manager.rooms[self.key])


class RoomForecast(ManagerEntity, SensorEntity):
    FIELDS = {'due_at':'due', 'vacuum_due_at':'vacuum_due', 'mop_due_at':'mop_due',
              'earliest_start_at':'earliest_start', 'remaining_hours':'remaining_hours',
              'overdue_hours':'overdue_hours'}

    def __init__(self, m, key, field):
        super().__init__(m, key, field, field)
        self.field = field
        if field.endswith('_at'):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        else:
            self._attr_native_unit_of_measurement = 'h'
            self._attr_suggested_display_precision = 2

    def forecast(self):
        return due_forecast.forecast(self.manager, self.key, datetime.now(timezone.utc))

    @property
    def native_value(self):
        value = self.forecast()[self.FIELDS[self.field]]
        return round(value, 2) if isinstance(value, float) else value

    @property
    def extra_state_attributes(self):
        data = self.forecast()
        return {key:data[key] for key in ('immediately_due_unknown','paused','pending','active','automatic_enabled')}


class QueueSensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:clipboard-list-outline'

    def __init__(self, m):
        super().__init__(m, None, 'queue', 'Offene Reinigungsaufträge')

    @property
    def native_value(self):
        return sum(key in self.manager.rooms and bool(room['pending'])
                   for key, room in self.manager.state['rooms'].items())

    @property
    def extra_state_attributes(self):
        pending = {}
        overview = QueueOverview(self.manager, datetime.now(timezone.utc))
        for key, room in self.manager.state['rooms'].items():
            if key not in self.manager.rooms or not room['pending']:
                continue
            config = self.manager.rooms[key]
            job = room['pending']
            pending[key] = {
                'name': config['name'], 'requested_at': job['at'],
                'waiting_since': waiting_since(job), 'urgent': job.get('urgent', False),
                'vacuum': config['vacuum'], 'segment': config['segment'],
                'enabled': room_enabled(self.manager.state, key),
                'room_window_enabled': config.get('room_window_enabled', False),
                'room_timing_allowed': self.manager.room_start_allowed(key),
                'assignments': deepcopy(mappings(config)),
            }
            pending[key].update(overview.pending(key, config, room, job))
            pending[key]['eligible_assignments'] = [item['vacuum']
                for item in pending[key]['assignment_status'] if 'map_mismatch' not in item['blockers']]
            retry = room_timing.next_retry(room, config)
            if retry is not None:
                pending[key]['retry_not_before'] = retry.isoformat()
            for field in ('tasks', 'regular', 'profile_override'):
                if field in job:
                    pending[key][field] = deepcopy(job[field])
        intents = self.manager.state.get('immediate_requests', {})
        for key in set(pending) & set(intents):
            pending[key]['priority'] = 'immediate'
            pending[key]['immediate_requested'] = True
            if (pending[key]['door_access'] not in door_access.BLOCKERS
                    and pending[key]['status'] != 'priority_start_failed'):
                pending[key]['status'] = 'immediate_pending'
                pending[key]['status_message'] = 'Sofortreinigung vorgemerkt – wartet auf sichere Freigabe'
            pending[key]['earliest_scheduled_check'] = None
            pending[key]['automatic_batch_eligible'] = False
            pending[key]['manual_batch_eligible'] = False
        active = overview.active_rooms()
        review = {key: item for key, item in active.items() if item['status'] == 'review_required'}
        running = {key: item for key, item in active.items() if key not in review}
        check = next_check(overview.now, overview.zone) if self.manager.state['enabled'] else None
        return {'rooms': pending, 'last_dispatch_window': self.manager.state['last_slot'],
                'next_dispatch_check': check.isoformat() if check else None,
                'running_rooms': running, 'running_count': len(running),
                'review_rooms': review, 'review_count': len(review),
                'reserved_rooms': active, 'reserved_count': len(active),
                'immediate_rooms': {key: self.manager.rooms[key]['name'] for key in intents if key in self.manager.rooms},
                'immediate_count': len(intents),
                'automatic_dispatch_enabled': self.manager.state['enabled'],
                'eligible_count': sum(item['automatic_batch_eligible'] for item in pending.values())}


class RoomNamesSensor(ManagerEntity, SensorEntity):
    """Compact name list on the central device; full names in attributes."""

    def __init__(self, m, running, *, review=False):
        kind = 'review_room_names' if review else 'running_room_names' if running else 'waiting_room_names'
        super().__init__(m, None, kind, '')
        self.running = running
        self.review = review
        self._attr_icon = 'mdi:robot-vacuum' if running else 'mdi:clipboard-list-outline'

    def room_names(self):
        if self.running:
            keys = [key for batch in self.manager.state['active'].values()
                    if review_required(batch) == self.review
                    for key in batch['jobs'] if key not in batch.get('settled', {})]
        else:
            keys = [key for key, room in self.manager.state['rooms'].items() if room['pending']]
        return {key: self.manager.rooms[key]['name'] for key in keys if key in self.manager.rooms}

    @property
    def native_value(self):
        names = list(self.room_names().values())
        if not names:
            lang = getattr(getattr(self.manager.hass, 'config', None), 'language', 'en')
            return 'Keine' if str(lang).lower().startswith('de') else 'None'
        value = ', '.join(names)
        # HA state strings are bounded; attributes retain all names.
        if len(value) <= 255:
            return value
        suffix = f' … ({len(names)})'
        return value[:255-len(suffix)].rstrip() + suffix

    @property
    def extra_state_attributes(self):
        names = self.room_names()
        return {'rooms': names, 'count': len(names)}


class BatchSensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:robot-vacuum'

    def __init__(self, m):
        super().__init__(m, None, 'batches', 'Laufende Sammelaufträge')

    @property
    def native_value(self):
        return sum(not review_required(batch) for batch in self.manager.state['active'].values())

    @property
    def extra_state_attributes(self):
        # Publish a snapshot, not mutable references into the persisted queue.
        batches = self.manager.state['active']
        return {'batches': deepcopy(batches), 'reserved_count': len(batches),
                'review_count': sum(review_required(batch) for batch in batches.values())}


class CapabilitySensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:robot-vacuum-variant'

    def __init__(self, m):
        super().__init__(m, None, 'capabilities', 'Roboterfähigkeiten')

    @property
    def native_value(self):
        return len(self.manager.robot_capabilities())

    @property
    def extra_state_attributes(self):
        return {'robots': self.manager.robot_capabilities()}


class DiagnosticSensor(ManagerEntity, SensorEntity):
    """Persistent per-robot diagnostics; stable code and readable description."""
    _attr_icon = 'mdi:alert-circle-outline'
    field = ''

    @property
    def native_value(self):
        errors = self.manager.state.get(self.field, {})
        latest = max(errors.values(), key=lambda item: item['at'], default=None)
        return latest['code'] if latest else 'none'

    @property
    def extra_state_attributes(self):
        errors = deepcopy(self.manager.state.get(self.field, {}))
        config = getattr(getattr(self.manager, 'hass', None), 'config', None)
        language = getattr(config, 'language', 'en')
        for issue in errors.values():
            issue['message'] = describe(issue, language)
        return {'robots': errors}


class StartErrorSensor(DiagnosticSensor):
    field = 'start_errors'

    def __init__(self, m):
        super().__init__(m, None, 'last_start_error', 'Letzter Startfehler')


class CompletionErrorSensor(DiagnosticSensor):
    field = 'completion_errors'

    def __init__(self, m):
        super().__init__(m, None, 'last_completion_error', 'Letzter Abschlussfehler')


class ProfileWarningSensor(DiagnosticSensor):
    field = 'profile_warnings'
    _attr_icon = 'mdi:information-outline'

    def __init__(self, m):
        super().__init__(m, None, 'profile_warning', 'Profilhinweise')


class PlanningSensor(ManagerEntity, SensorEntity):
    """Live timeline snapshot; avoid recording large, changing forecasts."""
    _attr_icon = 'mdi:chart-gantt'
    _unrecorded_attributes = frozenset({'rooms', 'resources', 'observed_phases', 'robot_health', 'map_cameras'})

    def __init__(self, m):
        super().__init__(m, None, 'cleaning_plan', '')

    @property
    def native_value(self):
        return len(self.manager.rooms)

    @property
    def extra_state_attributes(self):
        return planning.snapshot(self.manager, datetime.now(timezone.utc))


class StationActivitySensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:water-sync'

    def __init__(self, m):
        super().__init__(m, None, 'completion_activity', '')

    @property
    def native_value(self):
        return planning.STATION_WAIT if planning.station_waits(self.manager.state) else 'none'

    @property
    def extra_state_attributes(self):
        return {'robots': planning.station_waits(self.manager.state)}
