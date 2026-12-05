from copy import deepcopy
from datetime import datetime
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from .entity import ManagerEntity
from .model import waiting_since


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    async_add_entities([QueueSensor(m), BatchSensor(m)] + [RoomTime(m, key, field, label) for key in m.rooms for field, label in [('last_request', 'Letzter Reinigungsauftrag'), ('last_success', 'Letzte erfolgreiche Reinigung'), ('last_cancel', 'Letzte Stornierung')]])


class RoomTime(ManagerEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, m, key, field, name):
        super().__init__(m, key, field, name)
        self.field = field

    @property
    def native_value(self):
        value = self.room[self.field]
        return datetime.fromisoformat(value) if value else None


class QueueSensor(ManagerEntity, SensorEntity):
    _attr_icon = 'mdi:clipboard-list-outline'

    def __init__(self, m):
        super().__init__(m, None, 'queue', 'Offene Reinigungsaufträge')

    @property
    def native_value(self):
        return len(self.extra_state_attributes['rooms'])

    @property
    def extra_state_attributes(self):
        pending = {key: {'name': self.manager.rooms[key]['name'], 'requested_at': room['pending']['at'], 'waiting_since': waiting_since(room['pending']), 'urgent': room['pending'].get('urgent', False), 'vacuum': self.manager.rooms[key]['vacuum'], 'segment': self.manager.rooms[key]['segment']} for key, room in self.manager.state['rooms'].items() if key in self.manager.rooms and room['pending']}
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
