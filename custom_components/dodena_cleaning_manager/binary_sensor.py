from homeassistant.components.binary_sensor import BinarySensorEntity
from .entity import ManagerEntity
from .manager import utcnow
from . import model


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    async_add_entities([RoomStatus(m, key, kind, label) for key in m.rooms for kind, label in [('pending', 'Auftrag wartet'), ('active', 'Auftrag läuft'), ('due', 'Reinigung fällig'), ('immediate', 'Sofortreinigung vorgemerkt')]])


class RoomStatus(ManagerEntity, BinarySensorEntity):
    _attr_icon = 'mdi:broom'

    def __init__(self, m, key, kind, name):
        super().__init__(m, key, kind, name)
        self.kind = kind

    @property
    def is_on(self):
        if self.kind == 'pending':
            return self.room['pending'] is not None
        if self.kind == 'immediate':
            return self.key in self.manager.state.get('immediate_requests', {})
        if self.kind == 'active':
            return model.unresolved(self.manager.state, self.key)
        return model.due(self.manager.state, self.key, utcnow(), self.manager.rooms[self.key])
