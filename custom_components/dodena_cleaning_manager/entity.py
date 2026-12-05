"""Shared entity lifecycle and room device grouping."""
from homeassistant.helpers.entity import Entity, DeviceInfo
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.core import callback
from .const import DOMAIN, NAME


class ManagerEntity(Entity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, manager, key, kind, name):
        self.manager, self.key = manager, key
        self._attr_unique_id = f'{manager.entry.entry_id}_{key or "manager"}_{kind}'
        self._attr_translation_key = kind
        label = manager.rooms[key]['name'] if key else NAME
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, f'{manager.entry.entry_id}_{key or "manager"}')}, name=label, manufacturer='DODENA', model='Cleaning room' if key else 'Cleaning Manager')

    @property
    def room(self):
        return self.manager.state['rooms'][self.key]

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        # Apply an explicitly configured HA area; leave legacy rooms untouched.
        if self.key and 'area_id' in self.manager.rooms[self.key]:
            area_id = self.manager.rooms[self.key]['area_id'] or None
            areas = ar.async_get(self.hass)
            if area_id is None or areas.async_get_area(area_id):
                devices = dr.async_get(self.hass)
                device = devices.async_get_device_by_identifier(
                    (DOMAIN, f'{self.manager.entry.entry_id}_{self.key}'), self.manager.entry.entry_id)
                if device and device.area_id != area_id:
                    devices.async_update_device(device.id, area_id=area_id)
        self.async_on_remove(async_dispatcher_connect(self.hass, self.manager.signal, self.changed))

    @callback
    def changed(self):
        self.async_write_ha_state()
