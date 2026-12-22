"""Conservative, pure task correlation; no physical actions or HA dependencies."""
from datetime import datetime, timezone
import math
import re
from . import robot_health
from . import room_results

BUSY_FLAGS = ('started', 'running', 'paused', 'returning', 'returning_paused',
              'washing', 'washing_paused', 'returning_to_wash',
              'returning_to_wash_paused', 'returning_to_empty',
              'returning_to_empty_paused', 'segment_cleaning', 'zone_cleaning',
              'spot_cleaning', 'mapping', 'cruising', 'shortcut_task')
WASH_ACTIVE = ('washing', 'paused', 'clean_add_water')
MOP_CHANGE_STATES = ('changing_mop', 'installing_mop', 'uninstalling_mop',
                     'changing_mop_paused', 'returning_install_mop', 'returning_remove_mop')
MOP_CHANGE_WAIT = 'waiting_for_mop_change'
RECHARGE_WAIT = 'waiting_for_recharge'
STARTUP_GRACE_SECONDS = 90
WAIT_REVIEWS = frozenset(('recovery_pending', 'waiting_for_telemetry',
                          'waiting_for_fresh_history', 'waiting_for_completed_task_status',
                          'waiting_for_terminal_idle', 'waiting_for_cleaning_count',
                          MOP_CHANGE_WAIT, RECHARGE_WAIT))


def history_interrupted(row):
    """Only explicit no-interruption representations are non-errors."""
    if row.get('interrupted') is True:
        return True
    reason = row.get('interrupt_reason')
    if reason is None or reason is False or type(reason) is int and reason == 0:
        return False
    if isinstance(reason, str):
        return reason.strip().casefold().replace(' ', '_') not in (
            '', 'none', 'no_error', 'no_interrupt', 'no_interruption', 'task_completed')
    return True


def startup_pending(batch, now):
    """Do not reconcile stale, partially restored HA state on startup."""
    if 'resumed_at' not in batch:
        return False
    resumed, current = aware_time(batch.get('resumed_at')), aware_time(now)
    return (resumed is None or current is None or
            (current - resumed).total_seconds() < STARTUP_GRACE_SECONDS)


def informational_wait(batch):
    evidence = batch.get('evidence') or {}
    review = evidence.get('review') if isinstance(evidence, dict) else None
    return (batch.get('status') == 'sent' and isinstance(evidence, dict)
            and not evidence.get('invalid') and isinstance(review, str) and review in WAIT_REVIEWS)


def segment_set(value):
    if not isinstance(value, (list, tuple)) or any(type(v) is not int or not 1 <= v <= 255 for v in value):
        return None
    return set(value) if len(set(value)) == len(value) else None


def history_entries(snapshot):
    history = snapshot.get('history')
    if not isinstance(history, dict):
        return []
    return [row for row in history.values() if isinstance(row, dict)
            and type(row.get('timestamp')) in (int, float)
            and 0 <= row['timestamp'] <= 253402300799 and math.isfinite(row['timestamp'])]


def baseline(snapshot, map_id):
    """Only start automatic tracking with a usable counter, history and map."""
    count = snapshot.get('count')
    if (type(count) is not int or count < 0 or type(map_id) is not int
            or type(snapshot.get('map_id')) is not int or snapshot['map_id'] != map_id
            or snapshot.get('state') not in ('docked', 'idle')):
        return None
    if not isinstance(snapshot.get('history'), dict):
        return None
    # Old segment lists left over at the dock cannot establish a fresh run.
    if any(snapshot.get(key) not in (None, [], ()) for key in
           ('active_segments', 'completed_segments', 'skipped_segments')):
        return None
    return {'map_id': map_id, 'count': count,
            'history_at': max((r['timestamp'] for r in history_entries(snapshot)), default=0),
            'matched': False, 'completed': [], 'skipped': [], 'invalid': False}


def terminal_state(snapshot):
    return (snapshot.get('state') in ('docked', 'idle') or
            (snapshot.get('state') == 'drying' and snapshot.get('docked') is True
             and snapshot.get('wash_status') == 'drying'))


def mop_change_phase(snapshot):
    """The vacuum entity can report idle during a Dreame mop change."""
    state = snapshot.get('robot_state')
    if state in MOP_CHANGE_STATES:
        return state
    # robot_state can still contain the preceding cleaning mode while
    # the task type has already switched to a mop change.
    if (state in (None, 'sweeping', 'mopping', 'sweeping_and_mopping',
                  'second_cleaning', 'mopping_after_sweeping')
            and snapshot.get('state') == 'idle'
            and snapshot.get('task_status') in ('room_cleaning', 'segment_cleaning')
            and snapshot.get('task_type') == 'changing_mop'):
        return 'changing_mop'
    return None


def recharging(snapshot):
    """Dreame may report idle during an intermediate battery recharge."""
    return (snapshot.get('robot_state') == 'intelligent_recharging'
            and snapshot.get('task_status') not in (None, 'completed')
            and (snapshot.get('started') is True or snapshot.get('paused') is True
                 or snapshot.get('segment_cleaning') is True))


def terminal_busy(snapshot):
    return (mop_change_phase(snapshot) is not None
            or any(snapshot.get(key) is not None and snapshot[key] is not False for key in BUSY_FLAGS)
            or snapshot.get('wash_status') in WASH_ACTIVE
            or snapshot.get('empty_status') == 'active')


def room_history(row):
    return isinstance(row.get('status'), str) and row['status'].strip().lower().replace('_', ' ') == 'room cleaning'


def attempted_segment_command(batch):
    """A durable intent is not itself proof of delivery."""
    evidence = batch.get('evidence') or {}
    if not isinstance(evidence, dict):
        return False
    command = aware_time(batch.get('command_at'))
    reserved = aware_time(batch.get('at'))
    return (batch.get('status') in ('sent', 'uncertain')
            and batch.get('dispatch_service') == 'dreame_vacuum.vacuum_clean_segment'
            and command is not None and reserved is not None and command >= reserved
            and type(evidence.get('map_id')) is int
            and batch.get('map_ids') == [evidence['map_id']])


def recorded_segment_command(batch):
    return batch.get('status') == 'sent' and attempted_segment_command(batch)


def promote_delivery(batch, evidence):
    if batch.get('status') == 'uncertain':
        batch['status'] = 'sent'
        evidence['delivery_confirmed_by_observation'] = True


def note_room_conflict(evidence, snapshot, field):
    """Reject this observation, not the entire command; retain bounded evidence."""
    evidence['review'] = 'unexpected_room_result'
    values = segment_set(snapshot.get(field))
    evidence['room_conflict'] = {'field': field, 'segments': sorted(values) if values is not None else None}
    evidence['room_conflict_pending'] = True


def checked_room_results(evidence, snapshot, requested):
    """Validate the entire observation before accepting any of its room results."""
    results = {}
    for field in ('completed', 'skipped'):
        raw = snapshot.get(field + '_segments')
        if raw is None:
            continue
        values = segment_set(raw)
        if values is None or not values <= requested:
            note_room_conflict(evidence, snapshot, field + '_segments')
            return None
        results[field] = values
    return results


def aware_time(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def resume(batch, now=None):
    """Reconcile acknowledged commands after HA state has settled.

    Keep prior positive evidence. An unmatched acknowledged command can still
    obtain an exact start/completion observation; an idle history alone is
    never sufficient. Uncertain delivery needs a new exact observation;
    permanently conflicting evidence is never revived.
    """
    if now is not None:
        batch['resumed_at'] = now
    evidence = batch.get('evidence')
    if not evidence:
        return
    if not isinstance(evidence, dict):
        batch['evidence'] = {'invalid': True, 'review': 'invalid_evidence'}
        return
    if evidence.get('invalid') is True:
        return
    if not valid_evidence(batch, evidence):
        batch['evidence'] = {'invalid': True, 'review': 'invalid_evidence'}
        return
    evidence.pop('terminal_idle_at', None)
    evidence.pop('room_outcomes', None)
    if attempted_segment_command(batch):
        evidence.update(recovered=True, review='recovery_pending')
    else:
        evidence.update(invalid=True, review='restart_during_batch')


def positive_measure(value, suffix):
    """Accept only the documented history unit or a positive numeric value."""
    if isinstance(value, str):
        match = re.fullmatch(r'([0-9]+(?:\.[0-9]+)?)\s*' + re.escape(suffix), value)
        if not match:
            return False
        value = float(match[1])
    # Bounds also avoid converting arbitrarily large malformed JSON integers.
    return type(value) in (int, float) and 0 < value < 1e9 and math.isfinite(value)


def has_run_measure(row):
    return (positive_measure(row.get('cleaned_area'), 'm²')
            or positive_measure(row.get('cleaning_time'), 'min'))


def history_confirms_single(batch, snapshot, row, requested, failed, now):
    """One matched requested room and a fresh successful, nonempty room run.

    This is correlation, not per-room telemetry. Never extrapolate it to a
    multi-room batch. A blocked or interrupted room is never inferred clean.
    """
    observed = aware_time(now)
    return (len(requested) == 1 and not failed and row['completed'] is True
            and recorded_segment_command(batch)
            and robot_health.permits(snapshot)
            and not history_interrupted(row)
            and has_run_measure(row)
            and observed is not None and row['timestamp'] <= observed.timestamp())


def defer_mop_event(evidence):
    """Do not use transitional segment lists as proof of a different command."""
    changed = (evidence.get('review') != MOP_CHANGE_WAIT
               or 'terminal_idle_at' in evidence)
    evidence['review'] = MOP_CHANGE_WAIT
    evidence.pop('terminal_idle_at', None)
    return changed


def record_start_event(batch, snapshot, data, at):
    """Use a post-command event as another exact start observation."""
    ev = batch.get('evidence') or {}
    event_at, command_at = aware_time(at), aware_time(batch.get('command_at'))
    if (not valid_evidence(batch, ev) or ev.get('invalid') or ev.get('matched')
            or not attempted_segment_command(batch) or data.get('completed') is not False
            or event_at is None or command_at is None or event_at < command_at
            or type(snapshot.get('map_id')) is not int or snapshot['map_id'] != ev['map_id']
            or type(snapshot.get('count')) is not int
            or snapshot['count'] not in (ev['count'], ev['count']+1)
            or ((ev.get('recovered') or batch.get('status') == 'uncertain') and snapshot['count'] != ev['count'])):
        return False
    if (any(data.get(field) for field in ('active_areas', 'active_points', 'active_cruise_points', 'predefined_points'))
            or any(kind in str(data.get('status', '')).lower().replace(' ', '_')
                   for kind in ('zone', 'spot', 'auto_clean', 'mapping', 'cruise'))):
        ev.update(invalid=True, review='non_room_task')
        return True
    requested = {job['segment'] for job in batch['jobs'].values()}
    active = segment_set(data.get('active_segments'))
    if (active and active != requested and mop_change_phase(snapshot) is not None
            and not data.get('skipped_segments') and not data.get('blocked_rooms')):
        return defer_mop_event(ev)
    if active == requested:
        promote_delivery(batch, ev)
        ev['matched'] = True
        return True
    if active:
        ev.update(invalid=True, review='different_active_segments', observed_segments=sorted(active))
        return True
    return False


def record_completion_event(batch, snapshot, data, at):
    """Capture Dreame's task-completed event for the exact commanded rooms.

    This is additional positive group evidence, never a standalone success.
    A later fresh history entry and exactly one counter increment are required.
    """
    evidence = batch.get('evidence') or {}
    event_at = aware_time(at)
    command_at = aware_time(batch.get('command_at'))
    if (not isinstance(evidence, dict) or not valid_evidence(batch, evidence)
            or evidence.get('invalid')
            or not attempted_segment_command(batch) or data.get('completed') is not True
            or event_at is None or command_at is None or event_at < command_at
            or type(snapshot.get('map_id')) is not int
            or snapshot.get('map_id') != evidence.get('map_id')
            or type(snapshot.get('count')) is not int
            or snapshot.get('count') not in (evidence['count'], evidence['count'] + 1)):
        return False
    requested = {job['segment'] for job in batch['jobs'].values()}
    active = segment_set(data.get('active_segments'))
    skipped = segment_set(data.get('skipped_segments', []))
    status = str(data.get('status', '')).lower().replace(' ', '_')
    if (any(data.get(field) for field in ('active_areas', 'active_points', 'active_cruise_points', 'predefined_points'))
            or any(kind in status for kind in ('zone', 'spot', 'auto_clean', 'mapping', 'cruise'))):
        evidence.update(invalid=True, review='non_room_task')
        return True
    # A station transition may carry a stale selection. Preserve explicit
    # negative or conflicting terminal evidence and all correlation checks.
    if (active and active != requested and mop_change_phase(snapshot) is not None
            and skipped == set() and not data.get('blocked_rooms')
            and not evidence.get('completed_event')):
        return defer_mop_event(evidence)
    if active and not active <= requested:
        evidence.update(invalid=True, review='different_active_segments',
                        observed_segments=sorted(active))
        return True
    if (data.get('active_segments') is not None and active is None
            or skipped is None or not skipped <= requested):
        note_room_conflict(evidence, data, 'active_segments' if active is None else 'skipped_segments')
        return True
    if active != requested:
        # A partial terminal event cannot establish a full-group result or
        # supersede an earlier exact terminal event. Negative partial events
        # are ambiguous too: do not infer success from their absence elsewhere.
        if active and (evidence.get('completed_event') or skipped):
            evidence.update(invalid=True, review='conflicting_completion_event',
                            observed_segments=sorted(active))
            return True
        return False
    if not has_run_measure(data):
        return False
    result = {'at': at, 'segments': sorted(active), 'skipped': sorted(skipped)}
    old = evidence.get('completed_event')
    if old:
        if old['segments'] != result['segments'] or old['skipped'] != result['skipped']:
            evidence.update(invalid=True, review='conflicting_completion_event')
            return True
        return False
    evidence['completed_event'] = result
    promote_delivery(batch, evidence)
    evidence['matched'] = True  # exact positive post-command event, not an idle segment list
    return True


def event_confirms_group(batch, snapshot, row, requested, now):
    evidence = batch['evidence']
    event = evidence.get('completed_event')
    if not isinstance(event, dict) or not recorded_segment_command(batch):
        return False
    at, current = aware_time(event.get('at')), aware_time(now)
    command = aware_time(batch.get('command_at'))
    return (at is not None and current is not None and command is not None
            and command <= at and row['timestamp'] <= at.timestamp()
            and at <= current and segment_set(event.get('segments')) == requested
            and segment_set(event.get('skipped')) is not None
            and row['completed'] is True and not history_interrupted(row)
            and robot_health.permits(snapshot)
            and has_run_measure(row))


def confirmation_time(snapshot, row, now, event_at=None):
    """Prefer the validated historical end step, then HA's observation time.

    Dreame's multiple_cleaning_time and history timestamp are not end times.
    If no reliable end or observation time exists, use confirmation time.
    """
    current = aware_time(now)
    end = row.get('cached_progress_end')
    if (row.get('cached_history_verified') is True and current is not None
            and type(end) in (int, float) and row['timestamp'] <= end <= current.timestamp()):
        return datetime.fromtimestamp(end, timezone.utc).isoformat()
    event = aware_time(event_at)
    if event is not None and current is not None and row['timestamp'] <= event.timestamp() and event <= current:
        return event.astimezone(timezone.utc).isoformat()
    observed = aware_time(snapshot.get('history_observed_at'))
    history_start = aware_time(snapshot.get('history_state_at'))
    if (observed is not None and current is not None and observed <= current
            and history_start is not None and abs(history_start.timestamp() - row['timestamp']) < 1
            and observed.timestamp() >= row['timestamp']):
        return observed.astimezone(timezone.utc).isoformat()
    return now


def valid_evidence(batch, evidence):
    """Malformed persisted observations must not result in a false success."""
    if not isinstance(evidence, dict):
        return False
    try:
        requested = segment_set([job['segment'] for job in batch['jobs'].values()])
    except (KeyError, AttributeError, TypeError):
        return False
    if not requested or len(requested) != len(batch['jobs']):
        return False
    stamp = evidence.get('history_at')
    if (type(evidence.get('map_id')) is not int or type(evidence.get('count')) is not int
            or evidence['count'] < 0 or type(evidence.get('matched')) is not bool
            or type(evidence.get('invalid')) is not bool or type(stamp) not in (int, float)
            or not 0 <= stamp <= 253402300799 or not math.isfinite(stamp)):
        return False
    for field in ('completed', 'skipped'):
        values = segment_set(evidence.get(field))
        if values is None or not values <= requested:
            return False
    if 'live_completed' in evidence:
        live = segment_set(evidence['live_completed'])
        if live is None or not live <= set(evidence['completed']):
            return False
    event = evidence.get('completed_event')
    if event is not None:
        if (not isinstance(event, dict) or aware_time(event.get('at')) is None
                or segment_set(event.get('segments')) != requested):
            return False
        skipped = segment_set(event.get('skipped'))
        if skipped is None or not skipped <= requested:
            return False
    return True


def evaluate(batch, snapshot, now=None):
    """Update evidence in place; return successful room keys only for a resolved batch.

    None means insufficient or conflicting evidence. Single-room history
    correlation additionally requires a recorded command and positive measures.
    """
    evidence = batch.get('evidence')
    # Never reuse candidate outcomes from an earlier observation.
    if isinstance(evidence, dict):
        evidence.pop('room_outcomes', None)
    if not evidence or batch.get('status') not in ('sent', 'uncertain'):
        return None
    if not isinstance(evidence, dict):
        batch['evidence'] = {'invalid': True, 'review': 'invalid_evidence'}
        return None
    if evidence.get('invalid'):
        return None
    if not valid_evidence(batch, evidence):
        evidence.update(invalid=True, review='invalid_evidence')
        return None
    if startup_pending(batch, now):
        evidence['review'] = 'recovery_pending'
        return None
    # Every review describes the current observation, not an earlier wait.
    evidence.pop('review', None)
    requested = {job['segment'] for job in batch['jobs'].values()}
    count = snapshot.get('count')
    state = snapshot.get('state')
    if (state in (None, 'unknown', 'unavailable') or type(count) is not int
            or type(snapshot.get('map_id')) is not int):
        evidence.pop('terminal_idle_at', None)
        evidence['review'] = 'waiting_for_telemetry'
        return None
    if (snapshot['map_id'] != evidence['map_id']
            or count not in (evidence['count'], evidence['count'] + 1)):
        evidence.update(invalid=True, review='map_counter_or_availability_changed')
        return None
    if mop_change_phase(snapshot) is not None:
        evidence.pop('terminal_idle_at', None)
        evidence['review'] = MOP_CHANGE_WAIT
        return None
    if recharging(snapshot):
        evidence.pop('terminal_idle_at', None)
        evidence['review'] = RECHARGE_WAIT
        return None
    task = snapshot.get('task_status')
    non_room_tasks = ('zone_cleaning', 'zone_cleaning_paused', 'zone_mopping_paused',
                      'zone_docking_paused', 'spot_cleaning', 'spot_cleaning_paused',
                      'auto_cleaning', 'auto_cleaning_paused', 'auto_mopping_paused',
                      'fast_mapping')
    if (state in ('cleaning', 'paused', 'returning') and task in non_room_tasks
            and snapshot.get('docked') is not True):
        evidence.update(invalid=True, review='non_room_task')
        return None
    active = segment_set(snapshot.get('active_segments'))
    if (state in ('cleaning', 'returning', 'paused') and snapshot.get('active_segments') is not None and active is None):
        note_room_conflict(evidence, snapshot, 'active_segments')
        return None
    if state == 'cleaning' or (evidence['matched'] and state in ('returning', 'paused')):
        if active and (not active <= requested or
                       (not evidence['matched'] and active != requested)):
            evidence.update(invalid=True, review='different_active_segments',
                            observed_segments=sorted(active))
            return None
        if (active == requested and state == 'cleaning'
                and (not evidence.get('recovered') or evidence['matched'] or count == evidence['count'])
                and (batch.get('status') != 'uncertain' or (count == evidence['count']
                     and (snapshot.get('segment_cleaning') is True or task in ('room_cleaning', 'segment_cleaning'))))):
            if attempted_segment_command(batch):
                promote_delivery(batch, evidence)
            evidence['matched'] = True
        # Dreame may publish the last segment completion while returning.
        # A subset may describe progress or a different command. Tolerate it
        # after a matched start, but only collect results with the full list.
        if evidence['matched'] and active and batch.get('status') == 'sent':
            results = checked_room_results(evidence, snapshot, requested)
            if results is None:
                return None
            if active == requested:
                for field, values in results.items():
                    evidence[field] = sorted(set(evidence[field]) | values)
                if state in ('cleaning', 'paused') and count == evidence['count']:
                    evidence['live_completed'] = sorted(set(evidence.get('live_completed', [])) | results.get('completed', set()))
    if not terminal_state(snapshot) or count != evidence['count'] + 1:
        evidence.pop('terminal_idle_at', None)
        if batch.get('status') == 'uncertain':
            evidence['review'] = 'dispatch_uncertain'
        elif terminal_state(snapshot):
            evidence['review'] = 'waiting_for_cleaning_count'
        return None
    if task != 'completed' and not (snapshot.get('docked') is True
            and snapshot.get('wash_status') == 'drying' and evidence.get('matched')
            and (task in (None, 'room_cleaning', 'segment_cleaning') or evidence.get('completed_event'))):
        evidence.pop('terminal_idle_at', None)
        evidence['review'] = 'waiting_for_completed_task_status'
        return None
    if terminal_busy(snapshot) or snapshot.get('docked') is False:
        evidence.pop('terminal_idle_at', None)
        evidence['review'] = 'waiting_for_terminal_idle'
        return None
    if snapshot.get('wash_status') == 'idle' and now is not None:
        observed, first = aware_time(now), aware_time(evidence.get('terminal_idle_at'))
        if observed is not None and (first is None or first > observed):
            evidence['terminal_idle_at'] = now
            evidence['review'] = 'waiting_for_terminal_idle'
            return None
        if first is not None and observed is not None and (observed-first).total_seconds() < 10:
            evidence['review'] = 'waiting_for_terminal_idle'
            return None
    # Dreame history uses whole seconds. A start in the same second as the
    # command must not be excluded by its fractional HA timestamp. Fresh
    # history, a new counter and observed matching segments remain required.
    command = aware_time(batch.get('command_at', batch['at']))
    if command is None:
        evidence.update(invalid=True, review='invalid_command_timestamp')
        return None
    sent_at = math.floor(command.timestamp())
    rows = [r for r in history_entries(snapshot) if r['timestamp'] > evidence['history_at']
            and r['timestamp'] >= sent_at]
    if len(rows) != 1:
        if len(rows) > 1:
            evidence.update(invalid=True, review='ambiguous_history')
        else:
            evidence['review'] = 'waiting_for_fresh_history'
            # An attempted command with a new counter may already be finished.
            if (attempted_segment_command(batch) and robot_health.permits(snapshot)):
                evidence['awaiting_late_room_evidence'] = True
        return None
    row = rows[0]
    observed = aware_time(now)
    if observed is not None and row['timestamp'] > observed.timestamp():
        evidence['review'] = 'future_history_timestamp'
        return None
    if not isinstance(row.get('status'), str) or not row['status']:
        evidence['review'] = 'missing_history_task_type'
        return None
    if not room_history(row):
        evidence.update(invalid=True, review='non_room_history')
        return None
    from .history_evidence import cached_group
    cache_group = cached_group(batch, snapshot, row, requested, now)
    if batch.get('status') == 'uncertain' and not cache_group:
        if row.get('completed') is True and attempted_segment_command(batch):
            evidence['awaiting_late_room_evidence'] = True
        evidence['review'] = 'dispatch_uncertain'
        return None
    if not evidence['matched'] and not cache_group:
        evidence['review'] = 'no_observed_matching_start'
        if recorded_segment_command(batch) and row.get('completed') is True:
            evidence['awaiting_late_room_evidence'] = True
        return None
    if type(row.get('completed')) is not bool:
        evidence['review'] = 'invalid_history_result'
        return None
    if row['completed'] and not history_interrupted(row) and attempted_segment_command(batch):
        evidence['awaiting_late_room_evidence'] = True
    if ('saved_map_id' in row and row['saved_map_id'] != evidence['map_id']
            or 'saved_map_id' not in row and 'map_id' in row and row['map_id'] != evidence['map_id']):
        evidence.update(invalid=True, review='history_map_mismatch')
        return None
    blocked = row.get('blocked_rooms', {})
    if not isinstance(blocked, dict):
        evidence['review'] = 'invalid_blocked_rooms'
        return None
    blocked_ids = set()
    reasons = {}
    for key in blocked:
        # HA state attributes may preserve native Dreame integer keys;
        # JSON-restored history may represent those same IDs as strings.
        if type(key) is int:
            segment = key
        elif isinstance(key, str) and len(key) <= 3 and key.isascii() and key.isdecimal():
            segment = int(key)
        else:
            segment = 0
        if not 1 <= segment <= 255:
            evidence['review'] = 'invalid_blocked_rooms'
            return None
        if segment in blocked_ids:
            evidence['review'] = 'invalid_blocked_rooms'
            return None
        blocked_ids.add(segment)
        reason = blocked[key]
        reasons[segment] = reason[:240] if isinstance(reason, str) and reason.strip() else 'Blocked'
    if not blocked_ids <= requested:
        evidence.update(invalid=True, review='unexpected_blocked_rooms')
        return None
    # Dreame may publish final per-segment results only after clearing the
    # active list. Baseline lists were empty, and we now have a matched start,
    # one new counter and a fresh room history. Never use foreign segments.
    if snapshot.get('active_segments') not in (None, [], ()) and (active is None or not active <= requested):
        note_room_conflict(evidence, snapshot, 'active_segments')
        return None
    current_coverage = set()
    if attempted_segment_command(batch) and (snapshot.get('active_segments') in (None, [], ())
                                            or active == requested):
        results = checked_room_results(evidence, snapshot, requested)
        if results is None:
            return None
        for field, values in results.items():
            evidence[field] = sorted(set(evidence[field]) | values)
            current_coverage |= values
    # Explicit, map-bound per-room history fields can corroborate live results.
    # Selected segments alone are not completion evidence.
    from .history_evidence import details
    historical = details(row, evidence['map_id'], requested)
    if historical:
        evidence['completed'] = sorted(set(evidence['completed']) | historical['completed'])
        evidence['skipped'] = sorted(set(evidence['skipped']) | historical['skipped'])
        if historical['completed'] or historical['skipped']:
            evidence['history_room_evidence'] = True
    if cache_group and (blocked_ids or evidence['skipped']):
        cache_group = False  # never override explicit negative room evidence
    if evidence.get('room_conflict_pending'):
        historical_coverage = (historical['completed'] | historical['skipped']) if historical else set()
        if not (current_coverage | blocked_ids == requested
                or historical_coverage | blocked_ids == requested
                or (segment_set(evidence.get('live_completed')) or set()) | blocked_ids | set(evidence['skipped']) == requested
                or cache_group
                or event_confirms_group(batch, snapshot, row, requested, now)):
            evidence['review'] = 'unexpected_room_result'
            return None
        evidence.pop('room_conflict_pending', None)
    if robot_health.classify(snapshot) == 'unknown':
        evidence['review'] = 'waiting_for_telemetry'
        return None
    if not robot_health.permits(snapshot):
        # A current station/robot error is not proof that the historical
        # cleaning was interrupted. Wait for a coherent error-free snapshot.
        evidence['review'] = 'waiting_for_robot_error_clear'
        return None
    if cache_group:
        from .history_evidence import apply_profiles
        apply_profiles(batch, row)
        promote_delivery(batch, evidence)
        evidence['matched'] = True
        evidence['completed'] = sorted(requested)
        evidence['history_room_evidence'] = True
        evidence['confirmation_source'] = 'cached_dreame_history'
    elif batch.get('status') != 'sent' or not evidence['matched']:
        evidence['review'] = 'dispatch_uncertain' if batch.get('status') != 'sent' else 'no_observed_matching_start'
        return None
    failed = blocked_ids | set(evidence['skipped'])
    group_event = event_confirms_group(batch, snapshot, row, requested, now)
    if group_event:
        event_skipped = set(evidence['completed_event']['skipped'])
        if not event_skipped <= requested:
            evidence.update(invalid=True, review='unexpected_room_result')
            return None
        failed |= event_skipped
    evidence['blocked'] = sorted(blocked_ids)
    successful = set(evidence['completed']) - failed
    if history_interrupted(row) or row['completed'] is False:
        if successful or failed != requested:
            evidence['review'] = 'interrupted_or_error'
            if now is not None and recorded_segment_command(batch):
                at = confirmation_time(snapshot, row, now)
                live = segment_set(evidence.get('live_completed')) or set()
                outcomes = room_results.outcomes(batch, successful & live, failed, reasons, at)
                if any(key in batch.get('settled', {}) and batch['settled'][key]['result'] != outcome['result']
                       for key, outcome in outcomes.items()):
                    evidence.update(invalid=True, review='conflicting_room_outcome')
                    return None
                evidence['room_outcomes'] = outcomes
            return None
    if group_event:
        successful = requested - failed
        evidence['confirmation_source'] = 'matched_completion_event_and_history'
    if not successful and history_confirms_single(batch, snapshot, row, requested, failed, now):
        successful = requested.copy()
        evidence['confirmation_source'] = 'single_room_history'
    # Keep explicit failures even if other rooms cannot yet be confirmed.
    # Positive observations are accepted only on an otherwise successful run.
    if now is not None and recorded_segment_command(batch):
        at = confirmation_time(snapshot, row, now,
                               evidence['completed_event']['at'] if group_event else None)
        evidence['room_outcomes'] = room_results.outcomes(
            batch, successful if row['completed'] else set(), failed, reasons, at)
        # A later contradictory observation must never settle or replay a
        # previously committed result. Keep the unresolved reservation for review.
        for key, outcome in evidence['room_outcomes'].items():
            previous = batch.get('settled', {}).get(key)
            if previous and previous['result'] != outcome['result']:
                evidence.pop('room_outcomes', None)
                evidence.update(invalid=True, review='conflicting_room_outcome')
                return None
    # Every room must have positive completion or explicit failure evidence.
    # A globally aborted run can be retried if every room is explicitly failed.
    if successful | failed != requested or (successful and not row['completed']):
        evidence['review'] = 'insufficient_room_evidence'
        if row['completed'] is True and recorded_segment_command(batch):
            evidence['awaiting_late_room_evidence'] = True
        return None
    if now is not None:
        evidence['confirmation_at'] = confirmation_time(snapshot, row, now,
                                                        evidence['completed_event']['at'] if group_event else None)
    return [key for key, job in batch['jobs'].items() if job['segment'] in successful]
