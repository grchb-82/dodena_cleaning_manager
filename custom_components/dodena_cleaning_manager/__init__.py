"""DODENA Cleaning Manager setup."""
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from .const import DOMAIN, PLATFORMS
from .manager import Manager
from .services import async_setup_services
from .registry import reconcile_removed_rooms, reconcile_removed_cost_sensors
from .resource_config import without_legacy_prices

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass, config):
    from .frontend import register_card
    await register_card(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(hass, entry):
    options = without_legacy_prices(entry.options)
    if options != entry.options:
        hass.config_entries.async_update_entry(entry, options=options)
    manager = Manager(hass, entry, entry.options.get('rooms', entry.data['rooms']))
    await manager.load()
    reconcile_removed_rooms(hass, entry, manager)
    reconcile_removed_cost_sensors(hass, entry)
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    manager.start()
    return True


async def async_unload_entry(hass, entry):
    manager = entry.runtime_data
    await manager.stop()
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        manager.closing = False
        manager.start()
        return False
    return True


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f'{DOMAIN}.{entry.entry_id}').async_remove()
