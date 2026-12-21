"""Transactional room access settings shared by the admin UI and runtime."""
from copy import deepcopy
import hashlib
import json

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.dispatcher import async_dispatcher_send

from . import door_access, room_tags

FIELDS = (door_access.FIELD, *room_tags.FIELDS)


def snapshot(room):
    """Return admin-only values and an opaque optimistic-concurrency revision."""
    raw = {field: room.get(field) for field in FIELDS}
    revision = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
    damaged = False
    try:
        doors = list(door_access.sensors(room))
    except ValueError:
        doors = []
        damaged = True
    tags = {}
    for field in room_tags.FIELDS:
        try:
            tags[field] = room_tags.tag_id(room.get(field, ''))
        except ValueError:
            tags[field] = ''
            damaged = True
    return {door_access.FIELD: doors, **tags, 'revision': revision, 'damaged': damaged}


def candidate(manager, key, revision, changes):
    if key not in manager.rooms:
        raise ValueError('Unknown room')
    old = snapshot(manager.rooms[key])
    if revision != old['revision']:
        raise ValueError('Room settings changed; reopen the editor')
    if set(changes) != set(FIELDS):
        raise ValueError('Invalid access settings')
    doors = door_access.sensors({door_access.FIELD: changes[door_access.FIELD]})
    # Existing missing contacts remain selectable, so a failure cannot silently
    # disable the door gate. New IDs must belong to a real binary sensor.
    registry = er.async_get(manager.hass)
    for entity in doors:
        if (entity not in old[door_access.FIELD] and not manager.hass.states.get(entity)
                and registry.async_get(entity) is None):
            raise ValueError('Unknown binary sensor')
    tags = room_tags.values(changes)
    rooms = deepcopy(manager.rooms)
    for field, value in {door_access.FIELD: list(doors), **tags}.items():
        if value:
            rooms[key][field] = value
        else:
            rooms[key].pop(field, None)
    room_tags.validate(rooms, manager.entry.options.get('resource_policies', {}))
    return rooms


async def update(manager, key, revision, changes):
    """Apply only door/tag fields, under the same lock as physical dispatch.

    Config entry options are HA's durable source of truth. No integration reload
    or restart is required, so in-progress completion observation is retained.
    """
    async with manager.lock:
        manager.check_manual()
        rooms = candidate(manager, key, revision, changes)
        if rooms == manager.rooms:
            return snapshot(rooms[key])
        # Prepare the new listener before committing the new configuration.
        doors = door_access.watched_entities(rooms)
        unsubscribe = (async_track_state_change_event(manager.hass, doors, manager.door_changed)
                       if doors else None)
        try:
            options = {**manager.entry.options, 'rooms': rooms}
            manager.hass.config_entries.async_update_entry(manager.entry, options=options)
        except Exception:
            if unsubscribe:
                unsubscribe()
            raise
        # Both assignments are synchronous; event callbacks cannot interleave.
        previous = manager.door_unsub
        manager.rooms = rooms
        manager.door_unsub = unsubscribe
        if previous:
            previous()
        async_dispatcher_send(manager.hass, manager.signal)
        return snapshot(rooms[key])
