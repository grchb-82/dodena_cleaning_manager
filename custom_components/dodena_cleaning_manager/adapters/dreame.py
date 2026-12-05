"""Dreame segment cleaning through the existing integration."""
from homeassistant.helpers import entity_registry as er


class DreameAdapter:
    def __init__(self, hass):
        self.hass = hass

    def ready(self, robot):
        state = self.hass.states.get(robot)
        entry = er.async_get(self.hass).async_get(robot)
        return bool(entry and entry.platform == 'dreame_vacuum' and state and state.state in ('docked', 'idle') and self.hass.services.has_service('dreame_vacuum', 'vacuum_clean_segment'))

    async def send(self, robot, segments):
        await self.hass.services.async_call('dreame_vacuum', 'vacuum_clean_segment', {'entity_id': robot, 'segments': segments}, blocking=True)
