"""Single-instance setup and room configuration."""
from copy import deepcopy
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector, entity_registry as er, area_registry as ar
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import slugify
from .const import DOMAIN, NAME
from .model import in_flight
from . import room_config
from .optimizer import DEFAULT_POLICY, POLICY_LIMITS, integer, policy_for


def number_selector(minimum, maximum):
    """Use a serializable HA number selector; validate integers on submit."""
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX))


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={'rooms': {}})
        return self.async_show_form(step_id='user', data_schema=vol.Schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return RoomOptions()


class RoomOptions(config_entries.OptionsFlowWithReload):
    @property
    def rooms(self):
        return deepcopy(self.config_entry.options.get('rooms', self.config_entry.data['rooms']))

    async def async_step_init(self, user_input=None):
        menu = ['add', 'import_area', 'discover']
        if self.rooms:
            menu.extend(['edit', 'remove', 'alternative_room'])
        if self.robots:
            menu.append('batch_robot')
        return self.async_show_menu(step_id='init', menu_options=menu)

    @property
    def robots(self):
        return sorted({item['vacuum'] for room in self.rooms.values()
                       for item in room_config.mappings(room)})

    async def async_step_batch_robot(self, user_input=None):
        if user_input is not None:
            if user_input['robot'] not in self.robots:
                return await self.async_step_init()
            self.robot = user_input['robot']
            return await self.async_step_batch_policy()
        return self.async_show_form(step_id='batch_robot', data_schema=vol.Schema({
            vol.Required('robot'): vol.In(self.robots),
        }))

    async def async_step_batch_policy(self, user_input=None):
        if self.robot not in self.robots:
            return await self.async_step_init()
        policies = deepcopy(self.config_entry.options.get('batch_policies', {}))
        current = {**DEFAULT_POLICY, **policies.get(self.robot, {})}
        errors = {}
        if user_input is not None:
            try:
                policies[self.robot] = user_input
                policies[self.robot] = policy_for(policies, self.robot)
            except ValueError:
                errors['base'] = 'invalid_policy'
            else:
                try:
                    return await self.save_options(self.rooms, batch_policies=policies)
                except HomeAssistantError:
                    errors['base'] = 'configuration_busy'
        schema = {vol.Required('enabled'): bool, vol.Required('allow_urgent'): bool}
        for field, bounds in POLICY_LIMITS.items():
            schema[vol.Required(field)] = number_selector(*bounds)
        return self.async_show_form(step_id='batch_policy',
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), current if user_input is None else user_input),
            errors=errors)

    async def async_step_import_area(self, user_input=None):
        """Create an unassigned logical room using an existing HA area."""
        errors = {}
        if user_input is not None:
            area = ar.async_get(self.hass).async_get_area(user_input['area_id'])
            rooms = self.rooms
            if area is None:
                errors['area_id'] = 'invalid_area'
            else:
                key = slugify(area.name)
                if (not key or key == 'manager' or key in rooms
                        or any(room.get('area_id') == area.id for room in rooms.values())):
                    errors['base'] = 'invalid_name'
                else:
                    rooms[key] = {'name': area.name, 'area_id': area.id, 'vacuum': '', 'segment': 0}
                    try:
                        return await self.save_options(rooms)
                    except HomeAssistantError:
                        errors['base'] = 'configuration_busy'
        return self.async_show_form(step_id='import_area', errors=errors, data_schema=vol.Schema({
            vol.Required('area_id'): selector.AreaSelector()}))

    async def async_step_add(self, user_input=None):
        return await self.room_form('add', None, user_input)

    async def async_step_edit(self, user_input=None):
        if user_input is not None:
            self.key = user_input['room']
            if self.key not in self.rooms:
                return await self.async_step_init()
            return await self.async_step_room()
        return self.async_show_form(step_id='edit', data_schema=vol.Schema({vol.Required('room'): selector.SelectSelector(selector.SelectSelectorConfig(options=[{'value': k, 'label': v['name']} for k, v in self.rooms.items()]))}))

    async def async_step_room(self, user_input=None):
        return await self.room_form('room', self.key, user_input)

    async def save_options(self, rooms, **extra):
        if self.config_entry.state is not config_entries.ConfigEntryState.LOADED:
            raise HomeAssistantError('Integration must be loaded')
        options = {**self.config_entry.options, 'rooms': rooms, **extra}
        if options != self.config_entry.options:
            await self.config_entry.runtime_data.prepare_configuration(rooms)
        return self.async_create_entry(data=options)

    def room_selector(self):
        return selector.SelectSelector(selector.SelectSelectorConfig(options=[
            {'value': k, 'label': v['name']} for k, v in self.rooms.items()]))

    async def async_step_remove(self, user_input=None):
        errors = {}
        if user_input is not None:
            rooms = self.rooms
            key = user_input['room']
            if not user_input['confirm'] or key not in rooms:
                errors['base'] = 'confirm_remove'
            else:
                del rooms[key]
                try:
                    return await self.save_options(rooms)
                except HomeAssistantError:
                    errors['base'] = 'remove_blocked'
        if not self.rooms:
            return await self.async_step_init()
        return self.async_show_form(step_id='remove', errors=errors, data_schema=vol.Schema({
            vol.Required('room'): self.room_selector(), vol.Required('confirm', default=False): bool}))

    async def async_step_alternative_room(self, user_input=None):
        if user_input is not None:
            self.key = user_input['room']
            return await self.async_step_alternative()
        return self.async_show_form(step_id='alternative_room', data_schema=vol.Schema({
            vol.Required('room'): self.room_selector()}))

    async def async_step_alternative(self, user_input=None):
        rooms = self.rooms
        if self.key not in rooms or not rooms[self.key]['vacuum']:
            return self.async_abort(reason='primary_required')
        room = rooms[self.key]
        errors = {}
        if user_input is not None:
            robot = user_input['vacuum']
            try:
                segment = integer(user_input['segment'], 0, 255)
            except ValueError:
                errors['base'] = 'invalid_number'
            else:
                entity = er.async_get(self.hass).async_get(robot)
                existing = any(item['vacuum'] == robot for item in room.get('alternatives', []))
                if (not robot.startswith('vacuum.') or (not existing or segment != 0)
                        and (not entity or entity.platform != 'dreame_vacuum')):
                    errors['vacuum'] = 'not_dreame'
                elif robot == room['vacuum']:
                    errors['base'] = 'duplicate_segment'
                else:
                    alternatives = room.setdefault('alternatives', [])
                    # Replace in place, preserving configured preference order.
                    index = next((i for i, item in enumerate(alternatives) if item['vacuum'] == robot), None)
                    if segment == 0:
                        if index is not None:
                            alternatives.pop(index)
                    else:
                        item = {'vacuum': robot, 'segment': segment}
                        state = self.hass.states.get(robot)
                        if state and state.state not in ('unknown', 'unavailable'):
                            map_name, segments = room_config.discovered_segments(state.attributes)
                            if map_name:
                                if segment not in segments:
                                    errors['segment'] = 'no_segments'
                                else:
                                    item['map_name'] = map_name
                                    map_id = room_config.map_identity(state.attributes)
                                    if map_id is not None:
                                        item['map_id'] = map_id
                        if index is None:
                            alternatives.append(item)
                        else:
                            alternatives[index] = item
                    if room_config.conflicts(rooms):
                        errors['base'] = 'duplicate_segment'
                    elif not errors:
                        try:
                            return await self.save_options(rooms)
                        except HomeAssistantError:
                            errors['base'] = 'configuration_busy'
        # Include existing mappings even when a physical robot has been removed.
        existing = {item['vacuum']: item['segment'] for item in self.rooms[self.key].get('alternatives', [])}
        registry = er.async_get(self.hass)
        candidates = set(existing) | {robot for robot in self.hass.states.async_entity_ids('vacuum')
            if (entity := registry.async_get(robot)) and entity.platform == 'dreame_vacuum'}
        candidates.discard(self.rooms[self.key]['vacuum'])
        if not candidates:
            return self.async_abort(reason='no_alternatives')
        return self.async_show_form(step_id='alternative', errors=errors, data_schema=vol.Schema({
            vol.Required('vacuum'): selector.SelectSelector(selector.SelectSelectorConfig(options=[
                {'value': robot, 'label': f'{robot} (#{existing[robot]})' if robot in existing else robot}
                for robot in sorted(candidates)])),
            vol.Required('segment'): number_selector(0, 255)}))

    async def async_step_discover(self, user_input=None):
        errors = {}
        if user_input is not None:
            robot = user_input['vacuum']
            entity = er.async_get(self.hass).async_get(robot)
            state = self.hass.states.get(robot)
            if not entity or entity.platform != 'dreame_vacuum' or not robot.startswith('vacuum.'):
                errors['vacuum'] = 'not_dreame'
            elif state is None or state.state in ('unknown', 'unavailable'):
                errors['base'] = 'no_segments'
            else:
                name, segments = room_config.discovered_segments(state.attributes)
                if segments:
                    self.discovery = (robot, name, segments, room_config.map_identity(state.attributes))
                    return await self.async_step_discover_room()
                errors['base'] = 'no_segments'
        return self.async_show_form(step_id='discover', errors=errors, data_schema=vol.Schema({
            vol.Required('vacuum'): selector.EntitySelector(selector.EntitySelectorConfig(domain='vacuum'))}))

    async def async_step_discover_room(self, user_input=None):
        robot, map_name, segments, map_id = self.discovery
        errors = {}
        if user_input is not None:
            segment = int(user_input['segment']) if user_input['segment'] in {str(k) for k in segments} else 0
            state = self.hass.states.get(robot)
            current_map, current_segments = room_config.discovered_segments(state.attributes) if state and state.state not in ('unknown', 'unavailable') else (None, {})
            if (not segment or current_map != map_name or current_segments != segments
                    or room_config.map_identity(state.attributes) != map_id):
                return await self.async_step_discover()
            rooms = self.rooms
            existing = user_input.get('room')
            old = rooms.get(existing, {})
            name = user_input.get('name', '').strip() or old.get('name') or segments[segment]
            key = existing or slugify(name)
            if not key or key == 'manager' or (existing and existing not in rooms) or (not existing and key in rooms):
                errors['name'] = 'invalid_name'
            else:
                rooms[key] = {**old, 'name': name, 'vacuum': robot, 'segment': segment, 'map_name': map_name}
                rooms[key].pop('map_id', None)
                if map_id is not None:
                    rooms[key]['map_id'] = map_id
                if (any(item['vacuum'] == robot for item in rooms[key].get('alternatives', []))
                        or room_config.conflicts(rooms)):
                    errors['base'] = 'duplicate_segment'
                else:
                    try:
                        return await self.save_options(rooms)
                    except HomeAssistantError:
                        errors['base'] = 'configuration_busy'
        schema = {vol.Required('segment'): selector.SelectSelector(selector.SelectSelectorConfig(options=[
            {'value': str(k), 'label': f'{v} ({k})'} for k, v in segments.items()])), vol.Optional('name'): str}
        if self.rooms:
            schema[vol.Optional('room')] = self.room_selector()
        return self.async_show_form(step_id='discover_room', errors=errors, description_placeholders={'map': map_name}, data_schema=vol.Schema(schema))

    def mapping_is_locked(self, key):
        """An active job must keep its original robot and segment."""
        if self.config_entry.state is not config_entries.ConfigEntryState.LOADED:
            return True
        return in_flight(self.config_entry.runtime_data.state, key)

    async def room_form(self, step, key, user_input):
        rooms = self.rooms
        if key is not None and key not in rooms:
            return await self.async_step_init()
        old = rooms.get(key, {})
        errors = {}
        areas = ar.async_get(self.hass)
        if user_input is not None:
            name = user_input['name'].strip()
            robot = user_input.get('vacuum') or ''
            try:
                segment = integer(user_input['segment'], 0, 255)
                area = integer(user_input['area'], 0, 10000)
                max_wait = integer(user_input['max_wait_hours'], 0, 720)
            except ValueError:
                errors['base'] = 'invalid_number'
                segment = 0
            new_key = key or slugify(name)
            registry = er.async_get(self.hass)
            entity = registry.async_get(robot) if robot else None
            if errors:
                pass
            elif not name or not new_key or new_key == 'manager' or (key is None and new_key in rooms):
                errors['name'] = 'invalid_name'
            elif bool(robot) != bool(segment):
                errors['base'] = 'mapping_pair'
            elif robot and (not robot.startswith('vacuum.') or not entity
                            or entity.platform != 'dreame_vacuum'):
                errors['vacuum'] = 'not_dreame'
            elif (key and (robot, segment) != (old['vacuum'], old['segment'])
                  and self.mapping_is_locked(key)):
                errors['base'] = 'active_mapping'
            elif robot and any(k != key and v['vacuum'] == robot and v['segment'] == segment for k, v in rooms.items()):
                errors['segment'] = 'duplicate_segment'
            else:
                new = {**old, 'name': name, 'vacuum': robot, 'segment': segment,
                       'area': area, 'max_wait_hours': max_wait}
                area_id = user_input.get('area_id') or ''
                if area_id and not areas.async_get_area(area_id):
                    errors['area_id'] = 'invalid_area'
                else:
                    if area_id or 'area_id' in old:
                        new['area_id'] = area_id
                    if (robot, segment) != (old.get('vacuum'), old.get('segment')):
                        new.pop('map_name', None)
                        new.pop('map_id', None)
                    if not robot:
                        new['alternatives'] = []
                    elif any(item['vacuum'] == robot for item in new.get('alternatives', [])):
                        errors['base'] = 'duplicate_segment'
                    rooms[new_key] = new
                    if room_config.conflicts(rooms):
                        errors['base'] = 'duplicate_segment'
                    if not errors:
                        try:
                            return await self.save_options(rooms)
                        except HomeAssistantError:
                            errors['base'] = 'configuration_busy'
        schema = vol.Schema({vol.Required('name', default=old.get('name', '')): str,
            vol.Optional('area_id'): selector.AreaSelector(),
            vol.Optional('vacuum'): selector.EntitySelector(selector.EntitySelectorConfig(domain='vacuum')),
            vol.Required('segment', default=old.get('segment', 0)): number_selector(0, 255),
            vol.Required('area', default=old.get('area', 0)): number_selector(0, 10000),
            vol.Required('max_wait_hours', default=old.get('max_wait_hours', 0)): number_selector(0, 720)})
        suggested = {'area': 0, 'max_wait_hours': 0, **old}
        suggested.update(user_input or {})
        if not suggested.get('area_id'):
            suggested.pop('area_id', None)
        if not suggested.get('vacuum'):
            suggested.pop('vacuum', None)
        return self.async_show_form(step_id=step, data_schema=self.add_suggested_values_to_schema(schema, suggested), errors=errors)
