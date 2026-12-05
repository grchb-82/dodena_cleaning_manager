"""Single-instance setup and room configuration."""
from copy import deepcopy
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector, entity_registry as er
from homeassistant.util import slugify
from .const import DOMAIN, NAME, DEFAULT_ROOMS
from .model import in_flight


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={'rooms': deepcopy(DEFAULT_ROOMS) if user_input['preset'] else {}})
        return self.async_show_form(step_id='user', data_schema=vol.Schema({vol.Required('preset', default=True): bool}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return RoomOptions()


class RoomOptions(config_entries.OptionsFlowWithReload):
    @property
    def rooms(self):
        return deepcopy(self.config_entry.options.get('rooms', self.config_entry.data['rooms']))

    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id='init', menu_options=['add', 'edit'] if self.rooms else ['add'])

    async def async_step_add(self, user_input=None):
        return await self.room_form('add', None, user_input)

    async def async_step_edit(self, user_input=None):
        if user_input is not None:
            self.key = user_input['room']
            return await self.async_step_room()
        return self.async_show_form(step_id='edit', data_schema=vol.Schema({vol.Required('room'): selector.SelectSelector(selector.SelectSelectorConfig(options=[{'value': k, 'label': v['name']} for k, v in self.rooms.items()]))}))

    async def async_step_room(self, user_input=None):
        return await self.room_form('room', self.key, user_input)

    def mapping_is_locked(self, key):
        """An active job must keep its original robot and segment."""
        if self.config_entry.state is not config_entries.ConfigEntryState.LOADED:
            return True
        return in_flight(self.config_entry.runtime_data.state, key)

    async def room_form(self, step, key, user_input):
        rooms = self.rooms
        old = rooms.get(key, {})
        errors = {}
        if user_input is not None:
            name = user_input['name'].strip()
            robot = user_input.get('vacuum') or ''
            segment = int(user_input['segment'])
            new_key = key or slugify(name)
            registry = er.async_get(self.hass)
            entity = registry.async_get(robot) if robot else None
            if not name or not new_key or new_key == 'manager' or (key is None and new_key in rooms):
                errors['name'] = 'invalid_name'
            elif bool(robot) != bool(segment):
                errors['base'] = 'mapping_pair'
            elif robot and (not entity or entity.platform != 'dreame_vacuum'):
                errors['vacuum'] = 'not_dreame'
            elif (key and (robot, segment) != (old['vacuum'], old['segment'])
                  and self.mapping_is_locked(key)):
                errors['base'] = 'active_mapping'
            elif robot and any(k != key and v['vacuum'] == robot and v['segment'] == segment for k, v in rooms.items()):
                errors['segment'] = 'duplicate_segment'
            else:
                rooms[new_key] = {'name': name, 'vacuum': robot, 'segment': segment}
                return self.async_create_entry(data={**self.config_entry.options, 'rooms': rooms})
        schema = vol.Schema({vol.Required('name', default=old.get('name', '')): str,
            vol.Optional('vacuum'): selector.EntitySelector(selector.EntitySelectorConfig(domain='vacuum')),
            vol.Required('segment', default=old.get('segment', 0)): vol.All(vol.Coerce(int), vol.Range(min=0, max=255))})
        suggested = dict(old)
        suggested.update(user_input or {})
        if not suggested.get('vacuum'):
            suggested.pop('vacuum', None)
        return self.async_show_form(step_id=step, data_schema=self.add_suggested_values_to_schema(schema, suggested), errors=errors)
