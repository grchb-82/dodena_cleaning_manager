"""Optional explicit history metadata; no private vendor API or cloud requests.

The history sensor may expose additional fields depending on the Dreame version.
A selected segment is not a completed segment. Map IDs are stable saved IDs,
never a temporary cleaning-map ID. No map payload or credentials are persisted.
"""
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
