from homeassistant.components.number import NumberEntity, NumberMode
from .entity import ManagerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    async_add_entities([Interval(m, key) for key in m.rooms])


class Interval(ManagerEntity, NumberEntity):
    _attr_native_min_value = 0
    _attr_native_max_value = 720
    _attr_native_step = 1
    _attr_native_unit_of_measurement = 'h'
    _attr_mode = NumberMode.BOX
    _attr_icon = 'mdi:timer-outline'

    def __init__(self, m, key):
        super().__init__(m, key, 'interval', 'Reinigungsintervall')

    @property
    def native_value(self):
        return self.room['interval']

    async def async_set_native_value(self, value):
        await self.manager.interval(self.key, value)
