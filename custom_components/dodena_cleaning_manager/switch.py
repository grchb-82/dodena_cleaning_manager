from homeassistant.components.switch import SwitchEntity
from .entity import ManagerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    async_add_entities([DispatchSwitch(m)] + [RoomSwitch(m, key) for key in m.rooms])


class DispatchSwitch(ManagerEntity, SwitchEntity):
    _attr_icon = 'mdi:robot-vacuum'

    def __init__(self, m):
        super().__init__(m, None, 'enabled', 'Automatischen Sammelversand aktivieren')

    @property
    def is_on(self):
        return self.manager.state['enabled']

    async def async_turn_on(self, **kwargs):
        await self.manager.enable(True)

    async def async_turn_off(self, **kwargs):
        await self.manager.enable(False)


class RoomSwitch(ManagerEntity, SwitchEntity):
    _attr_icon = 'mdi:room-service-outline'

    def __init__(self, m, key):
        super().__init__(m, key, 'room_enabled', 'Raum aktiv')

    @property
    def is_on(self):
        return self.room.get('enabled', True)

    async def async_turn_on(self, **kwargs):
        await self.manager.room_enable(self.key, True)

    async def async_turn_off(self, **kwargs):
        await self.manager.room_enable(self.key, False)
