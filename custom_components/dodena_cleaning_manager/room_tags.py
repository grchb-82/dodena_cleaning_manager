"""Optional per-room NFC/RFID routing; no physical commands or tag secrets in sensors."""
from . import resource_config as rc

REGULAR = 'request_tag'
PRIORITY = 'priority_tag'
FIELDS = (REGULAR, PRIORITY)


def tag_id(value):
    """Use HA's opaque, case-sensitive tag ID, not a parsed RFID number."""
    if not isinstance(value, str) or len(value) > 255 or any(not c.isprintable() for c in value):
        raise ValueError('Invalid tag ID')
    return value.strip()


def values(room):
    return {field: tag_id(room.get(field, '')) for field in FIELDS}


def resource_tags(policies):
    """Include disabled maintenance assignments to prevent later collisions."""
    if not isinstance(policies, dict):
        raise ValueError('Invalid resource policies')
    return {tag_id(raw.get('tag_' + action, ''))
            for raw in policies.values() if isinstance(raw, dict)
            for action in rc.TAG_ACTIONS} - {''}


def configured_tags(rooms):
    return {tag_id(room.get(field, '')) for room in rooms.values() for field in FIELDS} - {''}


def validate(rooms, policies):
    tags = [tag for room in rooms.values() for tag in values(room).values() if tag]
    if len(set(tags)) != len(tags) or set(tags) & resource_tags(policies):
        raise ValueError('Tag already assigned to a room or maintenance action')


def target(rooms, policies, data):
    """Ambiguous or malformed assignments never trigger any room."""
    tag = data.get('tag_id') if isinstance(data, dict) else None
    if not isinstance(tag, str) or not tag or len(tag) > 255:
        return None
    try:
        if tag in resource_tags(policies):
            return None
        matches = [(key, field == PRIORITY)
                   for key, room in rooms.items()
                   for field, value in values(room).items() if value == tag]
    except ValueError:
        return None
    return matches[0] if len(matches) == 1 else None
