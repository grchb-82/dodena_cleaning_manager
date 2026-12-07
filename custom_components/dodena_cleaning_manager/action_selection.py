"""Translate native HA selection IDs into exact Cleaning Manager room keys."""
from homeassistant.exceptions import HomeAssistantError
from .const import DOMAIN
from . import profiles
from .optimizer import integer


TARGET_FIELDS = ('room', 'area', 'device', 'areas', 'devices')


def selection_ids(value):
    """Accept native selector output; reject empty, non-string and ambiguous input."""
    items = [value] if isinstance(value, str) else value
    if (not isinstance(items, list) or not items or len(items) > 255
            or any(not isinstance(item, str) or not item or item != item.strip()
                   for item in items)):
        raise ValueError('Expected a non-empty selection of IDs')
    return list(dict.fromkeys(items))


def target_field(data, multiple=False):
    fields = [key for key in TARGET_FIELDS if key in data]
    allowed = {'room', 'areas', 'devices'} if multiple else {'room', 'area', 'device'}
    if len(fields) != 1 or fields[0] not in allowed:
        raise HomeAssistantError('Select exactly one room, area or device input')
    return fields[0]


def resolve_rooms(hass, manager, data, *, multiple=False):
    field = target_field(data, multiple)
    try:
        ids = selection_ids(data[field])
    except ValueError as exc:
        raise HomeAssistantError(str(exc)) from exc
    if (not multiple or field == 'room') and len(ids) != 1:
        raise HomeAssistantError('Exactly one room required')
    if field == 'room':
        # The existing YAML interface uses a DODENA key, never a segment ID.
        if ids[0] not in manager.rooms:
            raise HomeAssistantError(f'Unknown DODENA room: {ids[0]}')
        return ids

    from homeassistant.helpers import area_registry as ar, device_registry as dr
    registry = dr.async_get(hass)
    entry_id = manager.entry.entry_id
    devices = {}
    for key in manager.rooms:
        identifier = (DOMAIN, f'{entry_id}_{key}')
        device = registry.async_get_device_by_identifier(identifier, entry_id)
        # Exact identity plus config-entry ownership, including HA versions
        # where ownership is exposed as a collection instead of a single ID.
        if not device or identifier not in device.identifiers:
            continue
        owner = getattr(device, 'config_entry_id', None)
        owned = (owner == entry_id if owner is not None
                 else entry_id in getattr(device, 'config_entries', ()))
        if owned and not getattr(device, 'disabled_by', None):
            devices[key] = device
    result = []
    for selected in ids:
        if field in ('area', 'areas'):
            if ar.async_get(hass).async_get_area(selected) is None:
                raise HomeAssistantError(f'Unknown Home Assistant area: {selected}')
            matches = [key for key, device in devices.items() if device.area_id == selected]
        else:
            matches = [key for key, device in devices.items() if device.id == selected]
        if len(matches) != 1:
            raise HomeAssistantError(f'Selection {selected} must identify exactly one DODENA room; use the room device if ambiguous')
        result.extend(matches)
    return list(dict.fromkeys(result))


def profile_changes(data):
    """Merge neither competing input methods nor silently substituted values."""
    fields = {key: data[key] for key in profiles.DEFAULTS if key in data}
    if 'profile' in data:
        if fields:
            raise HomeAssistantError('Use either the YAML profile or individual profile fields, not both')
        return data['profile']
    if not fields:
        return None
    try:
        for field in ('wetness_level', 'cleaning_times'):
            if field in fields:
                fields[field] = integer(fields[field], 1, 32 if field == 'wetness_level' else 3)
        if any(value == profiles.DEFAULTS[key] for key, value in fields.items()):
            raise ValueError('Omit fields to inherit the room profile')
        profiles.profile(fields)
    except (ValueError, TypeError) as exc:
        raise HomeAssistantError(str(exc)) from exc
    return fields
