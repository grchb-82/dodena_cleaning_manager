from copy import deepcopy
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from .entity import ManagerEntity
from .model import waiting_since, room_enabled, room_timestamp
from .room_config import mappings
from .diagnostic_messages import describe


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    async_add_entities([QueueSensor(m), BatchSensor(m), CapabilitySensor(m), StartErrorSensor(m), CompletionErrorSensor(m), ProfileWarningSensor(m)] + [RoomTime(m, key, field, label) for key in m.rooms for field, label in [('last_request', 'Letzter Reinigungsauftrag'), ('last_success', 'Letzte erfolgreiche Reinigung'), ('last_cancel', 'Letzte Stornierung'), ('last_vacuum', 'Letztes Saugen'), ('last_mop', 'Letztes Wischen')]])


class RoomTime(ManagerEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, m, key, field, name):
        super().__init__(m, key, field, name)
        self.field = field

    @property
    def native_value(self):
        value = self.room.get(self.field)
        return room_timestamp(value)


class QueueSensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:clipboard-list-outline'

    def __init__(self, m):
        super().__init__(m, None, 'queue', 'Offene Reinigungsaufträge')

    @property
    def native_value(self):
        return len(self.extra_state_attributes['rooms'])

    @property
    def extra_state_attributes(self):
        pending = {}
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
                'assignments': deepcopy(mappings(config)),
                'eligible_assignments': [item['vacuum'] for item in mappings(config)
                                         if self.manager.mapping_valid(item)],
            }
            for field in ('tasks', 'regular', 'profile_override'):
                if field in job:
                    pending[key][field] = deepcopy(job[field])
        return {'rooms': pending, 'last_dispatch_window': self.manager.state['last_slot']}


class BatchSensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:robot-vacuum'

    def __init__(self, m):
        super().__init__(m, None, 'batches', 'Laufende Sammelaufträge')

    @property
    def native_value(self):
        return len(self.manager.state['active'])

    @property
    def extra_state_attributes(self):
        # Publish a snapshot, not mutable references into the persisted queue.
        return {'batches': deepcopy(self.manager.state['active'])}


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
