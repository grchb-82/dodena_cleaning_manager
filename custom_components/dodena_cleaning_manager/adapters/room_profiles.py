"""Apply explicit room profiles using public HA entity actions only.

Dreame room entities are shared between maps. The coordinator's guard must
confirm the assigned map and robot availability before every write and start.
Optional customized-cleaning activation is explicit and verified.
No unverified fallback is attempted.
"""
import asyncio
import math
import re
from ..profiles import explicit


class ProfileError(RuntimeError):
    """Requested settings cannot be confirmed."""


class RoomSettingError(ProfileError):
    """An identifiable room-level problem that may be isolated."""


class SettingUnavailable(RoomSettingError):
    """A registered property is not currently available."""


class MissingRoomEntity(RoomSettingError):
    """No registry entry exists for this room property."""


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
                if getattr(entry, 'disabled_by', None) is not None:
                    raise RoomSettingError(f'Room entity disabled: {entry.entity_id}')
                matches.append(entry.entity_id)
        if not matches:
            raise MissingRoomEntity(f'Missing room entity: {segment}/{field}')
        if len(matches) != 1:
            raise RoomSettingError(f'Ambiguous room entity: {segment}/{field}')
        return matches[0]

    def customized_switch(self, robot):
        """Resolve the exact registry-owned global switch, never a guessed ID."""
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(self.hass)
        owner = registry.async_get(robot)
        if not owner or owner.platform != 'dreame_vacuum' or not owner.device_id:
            raise ProfileError('Robot registry identity unavailable')
        switches = []
        for entry in er.async_entries_for_device(registry, owner.device_id):
            if (entry.platform != owner.platform or entry.config_entry_id != owner.config_entry_id
                    or entry.device_id != owner.device_id or not entry.entity_id.startswith('switch.')):
                continue
            unique = str(getattr(entry, 'unique_id', ''))
            if (getattr(entry, 'translation_key', None) == 'customized_cleaning'
                    or unique.endswith('_customized_cleaning')) and '_room_' not in unique:
                if getattr(entry, 'disabled_by', None) is not None:
                    raise ProfileError('Customized cleaning switch disabled')
                switches.append(entry.entity_id)
        if len(switches) > 1:
            raise ProfileError('Ambiguous customized cleaning switch')
        return switches[0] if switches else None

    def customized(self, robot):
        """Conflicting reports fail closed."""
        state = self.hass.states.get(robot)
        if not state or state.state in ('unknown', 'unavailable'):
            return False
        attribute = state.attributes.get('customized_cleaning')
        try:
            entity = self.customized_switch(robot)
        except ProfileError:
            return False
        if entity:
            switch = self.hass.states.get(entity)
            if switch and switch.state in ('on', 'off'):
                return switch.state == 'on' and attribute is not False
        return attribute is True

    async def ensure_customized(self, robot, guard):
        """Called only when the robot policy explicitly permits activation."""
        if not guard():
            raise ProfileError('Dispatch guard failed before customized cleaning activation')
        if self.customized(robot):
            return
        entity = self.customized_switch(robot)
        switch = self.hass.states.get(entity) if entity else None
        state = self.hass.states.get(robot)
        if (not switch or switch.state != 'off' or not state
                or state.attributes.get('customized_cleaning') is True
                or not self.hass.services.has_service('switch', 'turn_on')):
            raise ProfileError('Customized cleaning cannot be safely activated')
        if not guard() or self.customized_switch(robot) != entity:
            raise ProfileError('Customized cleaning switch identity changed')
        await self.hass.services.async_call('switch', 'turn_on', {'entity_id': entity}, blocking=True)
        for attempt in range(10):
            if not guard() or self.customized_switch(robot) != entity:
                raise ProfileError('Dispatch guard failed during customized cleaning activation')
            if self.customized(robot):
                return
            if attempt < 9:
                await asyncio.sleep(0.5)
        raise ProfileError('Customized cleaning activation not confirmed')

    def current_mode(self, robot, segment):
        try:
            entity = self.entity(robot, segment, 'cleaning_mode')
        except MissingRoomEntity:
            return None
        state = self.hass.states.get(entity)
        return state.state if state else None

    def route_inapplicable(self, robot, room, entity):
        """Dreame's room route can be explicitly unavailable outside mopping.

        Only omit an optional route for a positively confirmed non-mop mode
        and the vendor's exact unavailable-options sentinel. Unknown states,
        missing/disabled entities and other parameters remain hard failures.
        """
        if room.get('_strict_route'):
            return False
        actual = self.current_mode(robot, room['segment'])
        wanted = room.get('cleaning_mode', 'inherit')
        state = self.hass.states.get(entity)
        return (actual in ('sweeping', 'sweeping_and_mopping', 'mopping_after_sweeping')
                and wanted in ('inherit', actual) and state is not None
                and state.state == 'unavailable'
                and state.attributes.get('options') in (['unavailable'], ('unavailable',)))

    def route_warnings(self, robot, rooms):
        result = []
        for room in rooms:
            value = explicit(room).get('cleaning_route')
            if value is not None:
                entity = self.entity(robot, room['segment'], 'cleaning_route')
                if self.route_inapplicable(robot, room, entity):
                    result.append({'segment': room['segment'], 'field': 'cleaning_route',
                                   'requested': value, 'reason': 'route_not_applicable'})
        return result

    def check_value(self, entity, field, value):
        state = self.hass.states.get(entity)
        if not state or state.state in ('unknown', 'unavailable'):
            raise SettingUnavailable(f'Room setting unavailable: {entity}')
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
                raise RoomSettingError(f'Invalid moisture range: {entity}') from exc
        options = state.attributes.get('options')
        if not isinstance(options, (list, tuple)) or not options or all(
                option in ('unknown', 'unavailable') for option in options):
            raise SettingUnavailable(f'Room setting options unavailable: {entity}')
        if value not in options:
            raise RoomSettingError(f'Unsupported room option: {entity}/{value}; options={options}')
        return state.state == value

    def plan(self, robot, rooms, *, allow_mode_transition=False):
        if not self.customized(robot):
            raise ProfileError('Enable Dreame customized cleaning before using room profiles')
        result = []
        for room in rooms:
            settings = explicit(room)
            # Moisture setters may reset the route. Apply routes last and
            # verify all values together after the final write.
            order = ('cleaning_mode', 'cleaning_times', 'suction_level',
                     'wetness_level', 'water_volume', 'cleaning_route', 'custom_mopping_route')
            mode = room.get('cleaning_mode', 'inherit')
            changing_mode = False
            for field in order:
                if field not in settings:
                    continue
                if mode == 'sweeping' and field in ('wetness_level', 'water_volume', 'custom_mopping_route'):
                    continue
                if mode == 'mopping' and field == 'suction_level':
                    continue
                value = settings[field]
                if field == 'cleaning_times':
                    value = f'{value}x'
                try:
                    entity = self.entity(robot, room['segment'], field)
                except MissingRoomEntity:
                    if field != 'water_volume':
                        raise
                    # Self-wash models expose this alternative three-level
                    # control instead of water_volume. It may change wetness.
                    field = 'mop_pad_humidity'
                    value = {'low': 'slightly_dry', 'medium': 'moist', 'high': 'wet'}[value]
                    entity = self.entity(robot, room['segment'], field)
                if (field == 'cleaning_route' and not changing_mode
                        and self.route_inapplicable(robot, room, entity)):
                    continue
                # Route options can change with the selected mode. Validate
                # against the new options only after that mode is confirmed.
                if field == 'cleaning_route' and allow_mode_transition and changing_mode:
                    result.append((entity, field, value, room['segment']))
                    continue
                try:
                    matches = self.check_value(entity, field, value)
                except SettingUnavailable:
                    # Dreame hides mode-dependent controls until the room mode
                    # changes. Still require a real, enabled registry target.
                    if not (allow_mode_transition and changing_mode and field in (
                            'suction_level', 'wetness_level', 'water_volume',
                            'mop_pad_humidity', 'cleaning_route', 'custom_mopping_route')):
                        raise
                    matches = False
                if field == 'cleaning_mode':
                    changing_mode = not matches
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
        plan = self.plan(robot, rooms, allow_mode_transition=True)
        by_segment = {room['segment']: room for room in rooms}
        omitted = set()
        for entity, field, value, segment in plan:
            domain, service, _ = self.action(field)
            room = by_segment[segment]
            wanted = room.get('cleaning_mode', 'inherit')
            changing_route = (field == 'cleaning_route' and wanted != 'inherit'
                              and self.current_mode(robot, segment) != wanted)
            try:
                matches = False if changing_route else self.check_value(entity, field, value)
            except SettingUnavailable:
                # Only deferred controls can reach this point.
                matches = False
            if not matches and not self.hass.services.has_service(domain, service):
                raise ProfileError(f'Missing action: {domain}.{service}')
        for entity, field, value, segment in plan:
            if not guard() or not self.customized(robot):
                raise ProfileError('Dispatch guard failed during profile preparation')
            if self.entity(robot, segment, field) != entity:
                raise ProfileError('Room entity changed during preparation')
            if field == 'cleaning_route' and self.route_inapplicable(robot, by_segment[segment], entity):
                omitted.add(entity)
                continue
            # Wait for the coordinator to expose controls unlocked by a mode
            # change. No write is allowed until range/options are confirmed.
            for attempt in range(10):
                if not guard() or not self.customized(robot):
                    raise ProfileError('Dispatch guard failed while waiting for room setting')
                if self.entity(robot, segment, field) != entity:
                    raise ProfileError('Room entity changed during preparation')
                try:
                    matches = self.check_value(entity, field, value)
                    break
                except SettingUnavailable:
                    if attempt == 9:
                        raise
                    await asyncio.sleep(0.5)
            if matches:
                continue
            domain, service, key = self.action(field)
            if not self.hass.services.has_service(domain, service):
                raise ProfileError(f'Missing action: {domain}.{service}')
            await self.hass.services.async_call(domain, service, {'entity_id': entity, key: value}, blocking=True)
            # HA updates can arrive asynchronously after the service returns.
            for _ in range(10):
                if not guard() or not self.customized(robot):
                    raise ProfileError('Dispatch guard failed while confirming settings')
                try:
                    if self.check_value(entity, field, value):
                        break
                except SettingUnavailable:
                    pass
                await asyncio.sleep(0.5)
            else:
                raise RoomSettingError(f'Room setting not confirmed: {entity}')
        expected = [item for item in plan if item[0] not in omitted]
        if not guard() or self.plan(robot, rooms) != expected or not self.confirmed(robot, rooms):
            raise ProfileError('Final profile verification failed')
        return {'warnings': self.route_warnings(robot, rooms), 'signature': expected}
