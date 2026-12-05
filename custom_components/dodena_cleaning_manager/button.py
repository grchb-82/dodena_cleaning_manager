from homeassistant.components.button import ButtonEntity
from .entity import ManagerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    async_add_entities([RoomButton(m, key, kind, label) for key in m.rooms for kind, label in [('request', 'Reinigung anfordern'), ('cancel', 'Wartenden Auftrag stornieren')]])


class RoomButton(ManagerEntity, ButtonEntity):
    def __init__(self, m, key, kind, name):
        super().__init__(m, key, kind, name)
        self.kind = kind
        self._attr_icon = 'mdi:clipboard-plus-outline' if kind == 'request' else 'mdi:clipboard-remove-outline'

    async def async_press(self):
        if self.kind == 'request':
            await self.manager.request(self.key)
        else:
            await self.manager.cancel(self.key)
