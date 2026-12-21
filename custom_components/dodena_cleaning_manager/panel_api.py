"""Admin-only WebSocket commands for room access configuration."""
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .services import loaded_manager
from . import room_access_config


def register(hass):
    for command in (get_room_access, set_room_access):
        websocket_api.async_register_command(hass, command)


@websocket_api.require_admin
@websocket_api.websocket_command({
    vol.Required('type'): f'{DOMAIN}/room_access/get',
    vol.Required('room'): str,
})
@websocket_api.async_response
async def get_room_access(hass, connection, msg):
    try:
        manager = loaded_manager(hass)
        async with manager.lock:
            manager.check_manual()
            if msg['room'] not in manager.rooms:
                raise ValueError('Unknown room')
            result = room_access_config.snapshot(manager.rooms[msg['room']])
    except (ValueError, HomeAssistantError) as exc:
        connection.send_error(msg['id'], 'invalid_configuration', str(exc))
        return
    connection.send_result(msg['id'], result)


@websocket_api.require_admin
@websocket_api.websocket_command({
    vol.Required('type'): f'{DOMAIN}/room_access/set',
    vol.Required('room'): str,
    vol.Required('revision'): str,
    vol.Required('door_sensors'): [str],
    vol.Required('request_tag'): str,
    vol.Required('priority_tag'): str,
})
@websocket_api.async_response
async def set_room_access(hass, connection, msg):
    try:
        manager = loaded_manager(hass)
        changes = {field: msg[field] for field in room_access_config.FIELDS}
        result = await room_access_config.update(manager, msg['room'], msg['revision'], changes)
    except (ValueError, HomeAssistantError) as exc:
        connection.send_error(msg['id'], 'invalid_configuration', str(exc))
        return
    connection.send_result(msg['id'], result)
