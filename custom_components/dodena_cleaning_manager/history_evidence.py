"""Explicit history metadata, including validated local vendor cache data.

The history sensor may expose additional fields depending on the Dreame version.
A selected segment is not a completed segment. Map IDs are stable saved IDs,
never a temporary cleaning-map ID. No map payload or credentials are persisted.
"""
from . import robot_health
from .completion import segment_set, history_interrupted, room_history


def details(row, map_id, requested):
    if not room_history(row) or row.get('completed') is not True or history_interrupted(row):
        return None
    saved = row.get('saved_map_id')  # a generic map_id may be a transient cleaning map
    if type(map_id) is not int or type(saved) is not int or saved != map_id:
        return None
    if segment_set(row.get('active_segments')) != requested:
        return None
    if any(row.get(field) for field in ('active_areas', 'active_points', 'active_cruise_points', 'predefined_points')):
        return None
    completed = segment_set(row.get('completed_segments', []))
    skipped = segment_set(row.get('skipped_segments', []))
    if completed is None or skipped is None or not (completed | skipped) <= requested or completed & skipped:
        return None
    return {'completed': completed, 'skipped': skipped}


def station_count(row, field):
    """Only a typed, explicit count from the same correlated history row."""
    value = row.get(field)
    return value if type(value) is int and 0 <= value <= 10000 else None


def cached_group(batch, snapshot, row, requested, now):
    """Full group proof from a correlated, normal, map-bound cached run.

    This marker is emitted only by the local vendor bridge. Keep the existing
    counter, command timestamp and terminal checks independent of it.
    """
    from .completion import attempted_segment_command, aware_time, has_run_measure
    evidence = batch.get('evidence', {})
    end = row.get('cached_progress_end')
    observed = aware_time(now)
    command = aware_time(batch.get('command_at'))
    profiles = row.get('cached_room_profiles')
    if not isinstance(profiles, dict) or set(profiles) != requested:
        return False
    # Do not settle a task-specific order using a different cleaning mode.
    from .model import MODE_TASKS
    for key, job in batch['jobs'].items():
        profile = profiles.get(job['segment'])
        if not isinstance(profile, dict):
            return False
        expected = job.get('executed_mode')
        if expected in MODE_TASKS and profile.get('mode') != expected:
            return False
        if job.get('tasks') and not set(job['tasks']) <= set(MODE_TASKS.get(profile.get('mode'), ())):
            return False
        wanted = batch.get('learning_profiles', {}).get(key)
        if isinstance(wanted, list) and len(wanted) > 3 and wanted[3] in (1, 2, 3) and profile.get('passes') != wanted[3]:
            return False
    return (row.get('cached_history_verified') is True
            and attempted_segment_command(batch) and command is not None
            and observed is not None and type(end) in (int, float)
            and row['timestamp'] <= end <= observed.timestamp()
            and end >= command.timestamp()
            and (evidence.get('matched') or row['timestamp'] - command.timestamp() <= 15 * 60)
            and snapshot.get('docked') is True
            and row.get('saved_map_id') == evidence.get('map_id') == snapshot.get('map_id')
            and segment_set(row.get('active_segments')) == requested
            and room_history(row) and row.get('completed') is True
            and not history_interrupted(row) and not row.get('blocked_rooms')
            and not row.get('skipped_segments') and has_run_measure(row)
            and snapshot.get('count') == evidence['count'] + 1
            and robot_health.permits(snapshot))


def apply_profiles(batch, row):
    """Use actual historical modes/passes/moisture for optional accounting.

    Never mutate the original requested tasks or set a missing observation to a
    fabricated default. Explicit conflicts were checked during reconciliation.
    """
    if row.get('cached_history_verified') is not True:
        return
    actual = row.get('cached_room_profiles')
    if not isinstance(actual, dict):
        return
    from .model import MODE_TASKS
    for key, job in batch['jobs'].items():
        item = actual.get(job['segment'])
        if not isinstance(item, dict):
            continue
        mode, passes, wetness = item.get('mode'), item.get('passes'), item.get('wetness')
        if mode in MODE_TASKS:
            batch.setdefault('learning_modes', {})[key] = mode
        if type(passes) is int and 1 <= passes <= 3:
            batch.setdefault('learning_passes', {})[key] = passes
        if type(wetness) is int and 1 <= wetness <= 32:
            batch.setdefault('resource_profile', {}).setdefault(key, {})['wetness'] = wetness
