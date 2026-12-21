"""Optional HA-facing resource lifecycle; no vendor writes unless opted in."""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4
import logging
from zoneinfo import ZoneInfo
from . import resource_config as rc, resources, profiles, room_learning, completion, room_tags
from .const import DOMAIN, NAME

_LOGGER = logging.getLogger(__name__)


class ResourceRuntime:
    def __init__(self, manager):
        self.manager = manager
        self.unsubscribe = None
        self.telemetry_unsubscribe = None
        self.source_robots = {}
        self.configs = {}
        try:
            self.configs = rc.validate_all(manager.entry.options.get('resource_policies', {}))
        except ValueError:
            _LOGGER.error('Invalid resource configuration; tracking disabled')

    def enabled(self, robot):
        return robot in self.manager.assigned_robots() and self.configs.get(robot, {}).get('enabled', False)

    def robots(self):
        return [r for r in self.manager.assigned_robots() if self.enabled(r)]

    def load(self, state):
        # The original queue is independent of optional accounting data.
        if 'resources' in state and not isinstance(state['resources'], dict):
            state.pop('resources')
        for robot, rec in state.get('resources', {}).items():
            resources.remove_legacy_costs(rec)
            if not self.enabled(robot):
                try:
                    resources.invalidate(rec)
                except (TypeError, KeyError, AttributeError):
                    pass
        for robot in self.robots():
            try:
                rec = resources.get_record(state, robot, self.configs[robot])
                resources.validate_record(rec)
                # Validate nested persisted data before any sensor can read it.
                for key in rc.CYCLES:
                    resources.estimate(rec, self.configs[robot], key, datetime.now(timezone.utc))
                if robot in state['active']:
                    # An interrupted observation cannot establish an exact tank cycle.
                    state['active'][robot]['resource_interrupted'] = True
                    resources.invalidate(rec)
                rec['statuses'] = {}  # never infer a refill across an offline gap
                rec.pop('refill_pending', None)
                for item in rec['vendor'].values():
                    item['available'] = False
                rec['warnings'] = resources.warnings(rec, self.configs[robot], datetime.now(timezone.utc))
            except (TypeError, ValueError, KeyError, AttributeError, OverflowError, ZeroDivisionError):
                _LOGGER.warning('Invalid optional resource data for %s; resetting accounting', robot)
                state.setdefault('resources', {})[robot] = resources.new_record(self.configs[robot])

    def start(self):
        bus = getattr(self.manager.hass, 'bus', None)
        if bus is not None and any(self.configs[r]['nfc_enabled'] for r in self.robots()):
            self.unsubscribe = bus.async_listen('tag_scanned', self.tag_scanned)
        # Observe station/tank changes in addition to the 30-second fallback.
        self.source_robots = {}
        for robot in self.manager.assigned_robots():
            try:
                snapshot = self.manager.telemetry(robot)
                sources = dict(snapshot.get('learning_sources', {}))
                if self.enabled(robot):
                    sources.update(snapshot.get('resource_sources', {}))
                for entity in sources.values():
                    self.source_robots.setdefault(entity, set()).add(robot)
            except Exception:
                _LOGGER.exception('Unable to register resource telemetry for %s', robot)
        if self.source_robots:
            from homeassistant.helpers.event import async_track_state_change_event
            self.telemetry_unsubscribe = async_track_state_change_event(
                self.manager.hass, list(self.source_robots), self.telemetry_changed)

    async def telemetry_changed(self, event):
        entity = event.data.get('entity_id')
        for robot in self.source_robots.get(entity, ()):
            # Revalidate registry binding at observation time. No cached source
            # can authorize a write to a different device.
            try:
                snapshot = self.manager.telemetry(robot)
                sources = dict(snapshot.get('learning_sources', {}))
                if self.enabled(robot):
                    sources.update(snapshot.get('resource_sources', {}))
                if entity in sources.values():
                    await self.manager.monitor(datetime.now(timezone.utc), only_robot=robot)
            except Exception:
                _LOGGER.exception('Resource state update failed for %s',robot)

    def stop(self):
        if self.unsubscribe:
            self.unsubscribe()
            self.unsubscribe = None
        if self.telemetry_unsubscribe:
            self.telemetry_unsubscribe()
            self.telemetry_unsubscribe = None
        self.source_robots.clear()

    def current(self):
        try:
            return self.configs == rc.validate_all(self.manager.entry.options.get('resource_policies', {}))
        except ValueError:
            return False

    def begin(self, batch, robot, snapshot, effective):
        if not self.enabled(robot):
            return
        try:
            selected = {key:profiles.for_job(effective[key], job) for key, job in batch['jobs'].items()}
            for key, room in selected.items():
                learned = room_learning.summary(self.manager.state['rooms'][key], room, robot=robot,
                                                map_id=room.get('map_id'), segment=room.get('segment'))
                if learned['area'] is not None and learned['source'] != 'external_single_room_history':
                    room['area'] = learned['area']
                try:
                    if self.manager.room_profiles.customized(robot):
                        entity = self.manager.room_profiles.entity(robot, room['segment'], 'wetness_level')
                        value = self.manager.hass.states.get(entity)
                        wetness = resources.number(value.state, 32) if value else None
                        if wetness is not None and wetness > 0:
                            room['wetness_level'] = wetness
                except Exception:
                    # Unsupported numeric wetness does not disable resource accounting.
                    pass
            resources.begin_batch(batch, snapshot, selected)
        except Exception:
            _LOGGER.exception('Unable to initialize resource observation for %s', robot)
            batch['resource_interrupted'] = True

    def observe(self, batch, robot, snapshot):
        if self.enabled(robot) and batch.get('status') == 'sent':
            try:
                resources.observe_batch(batch, snapshot)
            except Exception:
                _LOGGER.exception('Unable to observe resource usage for %s', robot)
                batch['resource_interrupted'] = True

    def finish(self, state, robot, batch, snapshot, successful, now):
        if not self.enabled(robot):
            return
        cfg = self.configs[robot]
        try:
            record = deepcopy(resources.get_record(state, robot, cfg))
            zone = ZoneInfo(getattr(getattr(self.manager.hass,'config',None),'time_zone','UTC'))
            resources.finish_batch(record, cfg, batch, snapshot, successful, now, zone)
            if type(snapshot.get('count')) is int:
                record['observed_count'] = snapshot['count']
            state['resources'][robot] = record
        except Exception:
            _LOGGER.exception('Unable to account for completed resource observation for %s', robot)
            self.invalidate(state, robot)

    def invalidate(self, state, robot):
        if self.enabled(robot):
            try:
                resources.invalidate(resources.get_record(state, robot, self.configs[robot]))
            except Exception:
                _LOGGER.exception('Unable to invalidate optional resource record for %s', robot)
                state.setdefault('resources', {})[robot] = resources.new_record(self.configs[robot])

    def poll(self, state, now, only_robot=None):
        for robot in self.robots():
            if only_robot is not None and only_robot != robot:
                continue
            cfg = self.configs[robot]
            try:
                rec = deepcopy(resources.get_record(state, robot, cfg))
                snapshot = self.manager.telemetry(robot)
                active = robot in state['active']
                if not active:
                    count = snapshot.get('count')
                    if (type(count) is int and type(rec.get('observed_count')) is int and count != rec['observed_count']
                            or snapshot.get('state') in ('cleaning', 'returning', 'paused')
                            or snapshot.get('wash_status') in completion.WASH_ACTIVE):
                        resources.invalidate(rec)
                    if type(count) is int:
                        rec['observed_count'] = count
                resources.observe_vendor(rec, cfg, snapshot, now, active=active)
                rec['warnings'] = resources.warnings(rec, cfg, now)
                state['resources'][robot] = rec
            except Exception:
                _LOGGER.exception('Optional resource telemetry unavailable for %s', robot)
                self.invalidate(state, robot)

    async def notify(self, previous, state):
        for robot in self.robots():
            if not self.configs[robot]['notify']:
                continue
            old = previous.get('resources', {}).get(robot, {}).get('warnings', [])
            new = state.get('resources', {}).get(robot, {}).get('warnings', [])
            if new and set(new)-set(old):
                await self.message(robot, '\n'.join(new), 'warning')

    async def message(self, robot, message, kind):
        try:
            await self.manager.hass.services.async_call('persistent_notification','create',{
                'notification_id': f'{DOMAIN}_{self.manager.entry.entry_id}_{robot}_{kind}',
                'title':NAME, 'message':f'{robot}: {message}'}, blocking=False)
        except Exception:
            _LOGGER.exception('Unable to publish resource notification')

    async def tag_scanned(self, event):
        # A conflicting room/maintenance assignment must never trigger both.
        try:
            if event.data.get('tag_id') in room_tags.configured_tags(self.manager.rooms):
                return
        except (ValueError, TypeError):
            return
        target = rc.tag_target({r:self.configs[r] for r in self.robots()}, event.data)
        if not target:
            return
        try:
            await self.maintenance(*target, source='nfc')
        except Exception:
            _LOGGER.exception('NFC maintenance could not be recorded for %s', target[0])

    async def maintenance(self, robot, action, *, source='button'):
        m = self.manager
        async with m.lock:
            if (m.closing or m.configuration_pending or not m.configuration_is_current()
                    or not self.current() or not self.enabled(robot)):
                raise ValueError('Resource tracking is disabled or configuration is changing')
            cfg = self.configs[robot]
            state = deepcopy(m.state)
            record = resources.get_record(state, robot, cfg)
            now = datetime.now(timezone.utc)
            active = robot in state['active']
            # Refresh vendor state at the time of a physical confirmation. An
            # installed state alone never proves that a tank was filled.
            snapshot = m.telemetry(robot)
            resources.observe_vendor(record, {**cfg,'auto_refill':False}, snapshot, now, active=active)
            changed = resources.mark_maintenance(record, cfg, action, now, source, active=active)
            if not changed:
                return
            if active:
                state['active'][robot]['resource_interrupted'] = True
            record['warnings'] = resources.warnings(record,cfg,now)
            inventory_events = []
            if cfg['inventory_event'] and source == 'nfc':
                for key in changed:
                    if key not in (*rc.TRACKED_REPLACEMENTS, *rc.CHANNELS, 'detergent'):
                        continue
                    event_key = uuid4().hex
                    record['maintenance'][key]['inventory_event_key'] = event_key
                    event = {'robot':robot, 'consumable':key, 'event_key':event_key,
                             'confirmed_at':now.isoformat(), 'source':'nfc'}
                    if key in rc.TRACKED_REPLACEMENTS:
                        event.update(action='replacement', quantity=1)
                    else:
                        event.update(action='refill')
                    inventory_events.append(event)
            await m.commit(state)  # persist before optional manufacturer reset or event
            for event in inventory_events:
                try:
                    m.hass.bus.async_fire('dodena_cleaning_manager_maintenance_confirmed', event)
                except Exception:
                    _LOGGER.exception('Inventory event could not be emitted for %s/%s', robot, event['consumable'])
                    await self.message(robot, 'Inventory event not delivered: '+event['consumable'], 'inventory_failed')
            if cfg['reset_vendor'] and not active and source in ('button','nfc'):
                for key in changed:
                    if key not in rc.RESET_FIELDS or not record['vendor'].get(key,{}).get('available'):
                        continue
                    await self.reset_vendor(robot,key)
            if cfg['notify']:
                await self.message(robot, 'Maintenance recorded: '+', '.join(changed), 'maintenance')

    async def reset_vendor(self, robot, key):
        m = self.manager
        try:
            # The adapter verifies the registry identity and readiness.
            if not m.adapter.ready(robot) or not m.hass.services.has_service('dreame_vacuum','vacuum_reset_consumable'):
                raise ValueError('Vendor reset not available or robot busy')
            async with asyncio.timeout(15):
                await m.hass.services.async_call('dreame_vacuum','vacuum_reset_consumable',
                    {'entity_id':robot,'consumable':rc.RESET_FIELDS[key]},blocking=True)
            # A service return is not proof of a physical replacement.
            # Manufacturer values are read back on the next observation.
        except Exception:
            _LOGGER.exception('Manufacturer consumable reset failed for %s/%s; maintenance remains recorded',robot,key)
            await self.message(robot, 'Manufacturer reset failed: '+key, 'reset_failed')
