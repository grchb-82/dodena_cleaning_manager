"""Dreame segment cleaning through the existing integration."""
from homeassistant.helpers import entity_registry as er


class DreameAdapter:
    def __init__(self, hass):
        self.hass = hass

    def readiness_issue(self, robot):
        entry = er.async_get(self.hass).async_get(robot)
        state = self.hass.states.get(robot)
        if not entry or entry.platform != 'dreame_vacuum':
            return 'Dreame vacuum registry identity unavailable'
        if state is None:
            return 'Robot state missing'
        if state.state not in ('docked', 'idle'):
            return f'Robot state: {state.state}; expected docked or idle'
        if not self.hass.services.has_service('dreame_vacuum', 'vacuum_clean_segment'):
            return 'Missing action: dreame_vacuum.vacuum_clean_segment'
        return None

    def ready(self, robot):
        return self.readiness_issue(robot) is None

    async def send(self, robot, segments):
        # Never pass coordinates, an empty list or a duplicate room to the
        # segment service. No zone or whole-map fallback is permitted.
        if (not isinstance(segments, list) or not segments
                or any(type(segment) is not int or not 1 <= segment <= 255 for segment in segments)
                or len(set(segments)) != len(segments)):
            raise ValueError('Expected unique numeric Dreame room segments')
        await self.hass.services.async_call('dreame_vacuum', 'vacuum_clean_segment', {'entity_id': robot, 'segments': segments}, blocking=True)

    def telemetry(self, robot):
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
                    'skipped_segments', 'current_segment')}
        snapshot.update(state=state.state, map_id=attrs.get('selected_map_id'))
        if not entry.device_id:
            return snapshot
        # Query via entity registry; no calls to the robot or its cloud.
        entries = er.async_entries_for_device(registry, entry.device_id)
        fields = {'cleaning_count': 'count', 'cleaning_history': 'history',
                  'task_status': 'task_status', 'error': 'error', 'battery_level': 'battery',
                  'self_clean_frequency': 'wash_frequency', 'self_clean_area': 'wash_area',
                  'self_clean_time': 'wash_time', 'clean_water_tank_status': 'clean_water',
                  'dirty_water_tank_status': 'dirty_water', 'detergent_status': 'detergent',
                  'cleaning_mode': 'cleaning_mode', 'customized_cleaning': 'customized_cleaning'}
        matches = {key: [] for key in fields}
        for candidate in entries:
            if (candidate.platform != 'dreame_vacuum' or candidate.config_entry_id != entry.config_entry_id
                    or candidate.device_id != entry.device_id):
                continue
            domain = candidate.entity_id.split('.', 1)[0]
            if domain not in ('sensor', 'select', 'number', 'switch'):
                continue
            translation = getattr(candidate, 'translation_key', None)
            # Entity ID is a fallback, not a cross-device lookup. Longest
            # suffix wins to avoid ambiguous global fields.
            suffix = candidate.entity_id.split('.', 1)[1]
            unique = str(getattr(candidate, 'unique_id', ''))
            if '_room_' in suffix or '_room_' in unique or (translation and 'room_' in translation):
                continue
            keys = [k for k in fields if translation == k or (not translation and suffix.endswith('_' + k))]
            if domain != 'sensor':
                keys = [k for k in keys if k not in ('cleaning_count', 'cleaning_history', 'task_status',
                                                     'error', 'battery_level')]
            if keys:
                key = max(keys, key=len)
                matches[key].append(candidate.entity_id)
        for key, candidates in matches.items():
            if len(candidates) != 1:
                continue
            value = self.hass.states.get(candidates[0])
            if value is None or value.state in ('unknown', 'unavailable'):
                continue
            if key == 'cleaning_history':
                snapshot[fields[key]] = dict(value.attributes)
                # HA records when the history sensor received its new start
                # timestamp. It is an observation of completion, not the
                # physical end time.
                snapshot['history_state_at'] = value.state
                changed = getattr(value, 'last_changed', None)
                if changed is not None and hasattr(changed, 'isoformat'):
                    snapshot['history_observed_at'] = changed.isoformat()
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
        return snapshot
