from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.core import callback
from .entity import ManagerEntity
from .manager import utcnow
from . import model, robot_health


async def async_setup_entry(hass, entry, async_add_entities):
    m = entry.runtime_data
    entities = [RoomStatus(m, key, kind, label) for key in m.rooms for kind, label in
                [('pending', 'Auftrag wartet'), ('active', 'Auftrag läuft'), ('due', 'Reinigung fällig'),
                 ('immediate', 'Sofortreinigung vorgemerkt')]]
    entities.extend(RobotHealthStatus(m, advisory=advisory) for advisory in (False, True))
    async_add_entities(entities)


class RoomStatus(ManagerEntity, BinarySensorEntity):
    _attr_icon = 'mdi:broom'

    def __init__(self, m, key, kind, name):
        super().__init__(m, key, kind, name)
        self.kind = kind

    @property
    def is_on(self):
        if self.kind == 'pending':
            return self.room['pending'] is not None
        if self.kind == 'immediate':
            return self.key in self.manager.state.get('immediate_requests', {})
        if self.kind == 'active':
            return model.unresolved(self.manager.state, self.key)
        return model.due(self.manager.state, self.key, utcnow(), self.manager.rooms[self.key])


class RobotHealthStatus(ManagerEntity, BinarySensorEntity):
    """Separate vendor advisory from operational readiness; no device actions."""

    def __init__(self, m, *, advisory):
        kind = 'robot_maintenance_advisory' if advisory else 'robot_operational_problem'
        super().__init__(m, None, kind, '')
        self.advisory = advisory
        self._attr_icon = 'mdi:wrench-clock' if advisory else 'mdi:alert-circle-outline'
        if not advisory:
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM
        self._health = {}

    def refresh_health(self):
        self._health = {robot: robot_health.details(self.manager.robot_health_snapshot(robot))
                        for robot in self.manager.assigned_robots()}

    async def async_added_to_hass(self):
        self.refresh_health()
        await super().async_added_to_hass()

    @callback
    def changed(self):
        self.refresh_health()
        super().changed()

    @property
    def is_on(self):
        return any(bool(row['advisory']) if self.advisory else row['category'] == 'blocking'
                   for row in self._health.values())

    @property
    def available(self):
        # Do not report a healthy/off aggregate when a robot has no usable data.
        return bool(self._health) and (self.is_on or all(row['error_category'] != 'unknown'
                                                        for row in self._health.values()))

    @property
    def extra_state_attributes(self):
        return {'robots': self._health}
