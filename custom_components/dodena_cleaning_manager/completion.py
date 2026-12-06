"""Conservative, pure task correlation; no physical actions or HA dependencies."""
from datetime import datetime
import math


def segment_set(value):
    if not isinstance(value, (list, tuple)) or any(type(v) is not int or not 1 <= v <= 255 for v in value):
        return None
    return set(value)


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


def evaluate(batch, snapshot):
    """Update evidence in place; return successful room keys only for a resolved batch.

    None means insufficient or conflicting evidence. Never infer a room's success
    from docked/completed alone, or from the absence of a blocked_rooms field.
    """
    evidence = batch.get('evidence')
    if not evidence or evidence['invalid'] or batch.get('status') != 'sent':
        return None
    requested = {job['segment'] for job in batch['jobs'].values()}
    count = snapshot.get('count')
    state = snapshot.get('state')
    if (type(snapshot.get('map_id')) is not int or snapshot['map_id'] != evidence['map_id']
            or type(count) is not int
            or count not in (evidence['count'], evidence['count'] + 1)
            or state in (None, 'unknown', 'unavailable')):
        evidence.update(invalid=True, review='map_counter_or_availability_changed')
        return None
    task = snapshot.get('task_status')
    non_room_tasks = ('zone_cleaning', 'zone_cleaning_paused', 'zone_mopping_paused',
                      'zone_docking_paused', 'spot_cleaning', 'spot_cleaning_paused',
                      'auto_cleaning', 'auto_cleaning_paused', 'auto_mopping_paused',
                      'fast_mapping')
    if ((state in ('cleaning', 'paused', 'returning') or count == evidence['count'] + 1)
            and task in non_room_tasks):
        evidence.update(invalid=True, review='non_room_task')
        return None
    active = segment_set(snapshot.get('active_segments'))
    if state == 'cleaning' or (evidence['matched'] and state in ('returning', 'paused')):
        if active and active != requested:
            evidence.update(invalid=True, review='different_active_segments')
            return None
        if active == requested and state == 'cleaning':
            evidence['matched'] = True
        # Dreame may publish the last segment completion while returning.
        # Only use a still-matching explicit segment list.
        if evidence['matched'] and active == requested:
            for field in ('completed', 'skipped'):
                values = segment_set(snapshot.get(field + '_segments'))
                if values is not None:
                    if not values <= requested:
                        evidence.update(invalid=True, review='unexpected_room_result')
                        return None
                    evidence[field] = sorted(set(evidence[field]) | values)
    if state not in ('docked', 'idle') or count != evidence['count'] + 1:
        return None
    if task != 'completed':
        evidence['review'] = 'waiting_for_completed_task_status'
        return None
    # Dreame history uses whole seconds. A start in the same second as the
    # command must not be excluded by its fractional HA timestamp. Fresh
    # history, a new counter and observed matching segments remain required.
    sent_at = math.floor(datetime.fromisoformat(batch.get('command_at', batch['at'])).timestamp())
    rows = [r for r in history_entries(snapshot) if r['timestamp'] > evidence['history_at']
            and r['timestamp'] >= sent_at]
    if len(rows) != 1:
        if len(rows) > 1:
            evidence.update(invalid=True, review='ambiguous_history')
        else:
            evidence['review'] = 'waiting_for_fresh_history'
        return None
    row = rows[0]
    if not isinstance(row.get('status'), str) or not row['status']:
        evidence['review'] = 'missing_history_task_type'
        return None
    if row['status'] != 'Room cleaning':
        evidence.update(invalid=True, review='non_room_history')
        return None
    if not evidence['matched']:
        evidence['review'] = 'no_observed_matching_start'
        return None
    if type(row.get('completed')) is not bool:
        evidence['review'] = 'invalid_history_result'
        return None
    if 'map_id' in row and row['map_id'] != evidence['map_id']:
        evidence.update(invalid=True, review='history_map_mismatch')
        return None
    blocked = row.get('blocked_rooms', {})
    if not isinstance(blocked, dict):
        evidence['review'] = 'invalid_blocked_rooms'
        return None
    blocked_ids = set()
    for key in blocked:
        if (not isinstance(key, str) or len(key) > 3 or not key.isascii()
                or not key.isdecimal() or not 1 <= int(key) <= 255):
            evidence['review'] = 'invalid_blocked_rooms'
            return None
        blocked_ids.add(int(key))
    if not blocked_ids <= requested:
        evidence.update(invalid=True, review='unexpected_blocked_rooms')
        return None
    failed = blocked_ids | set(evidence['skipped'])
    evidence['blocked'] = sorted(blocked_ids)
    successful = set(evidence['completed']) - failed
    # Every room must have positive completion or explicit failure evidence.
    # A globally aborted run can be retried if every room is explicitly failed.
    if successful | failed != requested or (successful and not row['completed']):
        evidence['review'] = 'insufficient_room_evidence'
        return None
    return [key for key, job in batch['jobs'].items() if job['segment'] in successful]
