"""Release unresolved reservations only after sustained, explicit docked telemetry.

Recovery is not completion evidence. Unknown rooms become retryable failures;
settled outcomes are immutable. Never dispatch or attribute resource usage here.
"""
from . import robot_health
from .completion import (
    BUSY_FLAGS, WASH_ACTIVE, attempted_segment_command, aware_time, history_entries, informational_wait,
    mop_change_phase, recharging, startup_pending, terminal_state,
)

MIN_AGE_SECONDS = 15 * 60
DOCK_SECONDS = 300
MAX_OBSERVATION_GAP = 90
STALLED_WAIT_SECONDS = 600


def safely_docked(snapshot):
    return (terminal_state(snapshot) and snapshot.get('state') != 'idle' and snapshot.get('docked') is True
            and mop_change_phase(snapshot) is None
            and type(snapshot.get('map_id')) is int and snapshot['map_id'] > 0
            and type(snapshot.get('count')) is int and snapshot['count'] >= 0
            and isinstance(snapshot.get('history'), dict)
            and snapshot.get('task_status') == 'completed'
            and robot_health.permits(snapshot)
            and snapshot.get('wash_status') in ('idle', 'drying')
            and snapshot.get('empty_status') == 'idle'
            and snapshot.get('active_segments') in (None, [], ())
            and all(snapshot.get(key) is False or
                    (key not in ('started', 'running', 'paused', 'returning', 'segment_cleaning')
                     and key not in snapshot.get('busy_supported', BUSY_FLAGS)
                     and snapshot.get(key) is None) for key in BUSY_FLAGS))


def old_enough(batch, now):
    current = aware_time(now)
    sent = aware_time(batch.get('command_at') or batch.get('at'))
    return (current is not None and sent is not None
            and (current - sent).total_seconds() >= MIN_AGE_SECONDS)


def observe(batch, snapshot, now):
    """Require multiple continuous observations in this runtime; reset on gaps."""
    current = aware_time(now)
    evidence = batch.get('evidence')
    awaiting_late_evidence = (isinstance(evidence, dict)
                              and evidence.get('awaiting_late_room_evidence') is True
                              and attempted_segment_command(batch))
    if (batch.get('status') not in ('sent', 'uncertain') or not old_enough(batch, now)
            or startup_pending(batch, now) or not safely_docked(snapshot)):
        batch.pop('recovery_dock', None)
        return False
    # A new history observation or review state is progress, not continued
    # absence of evidence. Give the vendor time to publish remaining data.
    history_at = max((row['timestamp'] for row in history_entries(snapshot)), default=0)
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
    return (current - first).total_seconds() >= (3 * DOCK_SECONDS if awaiting_late_evidence else DOCK_SECONDS)


def undocked_stall(snapshot):
    """An idle, undocked robot is not proof of a cleared physical obstruction."""
    return (snapshot.get('state') == 'idle' and snapshot.get('docked') is False
            and snapshot.get('task_status') == 'completed'
            and robot_health.permits(snapshot)
            and not recharging(snapshot) and mop_change_phase(snapshot) is None
            and all(snapshot.get(key) is False for key in ('started', 'running', 'paused', 'returning'))
            and not any(snapshot.get(key) is True for key in BUSY_FLAGS)
            and snapshot.get('wash_status') == 'idle' and snapshot.get('empty_status') == 'idle')


def stalled_wait(batch, snapshot, now):
    """Escalate stalled mop changes and terminal waits without releasing work."""
    current = aware_time(now)
    mop_phase = mop_change_phase(snapshot)
    watching_terminal = (not recharging(snapshot) and terminal_state(snapshot) and snapshot.get('wash_status') not in WASH_ACTIVE
                         and snapshot.get('empty_status') != 'active')
    if (current is None or startup_pending(batch, now) or not old_enough(batch, now)
            or not informational_wait(batch) or (mop_phase is None and not watching_terminal)):
        batch.pop('completion_wait', None)
        return False
    review = batch['evidence']['review']
    marker = batch.get('completion_wait')
    undocked = undocked_stall(snapshot)
    count = snapshot.get('count')
    history_at = max((row['timestamp'] for row in history_entries(snapshot)), default=0)
    first = aware_time(marker.get('first')) if isinstance(marker, dict) else None
    last = aware_time(marker.get('last')) if isinstance(marker, dict) else None
    if (first is None or last is None or not first <= last <= current
            or (current - last).total_seconds() > MAX_OBSERVATION_GAP
            or marker.get('review') != review or marker.get('mop_phase') != mop_phase
            or marker.get('undocked', False) != undocked
            or marker.get('count') != count or marker.get('history_at') != history_at):
        first = current
    stalled = (current - first).total_seconds() >= STALLED_WAIT_SECONDS
    batch['completion_wait'] = {'first': first.isoformat(), 'last': now, 'review': review,
                                'stalled': stalled, 'mop_phase': mop_phase, 'undocked': undocked,
                                'count': count, 'history_at': history_at}
    return stalled


def retry_outcomes(batch, at):
    return {key: {'result': 'failed', 'code': 'completion_unconfirmed',
                  'at': at, 'source': 'recovery'}
            for key in batch['jobs'] if key not in batch.get('settled', {})}
