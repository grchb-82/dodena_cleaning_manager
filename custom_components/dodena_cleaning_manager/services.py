"""Domain-wide actions with explicit authorization and loaded-entry checks."""
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from .const import DOMAIN


def loaded_manager(hass):
    entries = [entry for entry in hass.config_entries.async_entries(DOMAIN)
               if entry.state is ConfigEntryState.LOADED]
    if len(entries) != 1 or entries[0].runtime_data.closing:
        raise HomeAssistantError('Exactly one loaded Cleaning Manager is required')
    return entries[0].runtime_data


@callback
def async_setup_services(hass):
    """Register once; actions remain discoverable while the entry is unloaded."""
    async def request(call):
        await loaded_manager(hass).request(call.data['room'], call.data['urgent'], call.data.get('profile'))

    async def cancel(call):
        await loaded_manager(hass).cancel(call.data['room'])

    async def resolve(call):
        await loaded_manager(hass).resolve(
            call.data['robot'], call.data['batch_id'], call.data['successful_rooms'])

    async def clean_now(call):
        await loaded_manager(hass).clean_now(call.data.get('robot'))

    async_register_admin_service(hass, DOMAIN, 'clean_now', clean_now, vol.Schema({
        vol.Optional('robot'): cv.entity_id,
    }))

    async def clean_room_now(call):
        await loaded_manager(hass).clean_room_now(call.data['room'], call.data.get('profile'))

    async def clean_all_now(call):
        await loaded_manager(hass).clean_all_now()

    room_schema = vol.Schema({vol.Required('room'): cv.string})
    async_register_admin_service(hass, DOMAIN, 'clean_room_now', clean_room_now,
                                 room_schema.extend({vol.Optional('profile'): dict}))
    async_register_admin_service(hass, DOMAIN, 'clean_all_now', clean_all_now, vol.Schema({}))
    async_register_admin_service(hass, DOMAIN, 'request_cleaning', request, room_schema.extend({vol.Optional('urgent', default=False): bool, vol.Optional('profile'): dict}))
    async_register_admin_service(hass, DOMAIN, 'cancel_request', cancel, room_schema)
    async_register_admin_service(hass, DOMAIN, 'resolve_batch', resolve, vol.Schema({
        vol.Required('robot'): cv.entity_id,
        vol.Required('batch_id'): cv.string,
        vol.Required('successful_rooms'): [cv.string],
    }))
