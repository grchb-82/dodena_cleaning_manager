"""Single-instance setup and room configuration."""
from copy import deepcopy
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector, entity_registry as er, area_registry as ar
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import slugify
from .const import DOMAIN, NAME
from .model import in_flight, separate_intervals
from . import room_config, capabilities, profiles, room_timing, door_access, room_tags, usage, resource_config as rc
from .adapters.room_profiles import RoomProfiles, ProfileError, MissingRoomEntity
from .optimizer import DEFAULT_POLICY, POLICY_LIMITS, integer, policy_for


def number_selector(minimum, maximum):
    """Use a serializable HA number selector; validate integers on submit."""
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX))


def profile_schema(current=None, moisture=None, known=None):
    values = profiles.profile(current or {})
    def field(key):
        return vol.Optional(key) if current is None else vol.Optional(key, default=values[key])
    def options(key, defaults):
        if not known or key not in known:
            return list(defaults)
        # Preserve existing incompatible selections so the user can reset them.
        allowed = set(known[key]) | {'inherit', values[key]}
        return [value for value in defaults if value in allowed]
    schema = {
        field('cleaning_mode'):
            selector.SelectSelector(selector.SelectSelectorConfig(options=options('cleaning_mode', profiles.MODES), translation_key='room_cleaning_mode')),
        field('cleaning_route'):
            selector.SelectSelector(selector.SelectSelectorConfig(options=options('cleaning_route', profiles.ROUTES), translation_key='room_cleaning_route')),
        field('wetness_level'): number_selector(0, 32),
        field('cleaning_times'): number_selector(0, 3),
        field('suction_level'):
            selector.SelectSelector(selector.SelectSelectorConfig(options=options('suction_level', profiles.SUCTION), translation_key='room_suction_level')),
        field('water_volume'):
            selector.SelectSelector(selector.SelectSelectorConfig(options=options('water_volume', profiles.WATER), translation_key='room_water_volume')),
        field('custom_mopping_route'):
            selector.SelectSelector(selector.SelectSelectorConfig(options=options('custom_mopping_route', profiles.MOPPING), translation_key='room_custom_mopping_route')),
    }
    # When capability is positively known, hide the redundant control only
    # if it has no configured value. Unknown or previously set values stay visible.
    hidden = {'numeric': 'water_volume', 'coarse': 'wetness_level'}.get(moisture)
    if hidden and values[hidden] == profiles.DEFAULTS[hidden]:
        schema = {key: value for key, value in schema.items()
                  if getattr(key, 'schema', key) != hidden}
    return schema


def interval_schema(current=None):
    return {vol.Optional(f'{task}_interval_hours', **({'default': value} if current is not None else {})):
            number_selector(0, 720) for task, value in separate_intervals(current or {}).items()}


def update_separate(config, values):
    changes = {key: values[key] for key in ('vacuum_interval_hours', 'mop_interval_hours') if key in values}
    normalized = separate_intervals({**config, **changes})
    for task, value in normalized.items():
        key = f'{task}_interval_hours'
        if key in config or key in changes and value:
            config[key] = value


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
            menu.extend(['edit', 'room_usage_select', 'room_timing_select', 'room_door_select', 'remove', 'alternative_room'])
        if self.robots:
            menu.extend(['batch_robot', 'resource_robot'])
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
                policies[self.robot] = {**current, **user_input}
                policies[self.robot] = policy_for(policies, self.robot)
            except ValueError:
                errors['base'] = 'invalid_policy'
            else:
                try:
                    return await self.save_options(self.rooms, batch_policies=policies)
                except HomeAssistantError:
                    errors['base'] = 'configuration_busy'
        schema = {vol.Required('enabled'): bool, vol.Required('allow_urgent'): bool,
                  vol.Optional('auto_customized', default=current['auto_customized']): bool,
                  vol.Optional('strict_route', default=current['strict_route']): bool,
                  vol.Optional('window_enabled', default=current['window_enabled']): bool,
                  vol.Optional('window_start', default=current['window_start']): str,
                  vol.Optional('window_end', default=current['window_end']): str}
        for field, bounds in POLICY_LIMITS.items():
            schema[vol.Required(field)] = number_selector(*bounds)
        return self.async_show_form(step_id='batch_policy',
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), current if user_input is None else user_input),
            errors=errors)

    async def async_step_resource_robot(self, user_input=None):
        if user_input is not None:
            if user_input['robot'] not in self.robots:
                return await self.async_step_init()
            self.resource_robot = user_input['robot']
            return await self.async_step_resource_menu()
        return self.async_show_form(step_id='resource_robot', data_schema=vol.Schema({
            vol.Required('robot'): vol.In(self.robots)}))

    async def async_step_resource_settings(self, user_input=None):
        return await self.resource_form('resource_settings', user_input, tuple(
            key for key in rc.DEFAULTS if not key.startswith('tag_')
            and key not in ('nfc_enabled', 'scanner_ids')))

    async def async_step_resource_nfc(self, user_input=None):
        return await self.resource_form('resource_nfc', user_input,
            ('nfc_enabled', 'scanner_ids', *(f'tag_{key}' for key in rc.TAG_ACTIONS)))

    async def async_step_resource_menu(self, user_input=None):
        return self.async_show_menu(step_id='resource_menu', menu_options=[
            'resource_settings', 'resource_nfc'])

    async def resource_form(self, step, user_input, fields):
        robot = self.resource_robot
        if robot not in self.robots:
            return await self.async_step_init()
        policies = deepcopy(self.config_entry.options.get('resource_policies', {}))
        current = rc.validate(policies.get(robot, {}))
        errors = {}
        if user_input is not None:
            try:
                changes = {k:v for k,v in user_input.items() if k in fields}
                if step == 'resource_nfc':
                    # Clearing an optional text input may omit it in HA's form.
                    changes.update({k:'' for k in fields if isinstance(current[k],str) and k not in changes})
                policies[robot] = rc.validate({**current, **changes})
                policies = rc.validate_all(policies)
                room_tags.validate(self.rooms, policies)
            except ValueError:
                errors['base'] = 'invalid_resource_settings'
            else:
                try:
                    return await self.save_options(self.rooms, resource_policies=policies)
                except HomeAssistantError:
                    errors['base'] = 'configuration_busy'
        schema = {}
        for field in fields:
            default = current[field]
            key = vol.Optional(field) if isinstance(default,str) else vol.Optional(field, default=default)
            if isinstance(default, bool):
                schema[key] = bool
            elif field.endswith('_capacity'):
                schema[key] = selector.NumberSelector(selector.NumberSelectorConfig(
                    min=0, max=100,
                    step=0.01, mode=selector.NumberSelectorMode.BOX))
            elif field in ('detergent_floor_channel', 'detergent_wash_channel'):
                schema[key] = vol.In(('unknown', *rc.CHANNELS, 'room') if field == 'detergent_wash_channel' else ('unknown', *rc.CHANNELS))
            elif field.endswith('warning_percent') or field == 'wash_weight':
                schema[key] = number_selector(1 if field == 'wash_weight' else 0,100)
            else:
                schema[key] = str
        return self.async_show_form(step_id=step, data_schema=self.add_suggested_values_to_schema(
            vol.Schema(schema), current if user_input is None else user_input), errors=errors)

    def moisture_control(self, room):
        if not room.get('vacuum') or type(room.get('map_id')) is not int or room.get('alternatives'):
            return None
        state = self.hass.states.get(room['vacuum'])
        if (not state or state.state in ('unknown', 'unavailable') or
                state.attributes.get('selected_map_id') != room['map_id']):
            return None
        adapter = RoomProfiles(self.hass)
        try:
            adapter.entity(room['vacuum'], room['segment'], 'wetness_level')
        except MissingRoomEntity:
            for field in ('water_volume', 'mop_pad_humidity'):
                try:
                    adapter.entity(room['vacuum'], room['segment'], field)
                except MissingRoomEntity:
                    continue
                except (ProfileError, ImportError, AttributeError):
                    return None
                else:
                    return 'coarse'
            return None
        except (ProfileError, ImportError, AttributeError):
            return None
        return 'numeric'

    def known_profile_options(self, room):
        """Read available options only for the verified active primary map.

        A native HA form cannot update fields live; route choices are therefore
        left open when the current Dreame mode does not match the saved mode.
        No state or vendor setting is changed while editing.
        """
        robot = room.get('vacuum')
        if not robot or type(room.get('map_id')) is not int or room.get('alternatives'):
            return {}
        state = self.hass.states.get(robot)
        if (not state or state.state not in ('docked', 'idle') or
                state.attributes.get('selected_map_id') != room['map_id']):
            return {}
        adapter = RoomProfiles(self.hass)
        result = {}
        try:
            mode = adapter.current_mode(robot, room['segment'])
        except (ProfileError, ImportError, AttributeError):
            return {}
        for field in ('cleaning_mode', 'suction_level', 'cleaning_route', 'custom_mopping_route'):
            try:
                entity = adapter.entity(robot, room['segment'], field)
                value = self.hass.states.get(entity)
            except MissingRoomEntity:
                # A confirmed missing registry target cannot be written in
                # any mode. Preserve the existing value for explicit repair.
                result[field] = []
                continue
            except (ProfileError, ImportError, AttributeError):
                continue
            if field != 'cleaning_mode' and room.get('cleaning_mode', 'inherit') not in ('inherit', mode):
                continue
            if not value:
                continue
            options = value.attributes.get('options')
            if (value.state not in ('unknown', 'unavailable') and isinstance(options, (list, tuple))
                    and any(option not in ('unknown', 'unavailable') for option in options)):
                result[field] = options
            elif (field == 'cleaning_route' and mode in ('sweeping', 'sweeping_and_mopping', 'mopping_after_sweeping')
                  and value.state == 'unavailable' and options in (['unavailable'], ('unavailable',))):
                result[field] = []
        return result

    def current_interval(self, key):
        """Read the same persistent value used by the room Number entity."""
        runtime = getattr(self.config_entry, 'runtime_data', None)
        return getattr(runtime, 'state', {}).get('rooms', {}).get(key, {}).get('interval', 0)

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
                        room_config.stage_interval(rooms[key], user_input.get('interval_hours', 0), 0)
                        return await self.save_options(rooms)
                    except ValueError:
                        errors['base'] = 'invalid_number'
                    except HomeAssistantError:
                        errors['base'] = 'configuration_busy'
        return self.async_show_form(step_id='import_area', errors=errors, data_schema=vol.Schema({
            vol.Required('area_id'): selector.AreaSelector(),
            vol.Optional('interval_hours', default=0): number_selector(0, 720)}))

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

    async def async_step_room_door_select(self, user_input=None):
        if user_input is not None:
            if user_input['room'] not in self.rooms:
                return await self.async_step_init()
            self.door_key = user_input['room']
            return await self.async_step_room_door()
        return self.async_show_form(step_id='room_door_select', data_schema=vol.Schema({
            vol.Required('room'): self.room_selector()}))

    async def async_step_room_door(self, user_input=None):
        rooms = self.rooms
        if self.door_key not in rooms:
            return await self.async_step_init()
        room = rooms[self.door_key]
        errors = {}
        try:
            current = list(door_access.sensors(room))
        except ValueError:
            # Allow deliberate repair of invalid persisted configuration.
            current = []
            errors[door_access.FIELD] = 'invalid_door_sensors'
        if user_input is not None:
            try:
                values = door_access.sensors({door_access.FIELD: user_input[door_access.FIELD]})
            except (ValueError, KeyError):
                errors[door_access.FIELD] = 'invalid_door_sensors'
            else:
                if values:
                    room[door_access.FIELD] = list(values)
                else:
                    room.pop(door_access.FIELD, None)
                try:
                    return await self.save_options(rooms)
                except HomeAssistantError:
                    errors['base'] = 'configuration_busy'
        return self.async_show_form(step_id='room_door', errors=errors,
            data_schema=vol.Schema({vol.Required(door_access.FIELD, default=current):
                selector.EntitySelector(selector.EntitySelectorConfig(
                    domain='binary_sensor', multiple=True))}))

    async def async_step_room_usage_select(self, user_input=None):
        if user_input is not None:
            if user_input['room'] not in self.rooms:
                return await self.async_step_init()
            self.usage_key = user_input['room']
            return await self.async_step_room_usage()
        return self.async_show_form(step_id='room_usage_select', data_schema=vol.Schema({
            vol.Required('room'): self.room_selector()}))

    async def async_step_room_usage(self, user_input=None):
        rooms = self.rooms
        key = self.usage_key
        if key not in rooms:
            return await self.async_step_init()
        room = rooms[key]
        current = usage.settings(room)
        errors = {}
        live = self.current_interval(key)
        separate = any(separate_intervals(room).values())
        if user_input is None:
            self._usage_interval_snapshot = live
        if user_input is not None:
            try:
                values = usage.validate(user_input)
                registry = er.async_get(self.hass)
                for entity in usage.sources(values):
                    entry = registry.async_get(entity)
                    sensor = self.hass.states.get(entity)
                    device_class = getattr(sensor, 'attributes', {}).get('device_class')
                    if (entry is None and sensor is None
                            or getattr(entry, 'platform', None) == DOMAIN
                            or device_class not in (None, 'motion', 'occupancy', 'presence')):
                        raise ValueError('Not a motion or presence sensor')
                if not separate:
                    interval = integer(user_input['interval_hours'], 0, 720)
                    snapshot = getattr(self, '_usage_interval_snapshot', live)
                    if interval == snapshot:
                        interval = live
                    elif live != snapshot and interval != live:
                        errors['interval_hours'] = 'interval_conflict'
                        self._usage_interval_snapshot = live
                    room_config.stage_interval(room, interval, live)
            except (ValueError, KeyError):
                errors['base'] = 'invalid_usage'
            if not errors:
                for field, value in values.items():
                    if value == usage.DEFAULTS[field]:
                        room.pop(field, None)
                    else:
                        room[field] = value
                try:
                    return await self.save_options(rooms)
                except HomeAssistantError:
                    errors['base'] = 'configuration_busy'
        schema = {
            vol.Required(field, default=current[field]): selector.EntitySelector(
                selector.EntitySelectorConfig(domain='binary_sensor', multiple=True))
            for field in (usage.PIR, usage.RADAR)
        }
        schema[vol.Required(usage.SESSION_LIMIT, default=current[usage.SESSION_LIMIT])] = number_selector(1, 100000)
        schema[vol.Required(usage.MINUTE_LIMIT, default=current[usage.MINUTE_LIMIT])] = number_selector(1, 43200)
        if not separate:
            schema[vol.Required('interval_hours', default=live)] = number_selector(0, 720)
        suggested = dict(user_input or {})
        if 'interval_hours' in errors:
            suggested['interval_hours'] = live
        return self.async_show_form(step_id='room_usage', errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), suggested))

    async def async_step_room_timing_select(self, user_input=None):
        if user_input is not None:
            if user_input['room'] not in self.rooms:
                return await self.async_step_init()
            self.timing_key = user_input['room']
            return await self.async_step_room_timing()
        return self.async_show_form(step_id='room_timing_select', data_schema=vol.Schema({
            vol.Required('room'): self.room_selector()}))

    async def async_step_room_timing(self, user_input=None):
        rooms = self.rooms
        if self.timing_key not in rooms:
            return await self.async_step_init()
        room = rooms[self.timing_key]
        current = room_timing.validate(room)
        errors = {}
        if user_input is not None:
            try:
                room.update(room_timing.validate({**current, **user_input}))
            except ValueError:
                errors['base'] = 'invalid_room_timing'
            else:
                try:
                    return await self.save_options(rooms)
                except HomeAssistantError:
                    errors['base'] = 'configuration_busy'
        # Native multiline text selector supports multiple daily/weekday ranges.
        schema = {
            vol.Required('room_window_enabled', default=current['room_window_enabled']): bool,
            vol.Required('room_windows', default=current['room_windows']):
                selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
            vol.Required('room_manual_override', default=current['room_manual_override']): bool,
            vol.Required('retry_minutes', default=current['retry_minutes']): number_selector(0, 10080),
            vol.Required('failure_threshold', default=current['failure_threshold']): number_selector(0, 100),
        }
        return self.async_show_form(step_id='room_timing', errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), user_input or current))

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
                        if self.robot_maps(robot):
                            self.discovery_robot = robot
                            self.discovery_draft = None
                            self.discovery_fallback = (self.key, deepcopy(self.rooms[self.key]), segment)
                            return await self.async_step_discover_map()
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

    def robot_maps(self, robot):
        """Use all saved maps where available; selected-map fallback for old devices."""
        entity = er.async_get(self.hass).async_get(robot)
        state = self.hass.states.get(robot)
        if (not entity or entity.platform != 'dreame_vacuum' or not robot.startswith('vacuum.')
                or state is None or state.state in ('unknown', 'unavailable')):
            return {}
        catalog = capabilities.map_catalog(state.attributes)
        if catalog or state.attributes.get('maps'):
            return catalog
        name, segments = room_config.discovered_segments(state.attributes)
        if not segments:
            return {}
        map_id = room_config.map_identity(state.attributes)
        return {map_id: {'name': name, 'segments': {k: {'name': v} for k, v in segments.items()}}}

    async def async_step_discover(self, user_input=None):
        errors = {}
        if user_input is not None:
            robot = user_input['vacuum']
            if self.robot_maps(robot):
                self.discovery_robot = robot
                self.discovery_draft = None
                self.discovery_fallback = None
                return await self.async_step_discover_map()
            errors['base'] = 'no_segments'
        return self.async_show_form(step_id='discover', errors=errors, data_schema=vol.Schema({
            vol.Required('vacuum'): selector.EntitySelector(selector.EntitySelectorConfig(domain='vacuum'))}))

    async def async_step_discover_map(self, user_input=None):
        robot = self.discovery_robot
        maps = self.robot_maps(robot)
        if not maps:
            return self.async_abort(reason='maps_unavailable')
        choices = {str(k): k for k in maps}
        if user_input is not None and user_input['map'] in choices:
            self.discovery_map_id = choices[user_input['map']]
            self.discovery_map = deepcopy(maps[self.discovery_map_id])
            return await self.async_step_discover_room()
        selected = room_config.map_identity(self.hass.states.get(robot).attributes)
        if self.discovery_draft:
            selected = self.discovery_draft[1].get('map_id', selected)
        elif self.discovery_fallback:
            previous = next((item for item in self.discovery_fallback[1].get('alternatives', [])
                             if item['vacuum'] == robot), {})
            selected = previous.get('map_id', selected)
        schema = vol.Schema({vol.Required('map'): selector.SelectSelector(selector.SelectSelectorConfig(
            options=[{'value': str(k), 'label': v['name']} for k, v in maps.items()]))})
        return self.async_show_form(step_id='discover_map', data_schema=self.add_suggested_values_to_schema(
            schema, {'map': str(selected)} if selected in maps else {}))

    async def async_step_discover_room(self, user_input=None):
        robot, map_id, selected = self.discovery_robot, self.discovery_map_id, self.discovery_map
        map_name, segments = selected['name'], selected['segments']
        errors = {}
        if user_input is not None:
            segment = int(user_input['segment']) if user_input['segment'] in {str(k) for k in segments} else 0
            if not segment or self.robot_maps(robot).get(map_id) != selected:
                return await self.async_step_discover_map()
            rooms = self.rooms
            if self.discovery_fallback:
                key, original, _ = self.discovery_fallback
                if rooms.get(key) != original:
                    return self.async_abort(reason='configuration_changed')
                item = {'vacuum': robot, 'segment': segment, 'map_name': map_name}
                if map_id is not None:
                    item['map_id'] = map_id
                alternatives = rooms[key].setdefault('alternatives', [])
                index = next((i for i, current in enumerate(alternatives)
                              if current['vacuum'] == robot), None)
                if index is None:
                    alternatives.append(item)
                else:
                    alternatives[index] = item
                if room_config.conflicts(rooms):
                    errors['base'] = 'duplicate_segment'
                else:
                    try:
                        return await self.save_options(rooms)
                    except HomeAssistantError:
                        errors['base'] = 'configuration_busy'
            elif self.discovery_draft:
                existing, draft, original = self.discovery_draft
                if existing and rooms.get(existing) != original:
                    return self.async_abort(reason='configuration_changed')
                old = dict(draft)
                name = old['name']
            else:
                existing = user_input.get('room')
                old = rooms.get(existing, {})
                name = user_input.get('name', '').strip() or old.get('name') or segments[segment]['name']
            if not self.discovery_fallback:
                key = existing or slugify(name)
                if not key or key == 'manager' or (existing and existing not in rooms) or (not existing and key in rooms):
                    errors['name' if not self.discovery_draft else 'base'] = 'invalid_name'
                else:
                    rooms[key] = {**old, 'name': name, 'vacuum': robot, 'segment': segment, 'map_name': map_name}
                    rooms[key].pop('map_id', None)
                    if map_id is not None:
                        rooms[key]['map_id'] = map_id
                    if not self.discovery_draft and 'interval_hours' in user_input:
                        try:
                            room_config.stage_interval(rooms[key], user_input['interval_hours'],
                                                       self.current_interval(existing))
                        except ValueError:
                            errors['interval_hours'] = 'invalid_number'
                    if not self.discovery_draft:
                        try:
                            profiles.update(rooms[key], user_input)
                            if 'toilet' in user_input:
                                rooms[key]['toilet'] = user_input['toilet']
                        except ValueError:
                            errors['base'] = 'invalid_profile'
                        else:
                            try:
                                update_separate(rooms[key], user_input)
                            except ValueError:
                                errors['base'] = 'invalid_schedule'
                    if (any(item['vacuum'] == robot for item in rooms[key].get('alternatives', []))
                            or room_config.conflicts(rooms)):
                        errors['base'] = 'duplicate_segment'
                    elif not errors:
                        try:
                            return await self.save_options(rooms)
                        except HomeAssistantError:
                            errors['base'] = 'configuration_busy'
        schema = {vol.Required('segment'): selector.SelectSelector(selector.SelectSelectorConfig(options=[
            {'value': str(k), 'label': f"{v['name']} ({k})"} for k, v in segments.items()]))}
        suggested = {}
        if self.discovery_draft:
            draft = self.discovery_draft[1]
            matches = [k for k, v in segments.items() if v['name'].casefold() == draft['name'].casefold()]
            if len(matches) == 1:
                suggested['segment'] = str(matches[0])
            elif draft.get('segment') in segments and draft.get('map_id') == map_id:
                suggested['segment'] = str(draft['segment'])
        elif self.discovery_fallback:
            previous_segment = self.discovery_fallback[2]
            if previous_segment in segments:
                suggested['segment'] = str(previous_segment)
        else:
            schema[vol.Optional('name')] = str
            schema[vol.Optional('interval_hours')] = number_selector(0, 720)
            schema[vol.Optional('toilet', default=False)] = bool
            schema.update(profile_schema())
            schema.update(interval_schema())
            if user_input is not None:
                suggested.update({k: user_input[k] for k in (*profiles.DEFAULTS, 'vacuum_interval_hours', 'mop_interval_hours') if k in user_input})
            if user_input is not None and 'interval_hours' in user_input:
                suggested['interval_hours'] = user_input['interval_hours']
            if self.rooms:
                schema[vol.Optional('room')] = self.room_selector()
        return self.async_show_form(step_id='discover_room', errors=errors,
            description_placeholders={'map': map_name}, data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), suggested))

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
        live_interval = self.current_interval(key)
        snapshot = getattr(self, '_interval_snapshot', (key, live_interval))
        if snapshot[0] != key or user_input is None:
            snapshot = (key, live_interval)
        self._interval_snapshot = snapshot
        areas = ar.async_get(self.hass)
        if user_input is not None:
            name = user_input['name'].strip()
            robot = user_input.get('vacuum') or ''
            try:
                segment = integer(user_input['segment'], 0, 255)
                area = integer(user_input['area'], 0, 10000)
                max_wait = integer(user_input['max_wait_hours'], 0, 720)
                interval = integer(user_input.get('interval_hours', live_interval), 0, 720)
            except ValueError:
                errors['base'] = 'invalid_number'
                segment = 0
            else:
                if interval == snapshot[1]:
                    interval = live_interval  # unchanged form field: retain newer live value
                elif live_interval != snapshot[1] and interval != live_interval:
                    errors['interval_hours'] = 'interval_conflict'
                    self._interval_snapshot = (key, live_interval)
            try:
                candidate = {**old, **{k: user_input[k] for k in profiles.DEFAULTS if k in user_input}}
                profiles.profile(candidate)
                if user_input.get('detergent_channel', old.get('detergent_channel', 'inherit')) not in ('inherit', 'unknown', *rc.CHANNELS):
                    raise ValueError('Invalid room detergent channel')
                if (robot, segment) == (old.get('vacuum'), old.get('segment')):
                    known = self.known_profile_options(candidate)
                    for field, offered in known.items():
                        value = candidate.get(field, profiles.DEFAULTS[field])
                        if (value != profiles.DEFAULTS[field]
                                and value != old.get(field, profiles.DEFAULTS[field])
                                and value not in offered):
                            raise ValueError(f'Unsupported room option: {field}')
            except ValueError:
                errors['base'] = 'invalid_profile'
            else:
                try:
                    update_separate(candidate, user_input)
                except ValueError:
                    errors['base'] = 'invalid_schedule'
            new_key = key or slugify(name)
            registry = er.async_get(self.hass)
            entity = registry.async_get(robot) if robot else None
            if errors:
                pass
            elif not name or not new_key or new_key == 'manager' or (key is None and new_key in rooms):
                errors['name'] = 'invalid_name'
            elif (not robot and segment) or (robot and not segment and not self.robot_maps(robot)):
                errors['base'] = 'mapping_pair'
            elif robot and (not robot.startswith('vacuum.') or not entity
                            or entity.platform != 'dreame_vacuum'):
                errors['vacuum'] = 'not_dreame'
            elif (key and (robot, segment) != (old['vacuum'], old['segment'])
                  and self.mapping_is_locked(key)):
                errors['base'] = 'active_mapping'
            else:
                new = {**old, 'name': name, 'vacuum': robot, 'segment': segment,
                       'area': area, 'max_wait_hours': max_wait}
                room_config.stage_interval(new, interval, live_interval)
                profiles.update(new, user_input)
                update_separate(new, user_input)
                if 'toilet' in user_input:
                    new['toilet'] = user_input['toilet']
                if 'detergent_channel' in user_input:
                    new['detergent_channel'] = user_input['detergent_channel']
                area_id = user_input.get('area_id') or ''
                if area_id and not areas.async_get_area(area_id):
                    errors['area_id'] = 'invalid_area'
                else:
                    if area_id or 'area_id' in old:
                        new['area_id'] = area_id
                    changed = (robot, segment) != (old.get('vacuum'), old.get('segment'))
                    if changed:
                        new.pop('map_name', None)
                        new.pop('map_id', None)
                    if not robot:
                        new['alternatives'] = []
                    elif any(item['vacuum'] == robot for item in new.get('alternatives', [])):
                        errors['base'] = 'duplicate_segment'
                    if not errors and robot and self.robot_maps(robot) and (changed or 'map_id' not in new):
                        self.discovery_robot = robot
                        self.discovery_draft = (key, new, deepcopy(old))
                        self.discovery_fallback = None
                        return await self.async_step_discover_map()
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
            vol.Required('interval_hours', default=self.current_interval(key)): number_selector(0, 720),
            vol.Required('area', default=old.get('area', 0)): number_selector(0, 10000),
            vol.Required('max_wait_hours', default=old.get('max_wait_hours', 0)): number_selector(0, 720),
            vol.Optional('toilet', default=old.get('toilet', False)): bool,
            vol.Optional('detergent_channel', default=old.get('detergent_channel', 'inherit')): vol.In(('inherit', 'unknown', *rc.CHANNELS)),
            **profile_schema(old, self.moisture_control(old), self.known_profile_options(old)), **interval_schema(old)})
        suggested = {'area': 0, 'max_wait_hours': 0, **old, **profiles.profile(old), 'interval_hours': self.current_interval(key)}
        suggested.update({f'{task}_interval_hours': value for task, value in separate_intervals(old).items()})
        suggested.update(user_input or {})
        if 'interval_hours' in errors:
            suggested['interval_hours'] = live_interval
        if not suggested.get('area_id'):
            suggested.pop('area_id', None)
        if not suggested.get('vacuum'):
            suggested.pop('vacuum', None)
        return self.async_show_form(step_id=step, data_schema=self.add_suggested_values_to_schema(schema, suggested), errors=errors)
