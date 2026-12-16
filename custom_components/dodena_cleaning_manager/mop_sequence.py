"""Deterministic mop grouping and transactional Dreame map-order changes.

The vendor can ignore the order of the segment service when custom order is
active. Verify the complete saved-map sequence before sending a batch. Keep
an independent durable restoration record, including failed preparation.
"""
import asyncio
from copy import deepcopy
import logging

from . import completion, room_config
from .adapters.room_profiles import ProfileError

_LOGGER = logging.getLogger(__name__)
MOP_TYPES = ('a', 'b', 'c')
SWEEPING = 'sweeping'


def multiple_mops(attributes):
    enabled = attributes.get('auto_change_mop')
    capabilities = attributes.get('capabilities')
    return (enabled is True or (enabled is not False and isinstance(capabilities, (list, tuple, set, frozenset))
                                and 'auto_change_mop' in capabilities))


def room_mop_type(manager, robot, room):
    """Read the report for the assigned segment using the robot's own registry."""
    segment = room['segment']
    if room.get('cleaning_mode') == SWEEPING:
        return SWEEPING
    entity = manager.room_profiles.entity(robot, segment, 'mop_type')
    value = manager.hass.states.get(entity)
    if value is None or value.state not in MOP_TYPES:
        raise ProfileError(f'Mop assignment unavailable for segment {segment}')
    return value.state


def matches_batch(manager, robot, rooms, mop_type):
    attrs, map_id, _, _ = map_snapshot(manager, robot)
    if not multiple_mops(attrs):
        return mop_type is None
    if mop_type is None or attrs.get('has_temporary_map') is True or map_id is None:
        return False
    return all(room.get('map_id') == map_id and room_mop_type(manager, robot, room) == mop_type
               for room in rooms)


def toilet(config):
    value = config.get('toilet', False)
    if type(value) is not bool:
        raise ValueError('Toilet designation must be boolean')
    return value


def mounted_type(value):
    # Dreame's room mop encoding is C=1, B=2, A=3. Treat the current
    # map's reported mop as an ordering hint, never a room assignment.
    if isinstance(value, str) and value.lower() in MOP_TYPES:
        return value.lower()
    if type(value) is int:
        return {1: 'c', 2: 'b', 3: 'a'}.get(value)
    return None


def group_order(segments, types, toilets, mounted=None):
    """Stable grouping, prioritizing the installed mop when known."""
    groups = {}
    for segment in segments:
        groups.setdefault(types[segment], []).append(segment)
    order = list(groups)
    if mounted in groups:
        order.remove(mounted)
        order.insert(0, mounted)
    return [segment for mop in order for segment in sorted(groups[mop], key=lambda s: s in toilets)]


def full_order(original, ordered, available):
    if (completion.segment_set(ordered) is None or not set(ordered) <= available
            or completion.segment_set(original) is None
            or original and set(original) != available):
        raise ProfileError('Invalid or incomplete Dreame cleaning sequence')
    if original and [s for s in original if s in ordered] == list(ordered):
        return list(original)
    base = list(original) or sorted(available)
    # Preserve the relative order of every non-requested room.
    return list(ordered) + [segment for segment in base if segment not in ordered]


def records(state):
    return state.get('sequence_restore', {})


def validate_state(state, robots):
    if 'sequence_restore' in state and not isinstance(state['sequence_restore'], dict):
        raise ValueError('Invalid persisted sequence restoration')
    for robot, item in records(state).items():
        if (robot not in robots or not isinstance(item, dict)
                or type(item.get('map_id')) is not int or item['map_id'] <= 0
                or completion.segment_set(item.get('original')) is None
                or not completion.segment_set(item.get('desired'))
                or item['original'] and set(item['original']) != set(item['desired'])):
            raise ValueError('Invalid persisted sequence restoration')


def map_snapshot(manager, robot):
    entity = manager.hass.states.get(robot)
    attrs = getattr(entity, 'attributes', {})
    if not isinstance(attrs, dict) and not hasattr(attrs, 'get'):
        return {}, None, set(), None
    map_id = room_config.map_identity(attrs)
    _, segments = room_config.discovered_segments(attrs)
    sequence = attrs.get('cleaning_sequence')
    if not isinstance(sequence, (list, tuple)) or completion.segment_set(sequence) is None:
        sequence = None
    return attrs, map_id, set(segments), list(sequence) if sequence is not None else None


def plan(manager, robot, rooms, segments):
    if len(segments) < 2:
        return None
    attrs, map_id, available, original = map_snapshot(manager, robot)
    toilets = {room['segment'] for room in rooms if toilet(room)}
    multi = multiple_mops(attrs)
    if not multi and not toilets:
        return None
    if attrs.get('has_temporary_map') is True or type(map_id) is not int or not available or original is None:
        raise ProfileError('Mop order requires a verified selected map and complete sequence')
    if multi:
        types = {room['segment']: room_mop_type(manager, robot, room) for room in rooms}
    else:
        types = dict.fromkeys(segments, 'single')
    ordered = group_order(segments, types, toilets, mounted_type(attrs.get('current_mop_type')))
    return {'map_id': map_id, 'original': original,
            'desired': full_order(original, ordered, available), 'segments': ordered,
            'types': {str(key): value for key, value in types.items()},
            'toilets': sorted(toilets)}


def switches(sequence, types):
    return sum(types[str(a)] != types[str(b)] for a, b in zip(sequence, sequence[1:]))


async def write(manager, robot, expected, target, map_id, guard):
    """Compare before write and verify the exact sequence with bounded polling."""
    ready = getattr(manager.adapter, 'immediate_ready', manager.adapter.ready)
    if not guard() or not ready(robot):
        raise ProfileError('Cleaning sequence safety guard failed')
    _, actual_map, available, actual = map_snapshot(manager, robot)
    if (actual_map != map_id or actual != expected or not available
            or completion.segment_set(target) is None or target and set(target) != available):
        raise ProfileError('Map or cleaning sequence changed before write')
    writer = getattr(manager.adapter, 'set_cleaning_sequence', None)
    if writer is None:
        raise ProfileError('Dreame sequence action unavailable')
    async with asyncio.timeout(15):
        await writer(robot, target)
        for attempt in range(10):
            if not guard() or not ready(robot):
                raise ProfileError('Cleaning sequence safety guard failed during confirmation')
            _, actual_map, _, actual = map_snapshot(manager, robot)
            if actual_map != map_id or actual not in (expected, target):
                raise ProfileError('Cleaning sequence changed unexpectedly')
            if actual == target:
                return
            if attempt < 9:
                await asyncio.sleep(.5)
    raise ProfileError('Dreame cleaning sequence not confirmed')


async def prepare(manager, robot, rooms, segments, guard):
    proposed = plan(manager, robot, rooms, segments)
    if proposed is None:
        return segments
    if robot in records(manager.state):
        raise ProfileError('Previous cleaning sequence restoration is pending')
    state = deepcopy(manager.state)
    batch = state['active'][robot]
    ordered = proposed['segments']
    # Preserve command membership and make the recorded order identical to the
    # segment request, independent of Python dict insertion order on reload.
    by_segment = {job['segment']: key for key, job in batch['jobs'].items()}
    batch['jobs'] = {by_segment[segment]: batch['jobs'][by_segment[segment]] for segment in ordered}
    batch['mop_order'] = {key: deepcopy(proposed[key]) for key in ('segments', 'types', 'toilets')}
    batch['mop_order']['planned_switches_avoided'] = max(0, switches(segments, proposed['types']) - switches(ordered, proposed['types']))
    if proposed['original'] != proposed['desired']:
        state.setdefault('sequence_restore', {})[robot] = {key: deepcopy(proposed[key])
                    for key in ('map_id', 'original', 'desired')}
    await manager.commit(state)  # Durable before changing the external map.
    if proposed['original'] != proposed['desired']:
        await write(manager, robot, proposed['original'], proposed['desired'], proposed['map_id'], guard)
    # Re-read mop assignments and exact sequence after all external writes.
    checked = plan(manager, robot, rooms, ordered)
    if (checked is None or checked['map_id'] != proposed['map_id']
            or checked['original'] != proposed['desired'] or checked['types'] != proposed['types']
            or checked['segments'] != ordered):
        raise ProfileError('Mop assignment or cleaning sequence changed during preparation')
    return ordered


async def restore(manager, only_robot=None):
    """Restore only our own change on the same map, never overwrite user edits."""
    for robot, item in list(records(manager.state).items()):
        if only_robot is not None and robot != only_robot:
            continue
        if robot in manager.state['active'] or robot in manager.state.get('interruptions', {}):
            continue
        ready = getattr(manager.adapter, 'immediate_ready', manager.adapter.ready)
        def guard():
            try:
                manager.check_manual()
            except Exception:
                return False
            return (not manager.closing and not manager.configuration_pending
                    and manager.configuration_is_current() and ready(robot))
        if not guard():
            continue
        _, map_id, available, actual = map_snapshot(manager, robot)
        if map_id != item['map_id'] or actual is None or not available:
            continue  # Wait for the original floor to be selected again.
        original, desired = item['original'], item['desired']
        if actual == desired and original != desired:
            try:
                await write(manager, robot, desired, original, map_id, guard)
            except Exception as exc:
                _LOGGER.warning('Dreame sequence restoration pending for %s: %s', robot, type(exc).__name__)
                continue
        elif actual != original:
            _LOGGER.info('Dreame sequence changed externally; leaving user order untouched for %s', robot)
        state = deepcopy(manager.state)
        state['sequence_restore'].pop(robot, None)
        await manager.commit(state)
