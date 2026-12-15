"""Release unresolved reservations only after sustained, explicit docked telemetry.

Recovery is not completion evidence. Unknown rooms become retryable failures;
settled outcomes are immutable. Never dispatch or attribute resource usage here.
"""
from .completion import BUSY_FLAGS, aware_time, terminal_state, history_entries, startup_pending, informational_wait, WASH_ACTIVE

MIN_AGE_SECONDS = 15 * 60
DOCK_SECONDS = 300
MAX_OBSERVATION_GAP = 90
STALLED_WAIT_SECONDS = 600


def safely_docked(snapshot):
    return (terminal_state(snapshot) and snapshot.get('state') != 'idle' and snapshot.get('docked') is True
            and type(snapshot.get('map_id')) is int and snapshot['map_id'] > 0
            and type(snapshot.get('count')) is int and snapshot['count'] >= 0
            and isinstance(snapshot.get('history'), dict)
            and snapshot.get('task_status') == 'completed'
            and snapshot.get('error') == 'no_error'
            and snapshot.get('wash_status') in ('idle', 'drying')
            and snapshot.get('empty_status') == 'idle'
            and snapshot.get('active_segments') in (None, [], ())
            and all(snapshot.get(key) is False for key in BUSY_FLAGS))


def old_enough(batch, now):
    current = aware_time(now)
    sent = aware_time(batch.get('command_at') or batch.get('at'))
    return (current is not None and sent is not None
            and (current - sent).total_seconds() >= MIN_AGE_SECONDS)


def observe(batch, snapshot, now):
    """Require multiple continuous observations in this runtime; reset on gaps."""
    current = aware_time(now)
    if (batch.get('status') not in ('sent', 'uncertain') or not old_enough(batch, now)
            or startup_pending(batch, now) or not safely_docked(snapshot)):
        batch.pop('recovery_dock', None)
        return False
    # A new history observation or review state is progress, not continued
    # absence of evidence. Give the vendor time to publish remaining data.
    history_at = max((row['timestamp'] for row in history_entries(snapshot)), default=0)
    evidence = batch.get('evidence')
    review = evidence.get('review') if isinstance(evidence, dict) else None
    marker = batch.get('recovery_dock')
    first = aware_time(marker.get('first')) if isinstance(marker, dict) else None
    last = aware_time(marker.get('last')) if isinstance(marker, dict) else None
    if (first is None or last is None or not first <= last <= current
            or (current - last).total_seconds() > MAX_OBSERVATION_GAP
            or marker.get('map_id') != snapshot['map_id'] or marker.get('count') != snapshot['count']
            or marker.get('history_at') != history_at or marker.get('review') != review):
        first = current
    batch['recovery_dock'] = {'first': first.isoformat(), 'last': now,
                              'map_id': snapshot['map_id'], 'count': snapshot['count'],
                              'history_at': history_at, 'review': review}
    return (current - first).total_seconds() >= DOCK_SECONDS


def stalled_wait(batch, snapshot, now):
    """Escalate a persistent terminal telemetry wait without releasing work."""
    current = aware_time(now)
    if (current is None or startup_pending(batch, now) or not old_enough(batch, now)
            or not informational_wait(batch) or not terminal_state(snapshot)
            or snapshot.get('wash_status') in WASH_ACTIVE or snapshot.get('empty_status') == 'active'):
        batch.pop('completion_wait', None)
        return False
    review = batch['evidence']['review']
    marker = batch.get('completion_wait')
    first = aware_time(marker.get('first')) if isinstance(marker, dict) else None
    last = aware_time(marker.get('last')) if isinstance(marker, dict) else None
    if (first is None or last is None or not first <= last <= current
            or (current - last).total_seconds() > MAX_OBSERVATION_GAP
            or marker.get('review') != review):
        first = current
    stalled = (current - first).total_seconds() >= STALLED_WAIT_SECONDS
    batch['completion_wait'] = {'first': first.isoformat(), 'last': now, 'review': review, 'stalled': stalled}
    return stalled


def retry_outcomes(batch, at):
    return {key: {'result': 'failed', 'code': 'completion_unconfirmed',
                  'at': at, 'source': 'recovery'}
            for key in batch['jobs'] if key not in batch.get('settled', {})}
