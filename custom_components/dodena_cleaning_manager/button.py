from homeassistant.components.button import ButtonEntity
from .entity import ManagerEntity
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    entities = [RoomButton(m, key, kind, label) for key in m.rooms for kind, label in [('request', 'Reinigung anfordern'), ('cancel', 'Wartenden Auftrag stornieren'), ('room_clean_now', 'Raum jetzt reinigen')]]
    entities.append(CleanNowButton(m))
    entities.append(CleanAllButton(m))
    entities.extend(CleanNowButton(m, robot) for robot in m.assigned_robots())
    reconcile_robot_buttons(hass, entry, m.assigned_robots())
    if getattr(m, 'resources', None) and m.resources.robots():
        from .resource_entities import resource_buttons
        entities.extend(resource_buttons(m))
    async_add_entities(entities)


class RoomButton(ManagerEntity, ButtonEntity):
    def __init__(self, m, key, kind, name):
        super().__init__(m, key, kind, name)
        self.kind = kind
        self._attr_icon = {'request': 'mdi:clipboard-plus-outline', 'cancel': 'mdi:clipboard-remove-outline',
                           'room_clean_now': 'mdi:play-circle-outline'}[kind]

    async def async_press(self):
        if self.kind == 'request':
            await self.manager.request(self.key)
        elif self.kind == 'room_clean_now':
            await self.manager.clean_room_now(self.key)
        else:
            await self.manager.cancel(self.key)


class CleanAllButton(ManagerEntity, ButtonEntity):
    _attr_icon = 'mdi:home-floor-0'

    def __init__(self, manager):
        super().__init__(manager, None, 'clean_all_now', 'Alle Räume jetzt reinigen')

    async def async_press(self):
        await self.manager.clean_all_now()


class CleanNowButton(ManagerEntity, ButtonEntity):
    """Manual dispatch of the current queue, globally or for one robot."""

    def __init__(self, manager, robot=None):
        super().__init__(manager, None, 'clean_now', 'Jetzt reinigen')
        self.robot = robot
        self._attr_icon = 'mdi:play-circle-outline'
        if robot is not None:
            self._attr_unique_id += f'_{robot}'
            self._attr_translation_key = 'robot_clean_now'
            state = manager.hass.states.get(robot)
            self._attr_translation_placeholders = {'robot': getattr(state, 'name', robot)}

    async def async_press(self):
        await self.manager.clean_now(self.robot)


def reconcile_robot_buttons(hass, entry, robots):
    """Remove only this entry's obsolete per-robot dispatch buttons."""
    from homeassistant.helpers import entity_registry as er
    registry = er.async_get(hass)
    prefix = f'{entry.entry_id}_manager_clean_now_'
    expected = {prefix + robot for robot in robots}
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (item.config_entry_id == entry.entry_id and item.platform == DOMAIN
                and item.entity_id.startswith('button.')
                and item.unique_id.startswith(prefix + 'vacuum.')
                and item.unique_id not in expected):
            registry.async_remove(item.entity_id)
