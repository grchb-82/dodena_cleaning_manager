"""Read-only room access gate using explicitly configured HA contact sensors."""
import re

FIELD = 'door_sensors'
CLOSED = 'door_closed'
UNKNOWN = 'door_sensor_unavailable'
BLOCKERS = (CLOSED, UNKNOWN)
_ENTITY_ID = re.compile(r'binary_sensor\.[a-z0-9_]+\Z')


def sensors(config):
    """Validate persisted selector values; absent configuration is unrestricted."""
    values = config.get(FIELD, [])
    if (not isinstance(values, list)
            or any(not isinstance(value, str) or not _ENTITY_ID.fullmatch(value)
                   for value in values)
            or len(set(values)) != len(values)):
        raise ValueError('Expected unique binary sensor entity IDs')
    return tuple(values)


def status(hass, config):
    """Every configured contact must explicitly report on (open)."""
    try:
        entities = sensors(config)
    except ValueError:
        return UNKNOWN
    if not entities:
        return 'unconfigured'
    states = getattr(hass, 'states', None)
    if states is None:
        return UNKNOWN
    values = []
    for entity in entities:
        contact = states.get(entity)
        attributes = getattr(contact, 'attributes', {}) or {}
        values.append(None if attributes.get('restored') is True else getattr(contact, 'state', None))
    if 'off' in values:
        return CLOSED
    return 'open' if all(value == 'on' for value in values) else UNKNOWN


def first_blocker(hass, configs):
    for config in configs:
        code = status(hass, config)
        if code in BLOCKERS:
            return code
    return None


def permits(hass, config):
    return status(hass, config) not in BLOCKERS


def room_permits(manager, key):
    """Missing room configuration never releases a pending request."""
    return key in manager.rooms and permits(manager.hass, manager.rooms[key])


def watched_entities(rooms):
    """Only subscribe to valid lists; a damaged room remains fail-closed."""
    entities = set()
    for config in rooms.values():
        try:
            entities.update(sensors(config))
        except ValueError:
            continue
    return sorted(entities)
