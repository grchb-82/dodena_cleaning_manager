"""Dreame segment cleaning through the existing integration."""
from homeassistant.helpers import entity_registry as er
from ..resource_config import MATERIALS
from .. import robot_health
from ..completion import BUSY_FLAGS, mop_change_phase, recharging, terminal_busy
from ..model import MODE_TASKS
from .dreame_history import CachedHistory


def state_key(value):
    return value.strip().lower().replace(' ', '_') if isinstance(value, str) else value


class DreameAdapter:
    def __init__(self, hass):
        self.hass = hass
        self.cached_history = CachedHistory(hass)

    def readiness_status(self, robot, *, snapshot=None):
        """Return a stable blocker code and a bounded explanation, or None."""
        entry = er.async_get(self.hass).async_get(robot)
        state = self.hass.states.get(robot)
        if not entry or entry.platform != 'dreame_vacuum':
            return 'robot_identity_missing', 'Dreame vacuum registry identity unavailable'
        if state is None:
            return 'robot_unavailable', 'Robot state missing'
        if state.state not in ('docked', 'idle'):
            return 'robot_state_busy', f'Robot state: {state.state}; expected docked or idle'
        if not self.hass.services.has_service('dreame_vacuum', 'vacuum_clean_segment'):
            return 'service_missing', 'Missing action: dreame_vacuum.vacuum_clean_segment'
        if snapshot is None:
            snapshot = self.health_snapshot(robot)
        if mop_change_phase(snapshot) is not None:
            return 'mop_change_busy', 'Dreame mop change in progress'
        category = robot_health.classify(snapshot)
        if category not in ('normal', 'advisory'):
            return 'health_' + category, 'Robot health: ' + category
        station = robot_health.station_issue(snapshot)
        if station:
            return 'station_' + station, 'Station supply condition: ' + station
        if (recharging(snapshot) or terminal_busy(snapshot)
                or snapshot.get('task_status') not in (None, 'completed')):
            return 'station_busy', 'Robot or station operation in progress'
        if snapshot.get('docked') is False:
            return 'undocked_idle', 'Robot idle away from station; check docking'
        return None

    def readiness_issue(self, robot, *, snapshot=None):
        result = self.readiness_status(robot, snapshot=snapshot)
        return result[1] if result else None

    def ready(self, robot):
        return self.readiness_issue(robot) is None

    def immediate_ready(self, robot):
        snapshot = self.health_snapshot(robot)
        if self.readiness_issue(robot, snapshot=snapshot) is not None:
            return False
        return (robot_health.permits(snapshot)
                and snapshot.get('task_status') == 'completed'
                and all(snapshot.get(flag) in (None, False) for flag in BUSY_FLAGS)
                and snapshot.get('wash_status') in (None, 'idle', 'drying')
                and snapshot.get('empty_status') in (None, 'idle'))

    async def _vacuum_action(self, robot, service):
        entry = er.async_get(self.hass).async_get(robot)
        if not entry or entry.platform != 'dreame_vacuum' or not robot.startswith('vacuum.'):
            raise ValueError('Dreame vacuum registry identity unavailable')
        if not self.hass.services.has_service('vacuum', service):
            raise ValueError('Required vacuum action unavailable')
        await self.hass.services.async_call('vacuum', service, {'entity_id': robot}, blocking=True)

    async def stop_cleaning(self, robot):
        await self._vacuum_action(robot, 'stop')

    async def return_to_base(self, robot):
        await self._vacuum_action(robot, 'return_to_base')

    async def set_cleaning_sequence(self, robot, sequence):
        if not self.ready(robot):
            raise ValueError('Robot not ready for map configuration')
        if (not isinstance(sequence, list) or any(type(segment) is not int or not 1 <= segment <= 255 for segment in sequence)
                or len(sequence) != len(set(sequence))):
            raise ValueError('Invalid numeric cleaning sequence')
        if not self.hass.services.has_service('dreame_vacuum', 'vacuum_set_cleaning_sequence'):
            raise ValueError('Dreame cleaning sequence action unavailable')
        await self.hass.services.async_call('dreame_vacuum', 'vacuum_set_cleaning_sequence',
            {'entity_id': robot, 'cleaning_sequence': sequence}, blocking=True)

    async def send(self, robot, segments):
        # Never pass coordinates, an empty list or a duplicate room to the
        # segment service. No zone or whole-map fallback is permitted.
        if (not isinstance(segments, list) or not segments
                or any(type(segment) is not int or not 1 <= segment <= 255 for segment in segments)
                or len(set(segments)) != len(segments)):
            raise ValueError('Expected unique numeric Dreame room segments')
        await self.hass.services.async_call('dreame_vacuum', 'vacuum_clean_segment', {'entity_id': robot, 'segments': segments}, blocking=True)

    def health_snapshot(self, robot):
        return self.telemetry(robot, include_history=False)

    def telemetry(self, robot, *, include_history=True):
        """Read only entities belonging to the robot's actual registry device.

        Names can be customized. Prefer registry translation keys and current
        entity IDs rather than assuming a prefix from the vacuum entity ID.
        Ambiguous matches are ignored.
        """
        registry = er.async_get(self.hass)
        entry = registry.async_get(robot)
        state = self.hass.states.get(robot)
        if not entry or entry.platform != 'dreame_vacuum' or state is None:
            return {}
        attrs = state.attributes
        snapshot = {key: attrs.get(key) for key in ('active_segments', 'completed_segments',
                    'skipped_segments', 'current_segment', 'docked', *BUSY_FLAGS)}
        snapshot.update(state=state.state, map_id=attrs.get('selected_map_id'),
                        busy_supported=[key for key in BUSY_FLAGS if key in attrs],
                        has_error=attrs.get('has_error'))
        if not entry.device_id:
            return snapshot
        # Query via entity registry; no calls to the robot or its cloud.
        entries = er.async_entries_for_device(registry, entry.device_id)
        fields = {'cleaning_count': 'count', 'cleaning_history': 'history',
                  'state': 'robot_state', 'task_type': 'task_type',
                  'task_status': 'task_status', 'error': 'error', 'problem': 'problem', 'battery_level': 'battery',
                  'cleaned_area': 'cleaned_area', 'cleaning_time': 'cleaning_time',
                  'current_room': 'current_segment',
                  'self_clean_frequency': 'wash_frequency', 'self_clean_area': 'wash_area',
                  'self_clean_time': 'wash_time', 'clean_water_tank_status': 'clean_water',
                  'dirty_water_tank_status': 'dirty_water', 'detergent_status': 'detergent',
                  'cleaning_mode': 'cleaning_mode', 'customized_cleaning': 'customized_cleaning',
                  'self_wash_base_status': 'wash_status', 'auto_empty_status': 'empty_status',
                  'dust_bag_status': 'dust_bag_status', 'low_water_warning': 'low_water_warning',
                  'mopping_with_detergent': 'mopping_with_detergent', 'mop_washing_with_detergent': 'mop_washing_with_detergent',
                  **{field:field for key in MATERIALS for field in (key+'_left',key+'_time_left')}}
        resource_fields = {key + suffix for key in MATERIALS for suffix in ('_left','_time_left')}
        resource_fields |= {'self_wash_base_status','auto_empty_status','dust_bag_status','low_water_warning',
                            'clean_water_tank_status','dirty_water_tank_status','detergent_status'}
        resource_switches = {'mopping_with_detergent','mop_washing_with_detergent'}
        learning_fields = {'cleaned_area', 'cleaning_time', 'current_room', 'cleaning_count',
                           'cleaning_history', 'task_status', 'error', 'cleaning_mode',
                           'customized_cleaning', 'self_wash_base_status', 'auto_empty_status'}
        matches = {key: [] for key in fields}
        for candidate in entries:
            if (candidate.platform != 'dreame_vacuum' or getattr(candidate, 'disabled_by', None) is not None
                    or candidate.config_entry_id != entry.config_entry_id
                    or candidate.device_id != entry.device_id):
                continue
            domain = candidate.entity_id.split('.', 1)[0]
            if domain not in ('sensor', 'select', 'number', 'switch', 'binary_sensor'):
                continue
            translation = getattr(candidate, 'translation_key', None)
            # Entity ID is a fallback, not a cross-device lookup. Longest
            # suffix wins to avoid ambiguous global fields.
            suffix = candidate.entity_id.split('.', 1)[1]
            unique = str(getattr(candidate, 'unique_id', ''))
            if (translation != 'current_room' and not suffix.endswith('_current_room')
                    and ('_room_' in suffix or '_room_' in unique or (translation and 'room_' in translation))):
                continue
            keys = [k for k in fields if translation == k or (not translation and suffix.endswith('_' + k))]
            if not translation:
                keys = [k for k in keys if k not in ('cleaned_area', 'cleaning_time')
                        or not any(name.endswith('_' + prefix + '_' + k)
                                   for name in (suffix, unique) for prefix in ('total', 'last', 'previous'))]
                if suffix != robot.split('.', 1)[1] + '_state':
                    keys = [k for k in keys if k != 'state']
            if domain != 'sensor':
                keys = [k for k in keys if k not in ('cleaning_count', 'cleaning_history', 'task_status',
                                                     'state', 'task_type', 'error', 'battery_level')]
            keys = [k for k in keys if (k not in resource_fields or domain == 'sensor')
                    and (k not in resource_switches or domain == 'switch')
                    and (k not in learning_fields or k in ('cleaning_mode', 'customized_cleaning') or domain == 'sensor')]
            keys = [k for k in keys if k != 'customized_cleaning' or domain == 'switch']
            keys = [k for k in keys if (k == 'problem') == (domain == 'binary_sensor')]
            if keys:
                key = max(keys, key=len)
                matches[key].append(candidate.entity_id)
        snapshot['resource_supported'] = [key for key in sorted(resource_fields) if len(matches[key]) == 1]
        snapshot['resource_sources'] = {fields[key]:matches[key][0] for key in resource_fields | resource_switches
                                        if len(matches[key]) == 1}
        snapshot['learning_sources'] = {fields[key]:matches[key][0] for key in learning_fields
                                        if len(matches[key]) == 1}
        for key, candidates in matches.items():
            if len(candidates) != 1:
                continue
            value = self.hass.states.get(candidates[0])
            if value is None or value.state in ('unknown', 'unavailable'):
                # An explicit missing error source must not fall back to a
                # potentially stale no_error attribute on the vacuum entity.
                if key in ('error', 'problem'):
                    snapshot[key] = value.state if value is not None else 'unknown'
                continue
            if key == 'current_room':
                room_id = value.attributes.get('room_id')
                if type(room_id) is int and 1 <= room_id <= 255:
                    existing = snapshot.get('current_segment')
                    snapshot['current_segment'] = room_id if existing in (None, room_id) else None
            elif key == 'cleaning_history':
                if not include_history:
                    continue
                snapshot[fields[key]] = dict(value.attributes)
                # HA records when the history sensor received its new start
                # timestamp. It is an observation of completion, not the
                # physical end time.
                snapshot['history_state_at'] = value.state
                changed = getattr(value, 'last_changed', None)
                if changed is not None and hasattr(changed, 'isoformat'):
                    snapshot['history_observed_at'] = changed.isoformat()
            elif key == 'error':
                snapshot['error'] = value.state
                raw = value.attributes.get('value')
                # IntEnum is serialized as an integer by HA. Reject booleans.
                if isinstance(raw, int) and not isinstance(raw, bool):
                    snapshot['error_value'] = int(raw)
                elif raw is not None:
                    snapshot['error_value'] = 'invalid'
                faults = value.attributes.get('faults')
                if isinstance(faults, (list, tuple)):
                    snapshot['faults'] = [int(f) if isinstance(f, int) and not isinstance(f, bool) else 'invalid' for f in faults]
                elif faults is not None:
                    snapshot['faults'] = 'invalid'
            elif key == 'problem':
                snapshot['problem'] = value.state
                snapshot['problem_type'] = state_key(value.attributes.get('type'))
                snapshot['problem_code'] = state_key(value.attributes.get('code'))
            elif key == 'cleaning_count':
                if value.state.isascii() and value.state.isdecimal():
                    snapshot[fields[key]] = int(value.state)
            else:
                snapshot[fields[key]] = value.state
                domain_for = candidates[0].split('.', 1)[0]
                if domain_for == 'select' and isinstance(value.attributes.get('options'), (list, tuple)):
                    snapshot[fields[key] + '_options'] = [option for option in value.attributes['options']
                                                           if isinstance(option, str)]
                if domain_for == 'number':
                    snapshot[fields[key] + '_range'] = {field: value.attributes[field]
                        for field in ('min', 'max', 'step')
                        if type(value.attributes.get(field)) in (int, float)}
        # Registry entities take precedence. Vendor vacuum attributes are an
        # independent local source, but never override an ambiguous registry match.
        for source in ('cleaned_area', 'cleaning_time', 'cleaning_count', 'task_status',
                       'error', 'cleaning_mode', 'customized_cleaning', 'self_wash_base_status',
                       'auto_empty_status', 'clean_water_tank_status', 'dirty_water_tank_status',
                       'low_water_warning'):
            target = fields[source]
            if target not in snapshot and len(matches[source]) <= 1:
                value = attrs.get(source)
                if value is not None:
                    if source == 'cleaning_count' and type(value) is not int:
                        continue
                    snapshot[target] = value
        for key in ('robot_state', 'task_type', 'task_status', 'error', 'wash_status', 'empty_status', 'clean_water',
                    'dirty_water', 'low_water_warning', 'dust_bag_status', 'detergent', 'cleaning_mode', 'customized_cleaning'):
            if key in snapshot:
                snapshot[key] = state_key(snapshot[key])
        if not isinstance(snapshot.get('cleaning_mode'), str) or snapshot['cleaning_mode'] not in MODE_TASKS:
            snapshot.pop('cleaning_mode', None)
        # Some devices expose drying/washing only on the vacuum entity.
        if 'wash_status' not in snapshot and len(matches['self_wash_base_status']) <= 1:
            if attrs.get('washing_paused') is True:
                snapshot['wash_status'] = 'paused'
            elif attrs.get('washing') is True:
                snapshot['wash_status'] = 'washing'
            elif attrs.get('drying') is True and attrs.get('washing') is False:
                snapshot['wash_status'] = 'drying'
            elif all(attrs.get(key) is False for key in ('washing', 'washing_paused', 'drying')):
                snapshot['wash_status'] = 'idle'
        snapshot['health_category'] = robot_health.classify(snapshot)
        if include_history:
            snapshot.update(self.cached_history.live_progress(entry))
            self.cached_history.enrich(entry, snapshot)
        return snapshot

    def map_geometry(self, robot, map_id, *, diagnostic=None):
        entry = er.async_get(self.hass).async_get(robot)
        if not entry or entry.platform != 'dreame_vacuum' or not robot.startswith('vacuum.'):
            if diagnostic is not None:
                diagnostic['reason'] = 'registry_identity_unavailable'
            return {}
        return self.cached_history.geometry(entry, map_id, diagnostic=diagnostic)

