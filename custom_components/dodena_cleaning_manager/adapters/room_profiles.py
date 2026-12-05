"""Apply explicit room profiles using public HA entity actions only.

Dreame room entities are shared between maps. The coordinator's guard must
confirm the assigned map and robot availability before every write and start.
No global settings are changed and no unverified fallback is attempted.
"""
import asyncio
import math
import re
from ..profiles import explicit


class ProfileError(RuntimeError):
    """Requested settings cannot be confirmed."""


class RoomProfiles:
    def __init__(self, hass):
        self.hass = hass

    def entity(self, robot, segment, field):
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(self.hass)
        owner = registry.async_get(robot)
        if not owner or owner.platform != 'dreame_vacuum' or not owner.device_id:
            raise ProfileError('Robot registry identity unavailable')
        domain = 'number' if field == 'wetness_level' else 'select'
        pattern = re.compile(rf'(?:^|_)room_{segment}_{field}$')
        matches = []
        for entry in er.async_entries_for_device(registry, owner.device_id):
            if (entry.platform != owner.platform or entry.config_entry_id != owner.config_entry_id
                    or entry.device_id != owner.device_id or not entry.entity_id.startswith(domain + '.')):
                continue
            unique = str(getattr(entry, 'unique_id', ''))
            # The upstream segment unique ID contains the room ID and property.
            # Never infer a writable target from a user-renamable entity ID.
            if pattern.search(unique):
                matches.append(entry.entity_id)
        if len(matches) != 1:
            raise ProfileError(f'Ambiguous or missing room entity: {segment}/{field}')
        return matches[0]

    def customized(self, robot):
        state = self.hass.states.get(robot)
        return bool(state and state.attributes.get('customized_cleaning') is True)

    def check_value(self, entity, field, value):
        state = self.hass.states.get(entity)
        if not state or state.state in ('unknown', 'unavailable'):
            raise ProfileError(f'Room setting unavailable: {entity}')
        if field == 'wetness_level':
            attrs = state.attributes
            try:
                minimum, maximum, step = (float(attrs[k]) for k in ('min', 'max', 'step'))
                if (not all(math.isfinite(x) for x in (minimum, maximum, step))
                        or not minimum <= value <= maximum or step <= 0
                        or abs((value - minimum) / step - round((value - minimum) / step)) > 1e-8):
                    raise ValueError
                return float(state.state) == value
            except (KeyError, ValueError, TypeError, OverflowError) as exc:
                raise ProfileError(f'Invalid moisture range: {entity}') from exc
        options = state.attributes.get('options')
        if not isinstance(options, (list, tuple)) or value not in options:
            raise ProfileError(f'Unsupported room option: {entity}/{value}')
        return state.state == value

    def plan(self, robot, rooms):
        if not self.customized(robot):
            raise ProfileError('Enable Dreame customized cleaning before using room profiles')
        result = []
        for room in rooms:
            for field, value in explicit(room).items():
                if field == 'wetness_level' and room.get('cleaning_mode') == 'sweeping':
                    continue
                entity = self.entity(robot, room['segment'], field)
                self.check_value(entity, field, value)
                result.append((entity, field, value, room['segment']))
        if len({item[0] for item in result}) != len(result):
            raise ProfileError('Duplicate room setting entity')
        return result

    def confirmed(self, robot, rooms):
        return all(self.check_value(entity, field, value)
                   for entity, field, value, _ in self.plan(robot, rooms))

    @staticmethod
    def action(field):
        if field == 'wetness_level':
            return 'number', 'set_value', 'value'
        return 'select', 'select_option', 'option'

    async def apply(self, robot, rooms, guard):
        """Preflight every setting, then write and verify only changed values."""
        if not guard():
            raise ProfileError('Dispatch guard failed')
        plan = self.plan(robot, rooms)
        for entity, field, value, _ in plan:
            domain, service, _ = self.action(field)
            if not self.check_value(entity, field, value) and not self.hass.services.has_service(domain, service):
                raise ProfileError(f'Missing action: {domain}.{service}')
        for entity, field, value, segment in plan:
            if not guard() or not self.customized(robot):
                raise ProfileError('Dispatch guard failed during profile preparation')
            if self.entity(robot, segment, field) != entity:
                raise ProfileError('Room entity changed during preparation')
            if self.check_value(entity, field, value):
                continue
            domain, service, key = self.action(field)
            if not self.hass.services.has_service(domain, service):
                raise ProfileError(f'Missing action: {domain}.{service}')
            await self.hass.services.async_call(domain, service, {'entity_id': entity, key: value}, blocking=True)
            # HA updates can arrive asynchronously after the service returns.
            for _ in range(10):
                if not guard() or not self.customized(robot):
                    raise ProfileError('Dispatch guard failed while confirming settings')
                if self.check_value(entity, field, value):
                    break
                await asyncio.sleep(0.5)
            else:
                raise ProfileError(f'Room setting not confirmed: {entity}')
        if not guard() or not self.confirmed(robot, rooms):
            raise ProfileError('Final profile verification failed')
