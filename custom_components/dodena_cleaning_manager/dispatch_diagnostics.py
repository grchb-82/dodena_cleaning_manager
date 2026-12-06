"""Pure grouping of dispatch blockers, without queue mutation or HA actions."""
from . import model, room_config


def blocked_requests(rooms, state, effective, start_allowed, mapping_valid, *,
                     only_robot=None, only_rooms=None):
    """Return grouped reasons for pending rooms that have no eligible assignment."""
    reasons = {}
    duplicate_robots = {robot for robot, _ in room_config.conflicts(rooms)}
    for key, config in rooms.items():
        if (only_rooms is not None and key not in only_rooms) or effective[key]['vacuum']:
            continue
        if (not state['rooms'][key]['pending'] or not model.room_enabled(state, key)
                or model.in_flight(state, key)):
            continue
        assignments = room_config.mappings(config)
        if only_robot is not None:
            assignments = [item for item in assignments if item['vacuum'] == only_robot]
        if not assignments:
            if only_robot is None:
                reasons.setdefault(('unassigned', 'no_assignment', 'No robot assigned to room'), []).append(key)
            continue
        robot = assignments[0]['vacuum']
        if robot in state['active']:
            # Normal queued work behind an active batch is not an error.
            # Do not overwrite an existing uncertain-dispatch diagnostic.
            continue
        if robot in duplicate_robots:
            code, detail = 'duplicate_mapping', 'Duplicate segment assignment'
        elif not any(start_allowed(item['vacuum']) for item in assignments):
            code, detail = 'outside_window', 'Cleaning start window is closed'
        elif not any(mapping_valid(item) for item in assignments):
            code, detail = 'map_mismatch', 'Assigned map or segment is not active/valid'
        else:
            code, detail = 'robot_not_ready', 'No eligible robot assignment is ready'
        reasons.setdefault((robot, code, detail), []).append(key)
    return reasons
