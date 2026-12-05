"""DODENA Cleaning Manager setup."""
import voluptuous as vol
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from .const import DOMAIN, PLATFORMS
from .manager import Manager


async def async_setup_entry(hass, entry):
    manager = Manager(hass, entry, entry.options.get('rooms', entry.data['rooms']))
    await manager.load()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def request(call):
        await manager.request(call.data['room'])

    async def cancel(call):
        await manager.cancel(call.data['room'])

    async def resolve(call):
        await manager.resolve(call.data['robot'], call.data['batch_id'], call.data['successful_rooms'])

    for name, handler in [('request_cleaning', request), ('cancel_request', cancel)]:
        hass.services.async_register(DOMAIN, name, handler, schema=vol.Schema({vol.Required('room'): cv.string}))
    hass.services.async_register(DOMAIN, 'resolve_batch', resolve, schema=vol.Schema({
        vol.Required('robot'): cv.entity_id, vol.Required('batch_id'): cv.string,
        vol.Required('successful_rooms'): vol.All(cv.ensure_list, [cv.string]),
    }))
    manager.start()
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    for name in ('request_cleaning', 'cancel_request', 'resolve_batch'):
        hass.services.async_remove(DOMAIN, name)
    return True


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f'{DOMAIN}.{entry.entry_id}').async_remove()
