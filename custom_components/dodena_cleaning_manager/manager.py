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
from . import model, optimizer, room_config, capabilities, completion, profiles, windows, dispatch_diagnostics
from .const import DOMAIN
from .adapters.dreame import DreameAdapter
from .adapters.room_profiles import RoomProfiles, ProfileError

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
        self.closing = False
        self.configuration_pending = False

    async def load(self):
        loaded = await self.store.async_load()
        self.state = model.new_state() if loaded is None else loaded
        next_state = deepcopy(self.state)
        # Fail closed if a config change would orphan unresolved work.
        orphaned = set(next_state['rooms']) - set(self.rooms)
        if any(not room_config.can_remove(next_state, key) for key in orphaned):
            raise HomeAssistantError('Removed room still has unresolved work')
        model.ensure_rooms(next_state, self.rooms)
        for key, room in next_state['rooms'].items():
            for field in model.ROOM_TIMESTAMPS:
                if room.get(field) is not None and model.room_timestamp(room[field]) is None:
                    _LOGGER.warning('Invalid room timestamp %s/%s; treating as unknown', key, field)
                    room[field] = None
        try:
            room_config.apply_interval_updates(next_state, self.rooms)
            for room in self.rooms.values():
                model.separate_intervals(room)
                profiles.profile(room)
        except ValueError as exc:
            raise HomeAssistantError("Invalid configured cleaning settings") from exc
        if 'start_errors' in next_state:
            valid_robots = set(self.assigned_robots()) | {'unassigned'} | set(next_state['active'])
            next_state['start_errors'] = {key: value for key, value in next_state['start_errors'].items()
                                          if key in valid_robots}
        for batch in next_state['active'].values():
            if batch['status'] == 'dispatching':
                batch['status'] = 'uncertain'
            # Unobserved activity during a restart cannot be correlated safely.
            if batch.get('evidence'):
                batch['evidence'].update(invalid=True, review='restart_during_batch')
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
            raise HomeAssistantError('Cleaning Manager storage write not verified')
        self.state = state
        async_dispatcher_send(self.hass, self.signal)

    def start(self):
        self.unsub = async_track_time_change(self.hass, self.tick, minute=30, second=0)
        self.monitor_unsub = async_track_time_change(self.hass, self.monitor, second=[15, 45])
        # Capture additional observations on robot updates; periodic sampling
        # remains the fallback for history/counter changes on other entities.
        from homeassistant.helpers.event import async_track_state_change_event
        robots = self.assigned_robots()
        if robots:
            self.state_unsub = async_track_state_change_event(self.hass, robots, self.robot_changed)

    async def robot_changed(self, event):
        robot = event.data.get('entity_id')
        if robot in self.state['active']:
            await self.monitor(dt_util.utcnow(), only_robot=robot)

    async def stop(self):
        self.closing = True
        if self.unsub:
            self.unsub()
            self.unsub = None
        if self.monitor_unsub:
            self.monitor_unsub()
            self.monitor_unsub = None
        if self.state_unsub:
            self.state_unsub()
            self.state_unsub = None
        async with self.lock:
            pass

    async def mutate(self, fn):
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                raise HomeAssistantError('Cleaning Manager is unloading or being configured')
            state = deepcopy(self.state)
            result = fn(state)
            await self.commit(state)
            return result

    async def request(self, key, urgent=False, override=None):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        if type(urgent) is not bool:
            raise HomeAssistantError('Urgency must be a boolean')
        def enqueue(state):
            if not model.room_enabled(state, key):
                raise HomeAssistantError('Room is paused')
            if override is not None:
                return self.enqueue_override(state, key, override, urgent)
            if model.special(model.active_job(state, key)):
                raise HomeAssistantError('Resolve the specialized active request first')
            if 'profile_override' in (state['rooms'][key]['pending'] or {}):
                raise HomeAssistantError('A one-time profile request is already queued')
            return model.request(state, key, utcnow(), urgent)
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
                for room in rooms.values():
                    profiles.profile(room)
                    model.separate_intervals(room)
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
                elif (model.special(self.state['rooms'][key]['pending']) and
                      (profiles.profile(old) != profiles.profile(rooms[key]) or
                       model.separate_intervals(old) != model.separate_intervals(rooms[key]))):
                    raise HomeAssistantError('Cancel or complete the specialized queued request before changing its profile or schedule')
                elif ((room_config.mappings(old) != room_config.mappings(rooms[key])
                       or profiles.profile(old) != profiles.profile(rooms[key]))
                      and model.in_flight(self.state, key)):
                    raise HomeAssistantError('Room has an active batch')
            if (set(rooms) - set(self.rooms)) & set(self.state['rooms']):
                raise HomeAssistantError('Archived room ID cannot be reused')
            if room_config.conflicts(rooms):
                raise HomeAssistantError('Duplicate segment mapping')
            self.configuration_pending = True

    async def cancel(self, key):
        if key not in self.rooms:
            raise HomeAssistantError(f'Unknown room: {key}')
        await self.mutate(lambda state: model.cancel(state, key, utcnow()))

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
                raise HomeAssistantError('Cleaning Manager is unloading or being configured')
            robot_state = self.hass.states.get(robot)
            if not robot_state or robot_state.state not in ('docked', 'idle'):
                raise HomeAssistantError('Robot must be idle or docked before resolving a batch')
            state = deepcopy(self.state)
            try:
                model.resolve(state, robot, batch_id, successful, utcnow())
            except ValueError as exc:
                raise HomeAssistantError(str(exc)) from exc
            await self.commit(state)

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
                     'cleaning_mode_options', 'wash_frequency_options', 'wash_area_range', 'wash_time_range')},
            }
        return result

    async def monitor(self, now, *, only_robot=None):
        """Only reconcile explicitly correlated results; never send a command."""
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                return
            state = deepcopy(self.state)
            for robot, batch in list(state['active'].items()):
                if (only_robot is not None and robot != only_robot) or not batch.get('evidence'):
                    continue
                was_invalid = batch['evidence'].get('invalid', False)
                successful = completion.evaluate(batch, self.telemetry(robot))
                review = batch['evidence'].get('review')
                if not was_invalid and review in ('non_room_task', 'non_room_history'):
                    self.record_start_error(state, robot, review,
                                            'Non-room cleaning observed; manual review required',
                                            batch['jobs'], batch)
                if successful is not None:
                    model.resolve(state, robot, batch['id'], successful, utcnow())
            if state != self.state:
                await self.commit(state)
            else:
                # Refresh read-only capability and station diagnostics as well.
                async_dispatcher_send(self.hass, self.signal)

    async def tick(self, now):
        # One persisted automatic dispatch window; no catch-up on restart.
        async with self.lock:
            slot = now.replace(second=0, microsecond=0).astimezone(timezone.utc)
            if (self.closing or self.configuration_pending or not self.configuration_is_current()
                    or now.minute != 30 or not self.window_is_open(slot)):
                return
            last_slot = self.state['last_slot']
            if last_slot and datetime.fromisoformat(last_slot) >= slot:
                return
            state = deepcopy(self.state)
            state['last_slot'] = now.isoformat(timespec='minutes')
            model.collect_due(state, self.rooms, utcnow())
            await self.commit(state)
            if not self.state['enabled']:
                return
            await self.dispatch(slot=slot)

    async def clean_now(self, robot=None):
        """Dispatch current pending requests, without generating new work."""
        async with self.lock:
            if self.closing or self.configuration_pending or not self.configuration_is_current():
                raise HomeAssistantError('Cleaning Manager is unloading or being configured')
            if robot is not None and robot not in self.assigned_robots():
                raise HomeAssistantError('Unknown assigned robot')
            await self.dispatch(only_robot=robot)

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
            raise HomeAssistantError('Cleaning Manager is unloading or being configured')

    async def clean_room_now(self, key, override=None):
        """Queue one room durably and dispatch only that room if possible."""
        async with self.lock:
            self.check_manual()
            if key not in self.rooms or not model.room_enabled(self.state, key):
                raise HomeAssistantError('Unknown or paused room')
            if not room_config.mappings(self.rooms[key]):
                raise HomeAssistantError('Room has no robot assignment')
            if model.in_flight(self.state, key):
                if override is not None:
                    raise HomeAssistantError('Room already has an active batch')
                return  # Repeated button presses must not queue a duplicate.
            state = deepcopy(self.state)
            pending = state['rooms'][key]['pending']
            if override is not None:
                self.enqueue_override(state, key, override)
            elif not pending or 'profile_override' not in pending:
                model.request(state, key, utcnow())
            if state != self.state:
                await self.commit(state)
            await self.dispatch(only_rooms={key})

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
            if state != self.state:
                await self.commit(state)
            await self.dispatch()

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
        _LOGGER.warning('Cleaning dispatch %s: %s (%s); rooms=%s', robot, code, detail, list(keys))

    async def dispatch(self, *, slot=None, only_robot=None, only_rooms=None):
        """Shared dispatch path; caller must hold the coordinator lock."""
        # Freeze one deterministic assignment per room for this window.
        for robot, segment in sorted(room_config.conflicts(self.rooms)):
            _LOGGER.error('Duplicate segment mapping for %s (%s); skipping', robot, segment)
        effective = room_config.effective_rooms(
            self.rooms, self.state, self.adapter.ready,
            lambda mapping: self.start_allowed(mapping['vacuum']) and self.mapping_valid(mapping))
        # Report rooms that could not even reach batch planning, without
        # mutating or discarding their pending requests.
        blocked = deepcopy(self.state)
        reasons = dispatch_diagnostics.blocked_requests(
            self.rooms, self.state, effective, self.start_allowed, self.mapping_valid,
            only_robot=only_robot, only_rooms=only_rooms)
        for (robot, code, detail), keys in reasons.items():
            self.record_start_error(blocked, robot, code, detail, keys)
        if blocked != self.state:
            await self.commit(blocked)
        for robot, keys in model.groups(self.state, effective).items():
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
            if slot is not None and not self.window_is_open(slot):
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'dispatch_minute_expired',
                                        'Scheduled dispatch minute elapsed before reservation', keys)
                await self.commit(state)
                continue
            window_open = self.start_allowed(robot)
            if not window_open or not self.adapter.ready(robot):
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
                plan = optimizer.plan_batch(self.state, effective, robot, keys,
                                            requested_at, self.policies, manual=slot is None)
            except ValueError:
                state = deepcopy(self.state)
                self.record_start_error(state, robot, 'invalid_policy', 'Invalid batch policy', keys)
                await self.commit(state)
                continue
            if not plan.pending:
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
            batch['early_rooms'] = list(plan.early)
            map_ids = {effective[key].get('map_id') for key in batch['jobs']}
            batch['map_ids'] = sorted(map_ids, key=str)
            if len(map_ids) == 1:
                evidence = completion.baseline(self.telemetry(robot), next(iter(map_ids)))
                if evidence is not None:
                    batch['evidence'] = evidence
            if not batch.get('evidence'):
                batch['completion_review'] = 'no_usable_baseline'
            await self.commit(state)  # Durable before external side effect.
            # Saving yields control; the device may have started elsewhere.
            # No command was attempted yet, so restoring the jobs is safe.
            guard_failure = None

            def guard():
                nonlocal guard_failure
                if self.closing or self.configuration_pending or not self.configuration_is_current():
                    guard_failure = 'configuration_changed'
                elif self.hass.state is CoreState.stopping:
                    guard_failure = 'home_assistant_stopping'
                elif slot is not None and not self.window_is_open(slot):
                    guard_failure = 'dispatch_minute_expired'
                elif not self.start_allowed(robot):
                    guard_failure = 'outside_window'
                elif not self.adapter.ready(robot):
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
            if prepared:
                try:
                    if any(profiles.explicit(room) for room in selected_rooms):
                        # Numeric map identity is required for changing shared room entities.
                        if any(type(room.get('map_id')) is not int for room in selected_rooms):
                            raise ProfileError('Room profiles require explicit numeric map identity')
                        async with asyncio.timeout(30):
                            await self.room_profiles.apply(robot, selected_rooms, guard)
                        prepared = self.room_profiles.confirmed(robot, selected_rooms)
                        if not prepared:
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
            if not prepared or not guard():
                state = deepcopy(self.state)
                model.resolve(state, robot, batch['id'], [], utcnow())
                for key in plan.early:
                    state['rooms'][key] = before_reservation['rooms'][key]
                detail = (self.readiness_detail(robot) if guard_failure == 'robot_not_ready'
                          else (guard_failure or failure_detail))
                self.record_start_error(state, robot, guard_failure or failure_code,
                                        detail, batch['jobs'], batch)
                await self.commit(state)
                continue
            command_at = utcnow()
            _LOGGER.info('Batch %s: sending dreame_vacuum.vacuum_clean_segment to %s; map=%s segments=%s',
                         batch['id'], robot, sorted(str(value) for value in map_ids), segments)
            try:
                async with asyncio.timeout(30):
                    await self.adapter.send(robot, segments)
            except Exception as exc:
                _LOGGER.exception('Batch %s: dispatch uncertain; manual review required', batch['id'])
                status = 'uncertain'
                send_error = type(exc).__name__
            else:
                status = 'sent'
            state = deepcopy(self.state)
            state['active'][robot].update(status=status, command_at=command_at,
                                          dispatch_service='dreame_vacuum.vacuum_clean_segment')
            if status == 'uncertain':
                self.record_start_error(state, robot, 'dispatch_uncertain', send_error, batch['jobs'], batch)
            else:
                state.get('start_errors', {}).pop(robot, None)
            await self.commit(state)
