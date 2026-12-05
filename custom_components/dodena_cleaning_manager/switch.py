from homeassistant.components.switch import SwitchEntity
from .entity import ManagerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([DispatchSwitch(entry.runtime_data)])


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
