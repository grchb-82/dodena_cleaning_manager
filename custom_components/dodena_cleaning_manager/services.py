"""Domain-wide actions with explicit authorization and loaded-entry checks."""
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from .const import DOMAIN
from . import action_selection, profiles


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
        manager = loaded_manager(hass)
        keys = action_selection.resolve_rooms(hass, manager, call.data, multiple=True)
        changes = action_selection.profile_changes(call.data)
        if len(keys) == 1:
            await manager.request(keys[0], call.data['urgent'], changes)
        else:
            await manager.request_many(keys, call.data['urgent'], changes)

    async def cancel(call):
        manager = loaded_manager(hass)
        key, = action_selection.resolve_rooms(hass, manager, call.data)
        await manager.cancel(key)

    async def resolve(call):
        await loaded_manager(hass).resolve(
            call.data['robot'], call.data['batch_id'], call.data['successful_rooms'])

    async def clean_now(call):
        await loaded_manager(hass).clean_now(call.data.get('robot'))

    async_register_admin_service(hass, DOMAIN, 'clean_now', clean_now, vol.Schema({
        vol.Optional('robot'): cv.entity_id,
    }))

    async def clean_room_now(call):
        manager = loaded_manager(hass)
        key, = action_selection.resolve_rooms(hass, manager, call.data)
        await manager.clean_room_now(key, action_selection.profile_changes(call.data))

    async def clean_all_now(call):
        await loaded_manager(hass).clean_all_now()

    room_schema = vol.Schema({vol.Optional('room'): cv.string,
                              vol.Optional('area'): cv.string,
                              vol.Optional('device'): cv.string})
    request_schema = vol.Schema({vol.Optional('room'): cv.string,
                                 vol.Optional('areas'): action_selection.selection_ids,
                                 vol.Optional('devices'): action_selection.selection_ids})
    profile_fields = {vol.Optional(key): object for key in profiles.DEFAULTS}
    profile_fields[vol.Optional('profile')] = dict
    async_register_admin_service(hass, DOMAIN, 'clean_room_now', clean_room_now,
                                 room_schema.extend(profile_fields))
    async_register_admin_service(hass, DOMAIN, 'clean_all_now', clean_all_now, vol.Schema({}))
    async_register_admin_service(hass, DOMAIN, 'request_cleaning', request, request_schema.extend({**profile_fields, vol.Optional('urgent', default=False): bool}))
    async_register_admin_service(hass, DOMAIN, 'cancel_request', cancel, room_schema)
    async_register_admin_service(hass, DOMAIN, 'resolve_batch', resolve, vol.Schema({
        vol.Required('robot'): cv.entity_id,
        vol.Required('batch_id'): cv.string,
        vol.Required('successful_rooms'): [cv.string],
    }))
