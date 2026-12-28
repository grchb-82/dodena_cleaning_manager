"""Persistent coordinator and conservative dispatch."""
import asyncio
from zoneinfo import ZoneInfoNotFoundError
from copy import deepcopy
from datetime import datetime, timezone
import logging
from homeassistant.core import CoreState
from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util
from homeassistant.exceptions import HomeAssistantError
from . import model, optimizer, room_config, capabilities, completion, profiles, windows, dispatch_diagnostics, room_timing, room_results, batch_recovery, immediate, mop_sequence
from . import mop_batches, dispatch_recovery, manual_queue, door_access, room_tags, usage
from .const import DOMAIN, NAME, DISPATCH_MINUTES
from .planning import STATION_WAIT
from . import room_learning
from .external_learning import ExternalLearning
from .resource_runtime import ResourceRuntime
from .usage_runtime import UsageRuntime
from .diagnostic_messages import describe
from .adapters.dreame import DreameAdapter
from .adapters.room_profiles import RoomProfiles, ProfileError, RoomSettingError

_LOGGER = logging.getLogger(__name__)


def utcnow():
    return dt_util.utcnow().isoformat()


class Manager:
    def __init__(self, hass, entry, rooms):
        self.hass, self.entry, self.rooms = hass, entry, deepcopy(rooms)
        self.policies = deepcopy(entry.options.get('batch_policies', {}))
        self.store = Store(hass, 1, f'{DOMAIN}.{entry.entry_id}', atomic_writes=True)
        self.lock = asyncio.Lock()
        self.signal = f'{DOMAIN}_{entry.entry_id}'
        self.state = model.new_state()
        self.adapter = DreameAdapter(hass)
        self.room_profiles = RoomProfiles(hass)
        self.unsub = None
        self.monitor_unsub = None
        self.state_unsub = None
        self.task_unsub = None
        self.door_unsub = None
        self.room_tag_unsub = None
        self.closing = False
        self.configuration_pending = False
        self.resources = ResourceRuntime(self)
        self.usage = UsageRuntime(self)
        self.external_learning = ExternalLearning()
        self._continuations = set()

    async def load(self):
        loaded = await self.store.async_load()
        self.state = model.new_state() if loaded is None else loaded
        next_state = deepcopy(self.state)
        # Fail closed if a config change would orphan unresolved work.
        orphaned = set(next_state['rooms']) - set(self.rooms)
        if any(not room_config.can_remove(next_state, key) for key in orphaned):
            raise HomeAssistantError('Removed room still has unresolved work')
        model.ensure_rooms(next_state, self.rooms)
        if not isinstance(next_state.get('last_observed_phases', {}), dict):
            next_state.pop('last_observed_phases', None)
        for key, room in next_state['rooms'].items():
            if 'room_learning' in room and key in self.rooms:
                room['room_learning'] = room_learning.observations(room, self.rooms[key])
            room.setdefault('last_failed_attempt', None)
            count = room.get('consecutive_failures', 0)
            if type(count) is not int or not 0 <= count <= 1000000:
                room['consecutive_failures'] = 0
            for field in ('last_result', 'last_failure'):
                result = room.get(field)
                if result is not None and (not isinstance(result, dict)
                        or result.get('result') not in ('success', 'failed')
                        or not isinstance(result.get('code'), str)
                        or model.room_timestamp(result.get('at')) is None):
                    room[field] = None
            for field in model.ROOM_TIMESTAMPS:
                if room.get(field) is not None and model.room_timestamp(room[field]) is None:
                    _LOGGER.warning('Invalid room timestamp %s/%s; treating as unknown', key, field)
                    room[field] = None
        try:
            immediate.validate_state(next_state, self.rooms)
            mop_sequence.validate_state(next_state, self.assigned_robots())
            room_config.apply_interval_updates(next_state, self.rooms)
            for key, room in self.rooms.items():
                room_timing.validate(room)
                try:
                    door_access.sensors(room)
                except ValueError:
                    # Keep monitoring active jobs and let the options flow
                    # repair damaged access settings. Only this room is blocked.
                    _LOGGER.warning('Invalid door sensor configuration for %s; room access blocked', key)
                mop_sequence.toilet(room)
                model.separate_intervals(room)
                profiles.profile(room)
                try:
                    usage.validate(room)
                except ValueError:
                    _LOGGER.warning('Invalid usage settings for %s; using maximum interval', key)
        except ValueError as exc:
            raise HomeAssistantError("Invalid configured cleaning settings") from exc
        valid_robots = set(self.assigned_robots()) | {'unassigned'} | set(next_state['active'])
        for field in ('start_errors', 'completion_errors', 'profile_warnings'):
            if field in next_state:
                next_state[field] = {key: value for key, value in next_state[field].items()
                                     if key in valid_robots}
        # Remove legacy informational wait records from the error channel.
        errors = next_state.get('completion_errors', {})
        for robot, issue in list(errors.items()):
            if issue.get('code') == STATION_WAIT:
                errors.pop(robot)
        resumed_at = utcnow() if self.hass.state is CoreState.running else None
        for batch in next_state['active'].values():
            settled = batch.get('settled', {})
            if (not isinstance(settled, dict) or not set(settled) <= set(batch['jobs'])
                    or any(not isinstance(item, dict) or item.get('result') not in ('success', 'failed')
                           or model.room_timestamp(item.get('at')) is None for item in settled.values())):
                raise HomeAssistantError('Invalid persisted partial batch results; restore a valid backup')
            if batch['status'] == 'dispatching':
                batch['status'] = 'uncertain'
            batch.pop('recovery_dock', None)
            batch.pop('completion_wait', None)
            completion.resume(batch, resumed_at)
            batch['resumed_at'] = resumed_at  # None until CoreState.running
            if batch.get('learning_profiles'):
                batch['learning_interrupted'] = True
        next_state['manual_queue'] = manual_queue.valid(next_state, self.rooms)
        immediate.reset_observations(next_state)
        self.resources.load(next_state)
        self.usage.load(next_state)
        await self.commit(next_state)

    async def commit(self, state):
        # Store can log a write failure without propagating it. Read back before
        # publishing a mutation or issuing a physical command. During shutdown
        # Store may defer writes, so a successful return alone is insufficient.
        if self.hass.state is CoreState.stopping:
            raise HomeAssistantError('Home Assistant is stopping')
        await self.store.async_save(state)
        verified = await self.store.async_load()
        if self.hass.state is CoreState.stopping or verified != state:
            raise HomeAssistantError(f'{NAME} storage write not verified')
        self.state = state
        async_dispatcher_send(self.hass, self.signal)

    def start(self):
        self.unsub = async_track_time_change(self.hass, self.tick, minute=list(DISPATCH_MINUTES), second=0)
        self.monitor_unsub = async_track_time_change(self.hass, self.monitor, second=[15, 45])
        # Capture additional observations on robot updates; periodic sampling
        # remains the fallback for history/counter changes on other entities.
        from homeassistant.helpers.event import async_track_state_change_event
        robots = self.assigned_robots()
        if robots:
            self.state_unsub = async_track_state_change_event(self.hass, robots, self.robot_changed)
            bus = getattr(self.hass, 'bus', None)
            if bus is not None:
                self.task_unsub = bus.async_listen('dreame_vacuum_task_status', self.task_event)
        self.refresh_door_listener()
        bus = getattr(self.hass, 'bus', None)
        if bus is not None:
            self.room_tag_unsub = bus.async_listen('tag_scanned', self.room_tag_scanned)
        self.resources.start()
        self.usage.start()

    def refresh_door_listener(self):
        """Install the replacement before releasing the old subscription."""
        from homeassistant.helpers.event import async_track_state_change_event
        doors = door_access.watched_entities(self.rooms)
        unsubscribe = (async_track_state_change_event(self.hass, doors, self.door_changed)
                       if doors else None)
        previous = self.door_unsub
        self.door_unsub = unsubscribe
        if previous:
            previous()

    async def room_tag_scanned(self, event):
        """Queue only; the normal monitor starts eligible priority work."""
        async with self.lock:
            if (self.hass.state is not CoreState.running or self.closing
                    or self.configuration_pending or not self.configuration_is_current()):
                return
            target = room_tags.target(self.rooms, self.entry.options.get('resource_policies', {}), event.data)
            if target is None:
                return
            key, priority = target
            if (not model.room_enabled(self.state, key) or model.in_flight(self.state, key)
                    or not room_config.mappings(self.rooms[key])):
                return
            state = deepcopy(self.state)
            if priority and immediate.start_failure(state, key) is not None:
                fired = getattr(event, 'time_fired', None)
                if isinstance(fired, datetime):
                    immediate.retry_from_tag(state, key, fired.isoformat())
            else:
                if state['rooms'][key]['pending'] is None:
                    model.request(state, key, utcnow())
                if priority and key not in immediate.requests(state):
                    state.setdefault('immediate_requests', {})[key] = {
                        'at': utcnow(), 'robot': immediate.chosen_robot(self, key), 'source': 'tag'}
            if state != self.state:
                await self.commit(state)

    async def door_changed(self, event):
        """Refresh access explanations; never trigger an automatic clean from an event."""
        if (not self.closing and not self.configuration_pending
                and event.data.get('entity_id') in door_access.watched_entities(self.rooms)):
            async_dispatcher_send(self.hass, self.signal)

    async def robot_changed(self, event):
        robot = event.data.get('entity_id')
        if robot in self.assigned_robots():
            await self.monitor(dt_util.utcnow(), only_robot=robot)

    async def task_event(self, event):
        """Persist exact start and completion events before reconciling history."""
        robot = event.data.get('entity_id')
        if not isinstance(robot, str) or robot not in self.assigned_robots():
            return
        async with self.lock:
            if (self.hass.state is not CoreState.running or self.closing
                    or self.configuration_pending or not self.configuration_is_current()):
                return
            if robot not in self.state['active'] or robot in immediate.interruptions(self.state):
                return
            state = deepcopy(self.state)
            batch = state['active'][robot]
            fired = getattr(event, 'time_fired', None)
            if fired is None:
                return
            snapshot = self.telemetry(robot)
            recorder = (completion.record_start_event if event.data.get('completed') is False
                        else completion.record_completion_event)
            if recorder(batch, snapshot, event.data, fired.isoformat()):
                await self.commit(state)
        await self.monitor(dt_util.utcnow(), only_robot=robot)

    async def stop(self):
        self.closing = True
        self.resources.stop()
        self.usage.stop()
        if self.unsub:
            self.unsub()
            self.unsub = None
        if self.monitor_unsub:
            self.monitor_unsub()
            self.monitor_unsub = None
        if self.state_unsub:
            self.state_unsub()
            self.state_unsub = None
        if self.door_unsub:
            self.door_unsub()
            self.door_unsub = None
        if self.room_tag_unsub:
            self.room_tag_unsub()
            self.room_tag_unsub = None
        if self.task_unsub:
            self.task_unsub()
            self.task_unsub = None
        async with self.lock:
            pass

    async def mutate(self, fn):
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                raise HomeAssistantError(f'{NAME} is unloading or being configured')
            state = deepcopy(self.state)
            result = fn(state)
            await self.commit(state)
            return result

    async def request(self, key, urgent=False, override=None):
        await self.request_many([key], urgent, override)

    async def request_many(self, keys, urgent=False, override=None):
        """Validate and persist an entire selection atomically, without dispatch."""
        if (not isinstance(keys, (list, tuple)) or not keys
                or any(not isinstance(key, str) or key not in self.rooms for key in keys)):
            raise HomeAssistantError('Unknown or empty room selection')
        if type(urgent) is not bool:
            raise HomeAssistantError('Urgency must be a boolean')
        keys = tuple(dict.fromkeys(keys))

        def enqueue(state):
            at = utcnow()
            for key in keys:
                if not model.room_enabled(state, key):
                    raise HomeAssistantError(f'Room is paused: {key}')
                if override is not None:
                    self.enqueue_override(state, key, override, urgent)
                else:
                    if model.special(model.active_job(state, key)):
                        raise HomeAssistantError('Resolve the specialized active request first')
                    if 'profile_override' in (state['rooms'][key]['pending'] or {}):
                        raise HomeAssistantError('A one-time profile request is already queued')
                    model.request(state, key, at, urgent)
                state['rooms'][key]['last_request'] = at
        await self.mutate(enqueue)

    async def room_enable(self, key, enabled):
        if key not in self.rooms or type(enabled) is not bool:
            raise HomeAssistantError('Invalid room or enabled state')

        def change(state):
            if not enabled and model.in_flight(state, key):
                raise HomeAssistantError('Resolve the active batch before pausing this room')
            state['rooms'][key]['enabled'] = enabled
        await self.mutate(change)

    async def prepare_configuration(self, rooms):
        """Freeze this runtime until HA applies the options and reloads the entry.

        Serialize validation with dispatch and service requests. If HA fails to
        apply options, a manual reload unfreezes the unchanged configuration.
        """
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                raise HomeAssistantError('Configuration is changing; reload and retry')
            try:
                for key, room in rooms.items():
                    room_timing.validate(room)
                    if room.get(door_access.FIELD, []) != self.rooms.get(key, {}).get(door_access.FIELD, []):
                        door_access.sensors(room)
                    mop_sequence.toilet(room)
                    profiles.profile(room)
                    model.separate_intervals(room)
                    if any(room.get(field) != self.rooms.get(key, {}).get(field) for field in usage.DEFAULTS):
                        usage.validate(room)
            except ValueError as exc:
                raise HomeAssistantError('Invalid cleaning profile') from exc
            for key, config in rooms.items():
                update = config.get('interval_update')
                if (isinstance(update, dict) and 'previous_hours' in update
                        and update != self.rooms.get(key, {}).get('interval_update')):
                    actual = self.state['rooms'].get(key, {}).get('interval', 0)
                    if actual != update['previous_hours'] and actual != update['hours']:
                        raise HomeAssistantError('Cleaning interval changed while editing; reopen the dialog')
            for key, old in self.rooms.items():
                if key not in rooms:
                    if not room_config.can_remove(self.state, key):
                        raise HomeAssistantError('Room has unresolved work')
                elif ((key in immediate.requests(self.state) or any(item.get('key') == key for item in immediate.interruptions(self.state).values()))
                      and room_config.mappings(old) != room_config.mappings(rooms[key])):
                    raise HomeAssistantError('Cancel the immediate request before changing its assignment')
                elif (model.special(self.state['rooms'][key]['pending']) and
                      (profiles.profile(old) != profiles.profile(rooms[key]) or
                       model.separate_intervals(old) != model.separate_intervals(rooms[key]))):
                    raise HomeAssistantError('Cancel or complete the specialized queued request before changing its profile or schedule')
                elif ((room_config.mappings(old) != room_config.mappings(rooms[key])
                       or profiles.profile(old) != profiles.profile(rooms[key]))
                      and model.in_flight(self.state, key)):
                    raise HomeAssistantError('Room has an active batch')
            if set(mop_sequence.records(self.state)) - {item['vacuum'] for room in rooms.values() for item in room_config.mappings(room)}:
                raise HomeAssistantError('Restore the original robot cleaning sequence before removing its assignment')
            if (set(rooms) - set(self.rooms)) & set(self.state['rooms']):
                raise HomeAssistantError('Archived room ID cannot be reused')
            if room_config.conflicts(rooms):
                raise HomeAssistantError('Duplicate segment mapping')
            self.configuration_pending = True

    async def cancel(self, key):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        def cancel_request(state):
            state.get('immediate_requests', {}).pop(key, None)
            model.cancel(state, key, utcnow())
        await self.mutate(cancel_request)

    async def interval(self, key, hours):
        if (key not in self.rooms or isinstance(hours, bool)
                or not isinstance(hours, (int, float))
                or not 0 <= hours <= 720 or int(hours) != hours):
            raise HomeAssistantError('Invalid room or interval')
        await self.mutate(lambda state: state['rooms'][key].update(interval=int(hours)))

    async def enable(self, enabled):
        await self.mutate(lambda state: state.update(enabled=enabled))

    async def resolve(self, robot, batch_id, successful):
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                raise HomeAssistantError(f'{NAME} is unloading or being configured')
            robot_state = self.hass.states.get(robot)
            if not robot_state or robot_state.state not in ('docked', 'idle'):
                raise HomeAssistantError('Robot must be idle or docked before resolving a batch')
            if completion.mop_change_phase(self.telemetry(robot)) is not None:
                raise HomeAssistantError('Wait for the Dreame mop change before resolving a batch')
            state = deepcopy(self.state)
            try:
                batch = state['active'].get(robot)
                if batch is None or batch['id'] != batch_id:
                    raise ValueError('Unknown or stale batch ID')
                at = utcnow()
                outcomes = room_results.manual_outcomes(batch, successful, at)
                self.resources.invalidate(state, robot)
                model.resolve(state, robot, batch_id, successful, at, outcomes=outcomes)
                state.get('completion_errors', {}).pop(robot, None)
            except ValueError as exc:
                raise HomeAssistantError(str(exc)) from exc
            previous = self.state
            await self.commit(state)
            await self.notify_failures(previous, state)
            await self.notify_completion_reviews(previous, state)

    @staticmethod
    def window_is_open(slot):
        """Use an absolute minute to distinguish repeated DST hours."""
        return dt_util.utcnow().replace(second=0, microsecond=0) == slot

    def configuration_is_current(self):
        """Avoid dispatching stale mappings during an options-flow reload."""
        return (self.rooms == self.entry.options.get('rooms', self.entry.data['rooms'])
                and self.policies == self.entry.options.get('batch_policies', {}))

    def mapping_valid(self, mapping):
        """Reject unmapped floor assignments on robots exposing numeric maps."""
        state = self.hass.states.get(mapping['vacuum'])
        if state is None or state.state in ('unknown', 'unavailable'):
            return False
        attrs = getattr(state, 'attributes', {})
        if type(attrs.get('selected_map_id')) is int or attrs.get('maps'):
            map_id = mapping.get('map_id')
            if (type(map_id) is not int or type(attrs.get('selected_map_id')) is not int
                    or attrs['selected_map_id'] != map_id):
                return False
            catalog = capabilities.map_catalog(attrs)
            if catalog:
                selected = catalog.get(map_id)
                return bool(selected and selected['name'] == attrs.get('selected_map')
                            and mapping['segment'] in selected['segments'])
            if attrs.get('maps'):
                return False  # Malformed catalogue is not a legacy device.
            # Older firmware may expose the selected ID but not a full catalogue.
            name, segments = room_config.discovered_segments(attrs)
            return bool(name and name == mapping.get('map_name') and mapping['segment'] in segments)
        if not mapping.get('map_name'):
            # A legacy robot with no map metadata retains manual segment support.
            return not attrs.get('rooms') and 'map_id' not in mapping
        name, segments = room_config.discovered_segments(attrs)
        return (name == mapping['map_name'] and mapping['segment'] in segments
                and 'map_id' not in mapping)

    def telemetry(self, robot):
        reader = getattr(self.adapter, 'telemetry', None)
        return reader(robot) if reader else {}

    def robot_health_snapshot(self, robot):
        reader = getattr(self.adapter, 'health_snapshot', None)
        return reader(robot) if callable(reader) else self.telemetry(robot)

    def robot_capabilities(self):
        result = {}
        for robot in sorted({item['vacuum'] for room in self.rooms.values()
                             for item in room_config.mappings(room)}):
            state = self.hass.states.get(robot)
            attrs = getattr(state, 'attributes', {})
            snapshot = self.telemetry(robot)
            result[robot] = {
                'available': bool(state and state.state not in ('unknown', 'unavailable')),
                'selected_map_id': attrs.get('selected_map_id'),
                'maps': capabilities.map_catalog(attrs),
                'shortcut_profiles': capabilities.shortcut_profiles(attrs),
                'segment_attributes': {key: attrs.get(key) is not None for key in
                    ('active_segments', 'completed_segments', 'skipped_segments')},
                'history_available': isinstance(snapshot.get('history'), dict),
                'settings': {key: value for key, value in snapshot.items() if key in
                    ('error', 'battery', 'wash_frequency', 'wash_area', 'wash_time',
                     'clean_water', 'dirty_water', 'detergent', 'cleaning_mode', 'customized_cleaning',
                     'cleaning_mode_options', 'wash_frequency_options', 'wash_area_range', 'wash_time_range',
                     'health_category', 'problem_type', 'problem_code', 'error_value')},
            }
        return result

    async def monitor(self, now, *, only_robot=None):
        """Reconcile results, then advance explicit requests and safe continuations."""
        async with self.lock:
            if (self.hass.state is not CoreState.running or self.closing
                    or self.configuration_pending or not self.configuration_is_current()):
                return
            now = dt_util.utcnow()  # refresh after lock; history may have arrived while waiting
            state = deepcopy(self.state)
            self.usage.sample(state, now)
            completed_robots = set()
            for robot in list(immediate.interruptions(state)):
                if only_robot is None or robot == only_robot:
                    immediate.reconcile(self, state, robot, self.telemetry(robot), utcnow())
            for robot, batch in list(state['active'].items()):
                if robot in immediate.interruptions(state):
                    continue
                if only_robot is not None and robot != only_robot:
                    continue
                if 'resumed_at' in batch and batch['resumed_at'] is None:
                    batch['resumed_at'] = now.isoformat()
                evidence = batch.get('evidence') or {}
                if not isinstance(evidence, dict):
                    evidence = batch['evidence'] = {'invalid': True, 'review': 'invalid_evidence'}
                was_invalid = evidence.get('invalid', False)
                if completion.startup_pending(batch, now.isoformat()):
                    continue
                snapshot = self.telemetry(robot)
                self.resources.observe(batch, robot, snapshot)
                successful = completion.evaluate(batch, snapshot, now.isoformat())
                if batch.get('evidence', {}).get('delivery_confirmed_by_observation'):
                    issue = state.get('start_errors', {}).get(robot, {})
                    if issue.get('batch_id') == batch['id'] and issue.get('code') == 'dispatch_uncertain':
                        state['start_errors'].pop(robot, None)
                    for key in batch['jobs']:
                        state.get('immediate_requests', {}).pop(key, None)
                try:
                    if (evidence.get('matched') and snapshot.get('state') == 'cleaning'
                            and completion.segment_set(snapshot.get('active_segments')) ==
                            {job['segment'] for job in batch['jobs'].values()}):
                        room_learning.refresh_modes(self, robot, batch, snapshot)
                    room_learning.observe_phase(batch, snapshot, now)
                    room_learning.observe_counters(batch, snapshot, now)
                except Exception:
                    _LOGGER.exception('Unable to observe room learning for %s', robot)
                    batch['learning_interrupted'] = True
                evidence = batch.get('evidence') or {}
                review = evidence.get('review') or batch.get('completion_review')
                if not was_invalid and review in ('non_room_task', 'non_room_history'):
                    self.record_start_error(state, robot, review,
                                            'Non-room cleaning observed; manual review required',
                                            batch['jobs'], batch)
                outcomes = evidence.pop('room_outcomes', {})
                if successful is not None:
                    at = evidence.get('confirmation_at') or utcnow()
                    if not outcomes:
                        # Legacy persisted batches may lack command metadata.
                        outcomes = room_results.manual_outcomes(batch, successful, at)
                        for outcome in outcomes.values():
                            outcome['source'] = 'dreame'
                            if outcome['result'] == 'failed':
                                outcome['code'] = 'not_completed'
                    try:
                        issue = room_learning.record(state, self.rooms, robot, batch, snapshot, successful, now)
                        if issue:
                            for key in successful:
                                state['rooms'][key]['room_learning_issue'] = issue
                        for key in set(batch['jobs']) - set(successful):
                            state['rooms'][key]['room_learning_issue'] = 'unverified_completion'
                        phase = room_learning.phase_summary(batch)
                        if phase is not None:
                            state.setdefault('last_observed_phases', {})[robot] = phase
                    except Exception:
                        _LOGGER.exception('Unable to save optional room learning for %s', robot)
                    self.resources.finish(state, robot, batch, snapshot, successful, now)
                    model.resolve(state, robot, batch['id'], successful, at, outcomes=outcomes)
                    if set(successful) == set(batch['jobs']):
                        completed_robots.add(robot)
                    state.get('completion_errors', {}).pop(robot, None)
                    continue
                if outcomes and not evidence.get('invalid'):
                    model.resolve(state, robot, batch['id'],
                                  [key for key, item in outcomes.items() if item['result'] == 'success'],
                                  utcnow(), outcomes=outcomes, partial=True)
                    if robot not in state['active']:
                        self.resources.invalidate(state, robot)
                        state.get('completion_errors', {}).pop(robot, None)
                        continue
                # No positive inference from an expired or ambiguous command.
                # Release only after continuous explicit terminal observations.
                at = utcnow()
                if batch_recovery.observe(batch, snapshot, at):
                    retry = batch_recovery.retry_outcomes(batch, at)
                    for key in retry:
                        state['rooms'][key]['room_learning_issue'] = 'unverified_completion'
                    self.resources.invalidate(state, robot)
                    self.record_completion_error(state, robot, 'completion_unconfirmed', batch, snapshot)
                    issue = state['completion_errors'][robot]
                    issue.update(recovered=True, original_code=review or 'completion_unconfirmed')
                    model.resolve(state, robot, batch['id'], [], at, outcomes=retry)
                    continue
                stalled = batch_recovery.stalled_wait(batch, snapshot, at)
                if completion.informational_wait(batch) and not stalled:
                    # Ordinary station/history waits are not errors. A prior
                    # error for this batch is no longer current.
                    previous_issue = state.get('completion_errors', {}).get(robot, {})
                    if previous_issue.get('batch_id') == batch['id']:
                        state['completion_errors'].pop(robot, None)
                    continue
                if stalled or (completion.terminal_state(snapshot) and
                      (evidence.get('invalid') or review not in (None, 'recovery_pending')
                       or batch.get('status') == 'uncertain')):
                    code = ('undocked_completion_stalled' if stalled and batch_recovery.undocked_stall(snapshot)
                            else 'completion_telemetry_stalled' if stalled else (review or 'dispatch_uncertain'))
                    self.record_completion_error(state, robot, code, batch, snapshot)
                    # Notify once when a stale unresolved batch prevents unrelated
                    # waiting work for this robot. Ordinary brief history delays
                    # do not warrant a persistent notification.
                    if (batch_recovery.old_enough(batch, at) and
                            any(room.get('pending') and not model.in_flight(state, key)
                                and any(item['vacuum'] == robot for item in room_config.mappings(self.rooms[key]))
                                for key, room in state['rooms'].items() if key in self.rooms)):
                        state['completion_errors'][robot]['blocked_queue'] = True
            for robot in self.assigned_robots():
                if only_robot is not None and robot != only_robot:
                    continue
                if (robot in self.state['active'] or robot in state['active']
                        or robot in immediate.reserved_robots(state, self)):
                    self.external_learning.forget(robot)
                    continue
                try:
                    self.external_learning.observe(state, self.rooms, robot, self.telemetry(robot), now)
                except Exception:
                    self.external_learning.forget(robot)
                    _LOGGER.exception('Unable to observe external room learning for %s', robot)
            self.resources.poll(state, now, only_robot)
            if state != self.state:
                previous = self.state
                await self.commit(state)
                await self.notify_failures(previous, state)
                await self.notify_completion_reviews(previous, state)
                await self.resources.notify(previous, state)
            else:
                # Refresh read-only capability and station diagnostics as well.
                async_dispatcher_send(self.hass, self.signal)
            await mop_sequence.restore(self, only_robot)
            await immediate.advance(self, utcnow(), only_robot)
            await self.advance_manual_queue(only_robot)
            # This intent is deliberately runtime-only. On restart the normal
            # quarter-hour scheduler is the safe fallback, not a catch-up send.
            self._continuations.update(completed_robots)
            await self.advance_continuations(only_robot)

    async def advance_continuations(self, only_robot=None):
        """One automatic planning attempt after a fully confirmed batch.

        Use the automatic dispatch path (not manual bypass). No due collection,
        no repeated attempts on a rejected plan, and no release of reservations.
        Caller holds the lock. The regular scheduler remains the fallback.
        """
        if not self.state['enabled']:
            self._continuations.clear()
            return
        for robot in sorted(self._continuations):
            if only_robot is not None and robot != only_robot:
                continue
            if (self.closing or self.configuration_pending or not self.configuration_is_current()
                    or self.hass.state is not CoreState.running):
                return
            if (robot in self.state['active'] or robot in immediate.reserved_robots(self.state, self)
                    or not any(room.get('pending') and key in self.rooms
                               and any(item['vacuum'] == robot for item in room_config.mappings(self.rooms[key]))
                               for key, room in self.state['rooms'].items())):
                self._continuations.discard(robot)
                continue
            if (robot in mop_sequence.records(self.state) or self.telemetry(robot).get('docked') is not True
                    or not self.adapter.immediate_ready(robot)):
                continue
            self._continuations.discard(robot)
            slot = dt_util.utcnow().replace(second=0, microsecond=0)
            await self.dispatch(slot=slot, only_robot=robot, continuation=True)

    async def notify_completion_reviews(self, previous, state):
        """One notification per blocked batch, updated after safe release."""
        current = state.get('completion_errors', {})
        for robot, old in previous.get('completion_errors', {}).items():
            if (old.get('blocked_queue') or old.get('recovered')) and old.get('batch_id') != current.get(robot, {}).get('batch_id'):
                try:
                    for notification_id in (f'{DOMAIN}_{self.entry.entry_id}_{old["batch_id"]}',
                                            f'{DOMAIN}_{self.entry.entry_id}_{robot}_completion'):
                        await self.hass.services.async_call('persistent_notification', 'dismiss', {
                            'notification_id': notification_id
                        }, blocking=False)
                except Exception:
                    _LOGGER.exception('Unable to dismiss resolved completion review: %s', robot)
        for robot, issue in state.get('completion_errors', {}).items():
            old = previous.get('completion_errors', {}).get(robot, {})
            same = old.get('batch_id') == issue.get('batch_id')
            recovered = issue.get('recovered') is True
            if recovered:
                if same and old.get('recovered'):
                    continue
            elif not issue.get('blocked_queue') or (same and old.get('blocked_queue')
                    and old.get('code') == issue.get('code')):
                continue
            try:
                language = getattr(getattr(self.hass, 'config', None), 'language', 'en')
                names = ', '.join(self.rooms[key].get('name', key) for key in issue['rooms'])
                if recovered:
                    message = describe(issue, language)
                else:
                    prefix = ('Warteliste durch ungeklärten Auftrag blockiert.'
                              if str(language).lower().startswith('de') else
                              'Queue blocked by an unresolved cleaning batch.')
                    message = f'{prefix} {describe(issue, language)}'
                await self.hass.services.async_call('persistent_notification', 'create', {
                    'notification_id': f'{DOMAIN}_{self.entry.entry_id}_{robot}_completion',
                    'title': NAME,
                    'message': f'{robot}: {message} {names}',
                }, blocking=False)
            except Exception:
                _LOGGER.exception('Unable to notify about completion review: %s', robot)

    async def notify_failures(self, previous, state):
        """Optional HA persistent notification once per failure streak.

        Notification errors must not undo a durably confirmed room outcome.
        The room's failure count remains available for automations.
        """
        for key, config in self.rooms.items():
            threshold = room_timing.validate(config)['failure_threshold']
            count = state['rooms'][key].get('consecutive_failures', 0)
            old = previous['rooms'][key].get('consecutive_failures', 0)
            if not threshold or not old < threshold <= count:
                continue
            try:
                language = getattr(getattr(self.hass, 'config', None), 'language', 'en')
                issue = state['rooms'][key]['last_failure']
                name = config.get('name', key)
                text = (f'{name}: {count} fehlgeschlagene Reinigungsversuche.'
                        if str(language).lower().startswith('de') else
                        f'{name}: {count} unsuccessful cleaning attempts.')
                await self.hass.services.async_call('persistent_notification', 'create', {
                    'notification_id': f'{DOMAIN}_{self.entry.entry_id}_{key}',
                    'title': NAME,
                    'message': f'{text} {describe(issue, language)}',
                }, blocking=False)
            except Exception:
                _LOGGER.exception('Unable to notify about repeated cleaning failures: %s', key)

    def record_completion_error(self, state, robot, code, batch, snapshot=None):
        errors = state.setdefault('completion_errors', {})
        previous = errors.get(robot, {})
        unresolved = [key for key in batch['jobs'] if key not in batch.get('settled', {})]
        if (previous.get('code') == code and previous.get('batch_id') == batch['id']
                and previous.get('rooms') == unresolved):
            return
        errors[robot] = {'at': utcnow(), 'code': code, 'batch_id': batch['id'],
                         'rooms': unresolved,
                         'segments': [batch['jobs'][key]['segment'] for key in unresolved]}
        if previous.get('batch_id') == batch['id'] and previous.get('blocked_queue'):
            errors[robot]['blocked_queue'] = True
        observed = (batch.get('evidence') or {}).get('observed_segments')
        if completion.segment_set(observed) is not None:
            errors[robot]['observed_segments'] = list(observed)
        if snapshot is not None:
            # Keep diagnostics bounded; never dump the full history or map.
            detail = {}
            for key in ('state', 'robot_state', 'task_type', 'task_status', 'error', 'health_category', 'problem_type', 'problem_code', 'wash_status', 'empty_status', 'count', 'docked'):
                value = snapshot.get(key)
                if (type(value) is bool or type(value) is int and 0 <= value <= 10**12
                        or isinstance(value, str) and len(value) <= 80):
                    detail[key] = value
            detail['busy_flags'] = [key for key in completion.BUSY_FLAGS if snapshot.get(key) is True]
            detail['review'] = (batch.get('evidence') or {}).get('review')
            history = completion.history_entries(snapshot)
            if history:
                latest = max(history, key=lambda row: row['timestamp'])
                detail['latest_history'] = {'timestamp': latest['timestamp'],
                    'completed': latest.get('completed') if type(latest.get('completed')) is bool else None,
                    'interrupted': completion.history_interrupted(latest)}
            errors[robot]['telemetry'] = detail
        _LOGGER.warning('Cleaning completion %s: %s; batch=%s; telemetry=%s',
                        robot, code, batch['id'], errors[robot].get('telemetry', {}))

    async def tick(self, now):
        # One persisted automatic dispatch window; no catch-up on restart.
        async with self.lock:
            slot = now.replace(second=0, microsecond=0).astimezone(timezone.utc)
            if (self.hass.state is not CoreState.running or self.closing
                    or self.configuration_pending or not self.configuration_is_current()
                    or now.minute not in DISPATCH_MINUTES or not self.window_is_open(slot)):
                return
            last_slot = self.state['last_slot']
            if last_slot and datetime.fromisoformat(last_slot) >= slot:
                return
            state = deepcopy(self.state)
            state['last_slot'] = now.isoformat(timespec='minutes')
            at = dt_util.utcnow()
            self.usage.sample(state, at)
            model.collect_due(state, self.rooms, at.isoformat())
            await self.commit(state)
            await immediate.advance(self, utcnow())
            await self.advance_manual_queue()
            if not self.state['enabled']:
                return
            await self.dispatch(slot=slot)

    async def clean_now(self, robot=None):
        """Dispatch current pending requests, without generating new work."""
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                raise HomeAssistantError(f'{NAME} is unloading or being configured')
            if robot is not None and robot not in self.assigned_robots():
                raise HomeAssistantError('Unknown assigned robot')
            state = deepcopy(self.state)
            manual_queue.request(state, self.rooms, robot)
            # A deliberate button press permits a new attempt after a known interface rejection.
            for target in self.assigned_robots():
                if robot is None or robot == target:
                    state.get('dispatch_cooldowns', {}).pop(target, None)
            if state != self.state:
                await self.commit(state)
            await self.advance_manual_queue(robot, report=True)

    async def advance_manual_queue(self, only_robot=None, *, report=False):
        """Drain only the captured request IDs; an attempted job is never auto-retried here."""
        intents = manual_queue.valid(self.state, self.rooms)
        if intents != self.state.get('manual_queue', {}):
            state = deepcopy(self.state)
            state['manual_queue'] = intents
            await self.commit(state)
        if (not intents or self.hass.state is not CoreState.running or self.closing
                or self.configuration_pending or not self.configuration_is_current()):
            return
        for robot in self.assigned_robots():
            if only_robot is not None and robot != only_robot:
                continue
            intents = manual_queue.valid(self.state, self.rooms)
            keys = set()
            for key, intent in intents.items():
                if not door_access.room_permits(self, key):
                    continue
                target = intent.get('robot')
                if target is None:
                    target = next((mapping['vacuum'] for mapping in room_config.mappings(self.rooms[key])
                                   if self.mapping_valid(mapping) and (mapping['vacuum'] in self.state['active']
                                        or self.adapter.immediate_ready(mapping['vacuum']))), None)
                if target == robot and (report or manual_queue.attempt_allowed(intent, utcnow())):
                    keys.add(key)
            if not keys or robot in self.state['active'] or robot in immediate.reserved_robots(self.state, self):
                continue
            if not dispatch_recovery.retry_allowed(self.state.get('dispatch_cooldowns', {}).get(robot, {}), utcnow()):
                continue
            if not self.adapter.immediate_ready(robot) and not report:
                continue
            if not report and not any(self.mapping_valid(mapping) for key in keys
                                      for mapping in room_config.mappings(self.rooms[key]) if mapping['vacuum'] == robot):
                continue
            deferred = await self.dispatch(only_robot=robot, only_rooms=keys, drain=True)
            if robot not in self.state['active']:
                # Preparation may fail before reservation; do not spin on bad settings.
                state = deepcopy(self.state)
                for key in (keys - (deferred or set())) & set(manual_queue.valid(state, self.rooms)):
                    if door_access.room_permits(self, key):
                        state['manual_queue'][key]['last_attempt'] = utcnow()
                if state != self.state:
                    await self.commit(state)

    def enqueue_override(self, state, key, changes, urgent=False):
        """Queue a validated one-time profile, without replacing incompatible work."""
        if model.in_flight(state, key) or not room_config.mappings(self.rooms[key]):
            raise HomeAssistantError('One-time profile requires an assigned room without an active batch')
        try:
            values = profiles.override(self.rooms[key], changes)
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc
        pending = state['rooms'][key]['pending']
        if pending and (pending.get('tasks') or
                        ('profile_override' in pending and pending['profile_override'] != values)):
            raise HomeAssistantError('Cancel the incompatible queued request first')
        model.request(state, key, utcnow(), urgent)
        state['rooms'][key]['pending']['profile_override'] = values

    def check_manual(self):
        if (self.closing or self.configuration_pending or not self.configuration_is_current()
                or self.hass.state is CoreState.stopping):
            raise HomeAssistantError(f'{NAME} is unloading or being configured')

    async def clean_room_now(self, key, override=None):
        """Persist a priority intent without interrupting an existing cleaning."""
        async with self.lock:
            self.check_manual()
            if key not in self.rooms or not room_config.mappings(self.rooms[key]):
                raise HomeAssistantError('Unknown room or missing robot assignment')
            robot = immediate.chosen_robot(self, key)
            if model.unresolved(self.state, key):
                if override is not None:
                    raise HomeAssistantError('Room already has an active batch')
                return
            state = deepcopy(self.state)
            pending = state['rooms'][key]['pending']
            if override is not None:
                self.enqueue_override(state, key, override)
            elif not model.in_flight(state, key) and (not pending or 'profile_override' not in pending):
                model.request(state, key, utcnow())
            intents = state.setdefault('immediate_requests', {})
            if key not in intents:
                intents[key] = {'at': utcnow(), 'robot': robot}
                state['rooms'][key]['last_request'] = utcnow()
            else:
                intents[key].pop('source', None)
                # An explicit manual retry (like a fresh priority scan)
                # rearms the suspended request. Monitor ticks cannot do this.
                intents[key].pop('start_failure', None)
                robot = intents[key]['robot']
            if state != self.state:
                await self.commit(state)
            await immediate.advance(self, utcnow(), robot)

    async def clean_all_now(self):
        """Queue all enabled assigned rooms, excluding rooms already active."""
        async with self.lock:
            self.check_manual()
            state = deepcopy(self.state)
            for key, room in self.rooms.items():
                if (not model.room_enabled(state, key) or model.in_flight(state, key)
                        or not room_config.mappings(room)):
                    continue
                if 'profile_override' not in (state['rooms'][key]['pending'] or {}):
                    model.request(state, key, utcnow())
                state['rooms'][key]['last_request'] = utcnow()
            if state != self.state:
                await self.commit(state)
            await immediate.advance(self, utcnow())
            await self.dispatch()

    def room_start_allowed(self, key, *, manual=False):
        try:
            config = self.rooms[key]
            now = dt_util.utcnow()
            # Unrestricted legacy rooms need no timezone lookup.
            tz = getattr(getattr(self.hass, 'config', None), 'time_zone', 'UTC')
            return (room_timing.window_allows(config, now, tz, manual=manual)
                    and room_timing.retry_allows(self.state['rooms'][key], config, now))
        except (ValueError, ZoneInfoNotFoundError, AttributeError, TypeError, OverflowError):
            _LOGGER.error('Invalid room timing for %s; skipping', key)
            return False

    def start_allowed(self, robot):
        """Apply the local start window to every dispatch, including manual."""
        try:
            policy = optimizer.policy_for(self.policies, robot)
            if not policy['window_enabled']:
                return True
            return windows.allows(policy, dt_util.utcnow(), self.hass.config.time_zone)
        except (ValueError, ZoneInfoNotFoundError, AttributeError, TypeError):
            _LOGGER.error('Invalid cleaning window for %s; skipping', robot)
            return False

    def assigned_robots(self):
        return sorted({mapping['vacuum'] for room in self.rooms.values()
                       for mapping in room_config.mappings(room)})

    def readiness_detail(self, robot):
        reader = getattr(self.adapter, 'readiness_issue', None)
        return (reader(robot) if reader else None) or 'Robot readiness changed'

    def record_start_error(self, state, robot, code, detail, keys, batch=None):
        """Store actionable, bounded diagnostics without persisting vendor exceptions."""
        error = {'at': utcnow(), 'code': code, 'detail': detail, 'rooms': list(keys)}
        if batch is not None:
            error['batch_id'] = batch['id']
            error['segments'] = [job['segment'] for job in batch['jobs'].values()]
            if 'map_ids' in batch:
                error['map_ids'] = list(batch['map_ids'])
        state.setdefault('start_errors', {})[robot] = error
        immediate.suspend_failed(state, robot, error)
        _LOGGER.warning('Cleaning dispatch %s: %s (%s); rooms=%s', robot, code, detail, list(keys))

    async def prepare_profiles(self, robot, rooms, guard):
        """Prepare a group; isolate only identifiable room-level profile failures.

        Return executable rooms, failed segments, warnings and exact registry
        targets. No cleaning command is issued here. The caller must persist a
        reduced reservation before any physical start.
        """
        policy = optimizer.policy_for(self.policies, robot)
        if not any(profiles.explicit(room) for room in rooms):
            return rooms, {}, [], None
        if any(type(room.get('map_id')) is not int for room in rooms):
            raise ProfileError('Room profiles require explicit numeric map identity')
        for room in rooms:
            room['_strict_route'] = policy['strict_route']
        if policy['auto_customized']:
            await self.room_profiles.ensure_customized(robot, guard)
        try:
            result = await self.room_profiles.apply(robot, rooms, guard)
        except RoomSettingError:
            if len(rooms) == 1 or not guard():
                raise
        else:
            if not self.room_profiles.confirmed(robot, rooms):
                return [], {}, [], None
            return (rooms, {}, result.get('warnings', []) if isinstance(result, dict) else [],
                    result.get('signature') if isinstance(result, dict) else None)
        # A known profile error in a group can be isolated, provided every
        # robot-wide guard still holds. Do not retry a command; none was sent.
        good, failed, warnings, signatures = [], {}, [], []
        have_signature = False
        for room in rooms:
            if not guard():
                raise ProfileError('Dispatch guard failed while isolating room profiles')
            try:
                if profiles.explicit(room):
                    result = await self.room_profiles.apply(robot, [room], guard)
                    if not self.room_profiles.confirmed(robot, [room]):
                        raise ProfileError('Final profile verification failed')
                    if isinstance(result, dict):
                        have_signature = True
                        warnings.extend(result.get('warnings', []))
                        signatures.extend(result.get('signature', []))
                good.append(room)
            except RoomSettingError as exc:
                failed[room['segment']] = str(exc)[:240]
        if not guard():
            raise ProfileError('Dispatch guard failed after isolating room profiles')
        if good and any(profiles.explicit(room) for room in good):
            if not self.room_profiles.confirmed(robot, good):
                raise ProfileError('Final profile verification failed after isolation')
            if have_signature and self.room_profiles.plan(robot, good) != signatures:
                raise ProfileError('Room entity changed during isolated preparation')
        return good, failed, warnings, signatures if have_signature else None

    def reduce_reservation(self, state, robot, failed, before_reservation):
        """Restore only unsent excluded jobs; preserve queue age and overrides."""
        batch = state['active'][robot]
        for key in list(batch['jobs']):
            job = batch['jobs'][key]
            if job['segment'] not in failed:
                continue
            if key in batch['early_rooms']:
                state['rooms'][key] = deepcopy(before_reservation['rooms'][key])
                batch['early_rooms'].remove(key)
            else:
                state['rooms'][key]['pending'] = {field: value for field, value in job.items()
                                                  if field not in ('segment', 'executed_mode')}
            del batch['jobs'][key]
        return batch

    def rollback_unsent(self, state, robot, batch, before_reservation, code):
        """Restore requests after a proven pre-service cancellation."""
        model.resolve(state, robot, batch['id'], [], utcnow())
        for key in batch['early_rooms']:
            state['rooms'][key] = before_reservation['rooms'][key]
        if code in door_access.BLOCKERS:
            # Manual intents were consumed at reservation time, but no cleaning
            # command was attempted. Preserve their original request identities.
            previous = before_reservation.get('manual_queue', {})
            for key in batch['jobs']:
                if key in previous:
                    state.setdefault('manual_queue', {})[key] = deepcopy(previous[key])

    async def dispatch(self, *, slot=None, only_robot=None, only_rooms=None, force=False, drain=False, continuation=False):
        """Shared dispatch path; caller must hold the coordinator lock."""
        await mop_sequence.restore(self, only_robot)
        # Last collection decision is observational, not a persisted reservation.
        collection = getattr(self, '_collection_waits', {})
        self._collection_waits = collection
        for key in list(collection):
            if key not in self.rooms or ((only_rooms is None or key in only_rooms)
                    and (only_robot is None or any(item['vacuum'] == only_robot
                         for item in room_config.mappings(self.rooms[key])))):
                collection.pop(key, None)
        # Freeze one deterministic assignment per room for this window.
        for robot, segment in sorted(room_config.conflicts(self.rooms)):
            _LOGGER.error('Duplicate segment mapping for %s (%s); skipping', robot, segment)
        planning_state = self.state
        if force:
            if only_robot is None or only_rooms is None or len(only_rooms) != 1:
                raise ValueError('Immediate dispatch requires exactly one robot and room')
            planning_state = deepcopy(self.state)
            for key in only_rooms:
                planning_state['rooms'][key]['enabled'] = True
        if continuation:
            if slot is None or only_robot is None or force or drain:
                raise ValueError('Continuation requires an automatic single-robot dispatch')

            def ready(robot):
                return (self.telemetry(robot).get('docked') is True
                        and self.adapter.immediate_ready(robot))
        else:
            ready = getattr(self.adapter, 'immediate_ready', self.adapter.ready) if force or drain else self.adapter.ready
        def permitted(robot):
            return dispatch_recovery.retry_allowed(self.state.get('dispatch_cooldowns', {}).get(robot, {}), utcnow())
        effective = room_config.effective_rooms(
            self.rooms, planning_state, ready,
            lambda mapping: (force and mapping['vacuum'] == only_robot or not force
                             and mapping['vacuum'] not in immediate.reserved_robots(self.state, self)
                             and (drain or self.start_allowed(mapping['vacuum'])))
                            and (not drain or mapping['vacuum'] == only_robot)
                            and permitted(mapping['vacuum'])
                            and mapping['vacuum'] not in mop_sequence.records(self.state)
                            and self.mapping_valid(mapping))
        if not force:
            for key in immediate.requests(self.state):
                if key in effective:
                    effective[key].update(vacuum='', segment=0)
            if not drain:
                for key in manual_queue.valid(self.state, self.rooms):
                    effective[key].update(vacuum='', segment=0)
        # Door access applies to every dispatch path and to all speculative
        # candidates. A closed door is a queue condition, not a start failure.
        door_deferred = {key for key in effective if not door_access.room_permits(self, key)}
        for key in door_deferred:
            effective[key] = {**effective[key], 'vacuum': '', 'segment': 0}
        # Filter before planning, including speculative lookahead candidates.
        # Only the explicit single-room action may opt out of its room window.
        manual_room = slot is None and only_rooms is not None and len(only_rooms) == 1
        future_rooms = dict(effective)
        allowed = {key for key in effective if key not in door_deferred
                   and (((force or drain) and key in only_rooms) or self.room_start_allowed(
                       key, manual=manual_room and key in only_rooms))}
        for key in set(effective) - allowed:
            effective[key] = {**effective[key], 'vacuum': '', 'segment': 0}
        # Report rooms that could not even reach batch planning, without
        # mutating or discarding their pending requests.
        blocked = deepcopy(self.state)
        diagnostic_rooms = allowed if only_rooms is None else allowed & only_rooms
        if not force:
            diagnostic_rooms = diagnostic_rooms - set(immediate.requests(self.state))
        reasons = dispatch_diagnostics.blocked_requests(
            self.rooms, self.state, effective, (lambda robot: True) if drain else self.start_allowed, self.mapping_valid,
            only_robot=only_robot, only_rooms=diagnostic_rooms)
        for (robot, code, detail), keys in reasons.items():
            if not permitted(robot):
                continue
            if code == 'robot_not_ready':
                detail = self.readiness_detail(robot)
            self.record_start_error(blocked, robot, code, detail, keys)
        if blocked != self.state:
            await self.commit(blocked)
        for robot, keys in model.groups(planning_state, effective).items():
            if only_robot is not None and robot != only_robot:
                continue
            if only_rooms is not None:
                keys = [key for key in keys if key in only_rooms]
            if not keys:
                continue
            if (self.closing or self.configuration_pending
                    or self.hass.state is CoreState.stopping
                    or not self.configuration_is_current()):
                break
            # Earlier groups and storage writes can yield to updated contacts.
            newly_blocked = {key for key in effective if not door_access.room_permits(self, key)}
            door_deferred.update(newly_blocked)
            for key in newly_blocked:
                effective[key] = {**effective[key], 'vacuum': '', 'segment': 0}
                future_rooms[key] = {**future_rooms[key], 'vacuum': '', 'segment': 0}
            keys = [key for key in keys if key not in newly_blocked]
            if not keys:
                continue
            if slot is not None and not self.window_is_open(slot):
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'dispatch_minute_expired',
                                        'Scheduled dispatch minute elapsed before reservation', keys)
                await self.commit(state)
                continue
            window_open = force or drain or self.start_allowed(robot)
            if not window_open or not ready(robot):
                state = deepcopy(self.state)
                code = 'robot_not_ready' if window_open else 'outside_window'
                detail = self.readiness_detail(robot) if window_open else 'Cleaning start window is closed'
                self.record_start_error(state, robot, code, detail, keys)
                await self.commit(state)
                continue
            mapped_segments = [room['segment'] for room in effective.values()
                               if room['vacuum'] == robot]
            if len(set(mapped_segments)) != len(mapped_segments):
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'duplicate_mapping', 'Duplicate effective segment assignment', keys)
                await self.commit(state)
                continue
            requested_at = utcnow()
            try:
                plan, mop_type, unavailable = mop_batches.plan_for_robot(
                    self, robot, effective, future_rooms, keys, requested_at,
                    manual=slot is None, force=force)
            except ValueError:
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'invalid_policy', 'Invalid batch policy', keys)
                await self.commit(state)
                continue
            if unavailable:
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'mop_assignment_unavailable',
                                        'Dreame room mop assignment or selected map is unavailable', unavailable)
                await self.commit(state)
            if not plan.pending:
                if not force and not drain and slot is not None:
                    for key in set(keys) - set(unavailable):
                        job = self.state['rooms'][key].get('pending')
                        if job:
                            collection[key] = {'id': job['id'], 'at': requested_at}
                    async_dispatcher_send(self.hass, self.signal)
                continue
            before_reservation = self.state
            state = deepcopy(self.state)
            for key in plan.early:
                model.request(state, key, requested_at)
            batch = model.reserve(state, effective, robot,
                                  plan.pending + plan.early, requested_at)
            try:
                selected_rooms = [profiles.for_job(effective[key], job)
                                  for key, job in batch['jobs'].items()]
                for job, room in zip(batch['jobs'].values(), selected_rooms):
                    if room.get('cleaning_mode') in model.MODE_TASKS:
                        job['executed_mode'] = room['cleaning_mode']
            except (ValueError, KeyError):
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'invalid_profile', 'Invalid queued cleaning profile', keys)
                await self.commit(state)
                continue
            segments = [job['segment'] for job in batch['jobs'].values()]
            validated = completion.segment_set(segments)
            if not validated or len(validated) != len(segments):
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'invalid_segments',
                                        'Expected unique numeric room segments', keys)
                await self.commit(state)
                continue
            batch['release_reason'] = plan.reason
            if mop_type in mop_sequence.MOP_TYPES:
                batch['mop_type'] = mop_type
            batch['early_rooms'] = list(plan.early)
            map_ids = {effective[key].get('map_id') for key in batch['jobs']}
            batch['map_ids'] = sorted(map_ids, key=str)
            if len(map_ids) == 1:
                evidence = completion.baseline(self.telemetry(robot), next(iter(map_ids)))
                if evidence is not None:
                    batch['evidence'] = evidence
            if not batch.get('evidence'):
                batch['completion_review'] = 'no_usable_baseline'
            if drain:
                manual_queue.consume(state, batch['jobs'])
            await self.commit(state)  # Durable before external side effect.
            # Saving yields control; the device may have started elsewhere.
            # No command was attempted yet, so restoring the jobs is safe.
            guard_failure = None

            def guard():
                nonlocal guard_failure
                if guard_failure is not None:
                    return False
                if self.closing or self.configuration_pending or not self.configuration_is_current():
                    guard_failure = 'configuration_changed'
                elif self.hass.state is CoreState.stopping:
                    guard_failure = 'home_assistant_stopping'
                elif (contact_blocker := door_access.first_blocker(
                        self.hass, (self.rooms[key] for key in batch['jobs']))) is not None:
                    guard_failure = contact_blocker
                    door_deferred.update(batch['jobs'])
                elif slot is not None and not self.window_is_open(slot):
                    guard_failure = 'dispatch_minute_expired'
                elif not force and not drain and not self.start_allowed(robot):
                    guard_failure = 'outside_window'
                elif not force and not drain and any(not self.room_start_allowed(key, manual=manual_room and key in only_rooms)
                         for key in batch['jobs']):
                    guard_failure = 'room_timing_closed'
                elif not ready(robot):
                    guard_failure = 'robot_not_ready'
                elif any(not self.mapping_valid(effective[key]) for key in batch['jobs']):
                    guard_failure = 'map_mismatch'
                elif (batch.get('evidence') and completion.baseline(
                        self.telemetry(robot), batch['evidence']['map_id']) != batch['evidence']):
                    guard_failure = 'telemetry_changed'
                else:
                    return True
                return False

            prepared = guard()
            failure_code, failure_detail = 'guard_failed', 'Dispatch safety guard failed'
            failed, warnings, signature = {}, [], None
            if prepared:
                try:
                    async with asyncio.timeout(30):
                        good, failed, warnings, signature = await self.prepare_profiles(robot, selected_rooms, guard)
                    prepared = bool(good)
                    if not prepared:
                        if failed:
                            failure_code = 'profile_preparation_failed'
                            failure_detail = '; '.join(f'{seg}: {detail}' for seg, detail in failed.items())[:240]
                        else:
                            failure_code, failure_detail = 'profile_not_confirmed', 'Final profile verification failed'
                except ProfileError as exc:
                    failure_code, failure_detail = 'profile_preparation_failed', str(exc)[:240]
                    prepared = False
                except TimeoutError:
                    failure_code, failure_detail = 'profile_timeout', 'Room profile preparation timed out'
                    prepared = False
                except Exception as exc:
                    failure_code, failure_detail = 'profile_preparation_failed', type(exc).__name__
                    _LOGGER.exception('Batch %s: room profile preparation failed; no cleaning start', batch['id'])
                    prepared = False
            if prepared and guard() and failed:
                state = deepcopy(self.state)
                excluded = {key: job for key, job in batch['jobs'].items() if job['segment'] in failed}
                excluded_batch = {**batch, 'jobs': excluded}
                self.record_start_error(state, robot, 'profile_rooms_excluded',
                                        '; '.join(f'{seg}: {detail}' for seg, detail in failed.items())[:240],
                                        excluded, excluded_batch)
                batch = self.reduce_reservation(state, robot, failed, before_reservation)
                segments = [job['segment'] for job in batch['jobs'].values()]
                selected_rooms = good
                # The reduced reservation, not the original group, must be
                # durably saved before the service is allowed to see it.
                await self.commit(state)
            elif prepared:
                selected_rooms = good
            if prepared and guard() and any(profiles.explicit(room) for room in selected_rooms):
                try:
                    prepared = self.room_profiles.confirmed(robot, selected_rooms)
                    if signature is not None:
                        prepared = prepared and self.room_profiles.plan(robot, selected_rooms) == signature
                except ProfileError as exc:
                    prepared = False
                    failure_detail = str(exc)[:240]
                except Exception as exc:
                    prepared = False
                    failure_detail = type(exc).__name__
                    _LOGGER.exception('Batch %s: final profile verification failed', batch['id'])
                if not prepared:
                    failure_code = 'profile_not_confirmed'
                    if failure_detail == 'Dispatch safety guard failed':
                        failure_detail = 'Final profile verification failed'
            if prepared and guard():
                try:
                    if not mop_sequence.matches_batch(self, robot, selected_rooms, mop_type):
                        raise ProfileError('Dreame room mop assignment changed before dispatch')
                    segments = await mop_sequence.prepare(self, robot, selected_rooms, segments, guard)
                    batch = self.state['active'][robot]
                    if not mop_sequence.matches_batch(self, robot, selected_rooms, mop_type):
                        raise ProfileError('Dreame room mop assignment changed during preparation')
                    if batch.get('mop_order') and any(profiles.explicit(room) for room in selected_rooms):
                        if not self.room_profiles.confirmed(robot, selected_rooms):
                            raise ProfileError('Room profile changed during sequence preparation')
                except Exception as exc:
                    prepared = False
                    failure_code = 'mop_sequence_not_confirmed'
                    failure_detail = str(exc)[:240] if isinstance(exc, ProfileError) else type(exc).__name__
                    batch = self.state['active'][robot]
            if not guard() or not prepared:
                state = deepcopy(self.state)
                self.rollback_unsent(state, robot, batch, before_reservation, guard_failure)
                if guard_failure not in door_access.BLOCKERS:
                    detail = (self.readiness_detail(robot) if guard_failure == 'robot_not_ready'
                              else (guard_failure or failure_detail))
                    self.record_start_error(state, robot, guard_failure or failure_code,
                                            detail, batch['jobs'], batch)
                await self.commit(state)
                await mop_sequence.restore(self, robot)
                continue
            self.external_learning.forget(robot)
            command_at = utcnow()
            learning_profiles, learning_modes, learning_passes = {}, {}, {}
            try:
                snapshot = self.telemetry(robot)
                learning_profiles, learning_modes = room_learning.capture_profiles(
                    self, robot, effective, batch, snapshot)
                learning_passes = room_learning.capture_passes(self, robot, batch)
            except Exception:
                _LOGGER.exception('Unable to capture optional learning profile for %s', robot)
            resource_batch = {}
            if self.resources.enabled(robot):
                resource_batch = deepcopy(batch)
                self.resources.begin(resource_batch, robot, self.telemetry(robot), effective)
            state = deepcopy(self.state)
            intent = state['active'][robot]
            intent.update(command_at=command_at, dispatch_service='dreame_vacuum.vacuum_clean_segment',
                          learning_profiles=learning_profiles, learning_modes=learning_modes, learning_passes=learning_passes)
            for key in ('resource_observation','resource_profile','resource_detergent','resource_interrupted'):
                if key in resource_batch:
                    intent[key] = resource_batch[key]
            await self.commit(state)
            if not guard():
                state = deepcopy(self.state)
                self.rollback_unsent(state, robot, batch, before_reservation, guard_failure)
                if guard_failure not in door_access.BLOCKERS:
                    self.record_start_error(state, robot, guard_failure or 'guard_failed',
                                            'Dispatch guard changed before service call', batch['jobs'], batch)
                await self.commit(state)
                await mop_sequence.restore(self, robot)
                continue
            _LOGGER.info('Batch %s: sending dreame_vacuum.vacuum_clean_segment to %s; map=%s segments=%s',
                         batch['id'], robot, sorted(str(value) for value in map_ids), segments)
            try:
                async with asyncio.timeout(30):
                    await self.adapter.send(robot, segments)
            except Exception as exc:
                if dispatch_recovery.signature_rejected(exc):
                    state = deepcopy(self.state)
                    at = utcnow()
                    # The known pre-call TypeError proves no cleaning ran.
                    # Keep retry/cooldown diagnostics separate from room results.
                    model.resolve(state, robot, batch['id'], [], at)
                    for key in batch['early_rooms']:
                        state['rooms'][key] = before_reservation['rooms'][key]
                    self.record_start_error(state, robot, 'dreame_signature_incompatible',
                                            'Dreame clean_segment rejects water_stain_cleaning; update Dreame', batch['jobs'], batch)
                    for key in batch['jobs']:
                        state.get('immediate_requests', {}).pop(key, None)
                    state.setdefault('dispatch_cooldowns', {})[robot] = {'code': 'dreame_signature_incompatible', 'at': at}
                    await self.commit(state)
                    await self.notify_signature_rejection(robot)
                    await mop_sequence.restore(self, robot)
                    continue
                _LOGGER.exception('Batch %s: dispatch uncertain; observing for delivery', batch['id'])
                status = 'uncertain'
                send_error = type(exc).__name__
            else:
                status = 'sent'
            had_rejection = any(self.state.get(field, {}).get(robot, {}).get('code') == 'dreame_signature_incompatible'
                                for field in ('dispatch_cooldowns', 'start_errors'))
            state = deepcopy(self.state)
            state['active'][robot].update(status=status, command_at=command_at,
                                          dispatch_service='dreame_vacuum.vacuum_clean_segment',
                                          learning_profiles=learning_profiles, learning_modes=learning_modes, learning_passes=learning_passes)
            if resource_batch:
                for key in ('resource_observation','resource_profile','resource_detergent','resource_interrupted'):
                    if key in resource_batch:
                        state['active'][robot][key] = resource_batch[key]
                if status == 'uncertain':
                    state['active'][robot]['resource_interrupted'] = True
                    self.resources.invalidate(state, robot)
            if force and status == 'sent':
                for key in batch['jobs']:
                    state.get('immediate_requests', {}).pop(key, None)
            if status == 'uncertain':
                self.record_start_error(state, robot, 'dispatch_uncertain', send_error, batch['jobs'], batch)
            else:
                state.get('dispatch_cooldowns', {}).pop(robot, None)
                if not failed and not unavailable:
                    state.get('start_errors', {}).pop(robot, None)
                if warnings:
                    state.setdefault('profile_warnings', {})[robot] = {
                        'at': command_at, 'code': 'route_not_applicable',
                        'batch_id': batch['id'], 'warnings': warnings}
                    _LOGGER.warning('Cleaning profile %s: optional routes omitted: %s', robot, warnings)
                else:
                    state.get('profile_warnings', {}).pop(robot, None)
            await self.commit(state)
            if status == 'sent' and had_rejection:
                try:
                    await self.hass.services.async_call('persistent_notification', 'dismiss', {
                        'notification_id': f'{DOMAIN}_{self.entry.entry_id}_{robot}_signature'
                    }, blocking=False)
                except Exception:
                    _LOGGER.exception('Unable to dismiss resolved Dreame interface rejection')

        return door_deferred

    async def notify_signature_rejection(self, robot):
        """Use a stable notification ID so repeated failures do not stack."""
        try:
            language = getattr(getattr(self.hass, 'config', None), 'language', 'en')
            issue = self.state.get('start_errors', {}).get(robot, {})
            await self.hass.services.async_call('persistent_notification', 'create', {
                'notification_id': f'{DOMAIN}_{self.entry.entry_id}_{robot}_signature',
                'title': NAME, 'message': f'{robot}: {describe(issue, language)}',
            }, blocking=False)
        except Exception:
            _LOGGER.exception('Unable to notify about Dreame interface rejection')
