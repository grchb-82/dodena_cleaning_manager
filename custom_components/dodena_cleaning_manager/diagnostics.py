"""Compact HA diagnostics without maps, network details or NFC identifiers."""
import math

from . import room_config
from .completion import BUSY_FLAGS, history_entries, history_interrupted, segment_set


def scalar(value):
    """Only bounded, JSON-safe scalar values from the allowlisted fields."""
    if type(value) is str:
        return value[:160]
    if type(value) is bool or value is None:
        return value
    if type(value) in (int, float) and abs(value) <= 1e15 and math.isfinite(value):
        return value
    return None


async def async_get_config_entry_diagnostics(hass, entry):
    manager = entry.runtime_data
    # Keep one coherent queue snapshot; no awaits, physical commands or cloud calls.
    result = {'robots': [], 'waiting_count': sum(bool(room.get('pending'))
                                               for room in manager.state['rooms'].values())}
    for index, robot in enumerate(sorted(manager.assigned_robots()), 1):
        snapshot = manager.telemetry(robot)
        batch = manager.state['active'].get(robot, {})
        evidence = batch.get('evidence') or {}
        row = {'robot': index, 'telemetry': {key: scalar(snapshot.get(key)) for key in
                ('state', 'robot_state', 'task_type', 'map_id', 'count', 'task_status', 'error', 'wash_status',
                 'empty_status', 'docked', 'current_segment', 'cleaned_area', 'cleaning_time',
                 'cleaning_mode', 'customized_cleaning', *BUSY_FLAGS)},
               'batch': {key: scalar(batch.get(key)) for key in ('at', 'command_at', 'status', 'resumed_at')},
               'requested_segments': [job['segment'] for job in batch.get('jobs', {}).values()],
               'settled_segments': [batch['jobs'][key]['segment'] for key in batch.get('settled', {})],
               'evidence': {key: scalar(evidence.get(key)) for key in ('map_id', 'count', 'history_at',
                       'matched', 'invalid', 'review', 'awaiting_late_room_evidence', 'confirmation_source')},
               'history': []}
        for key in ('completed', 'skipped', 'observed_segments'):
            values = segment_set(evidence.get(key))
            row['evidence'][key] = sorted(values) if values is not None else None
        conflict = evidence.get('room_conflict') or {}
        row['room_conflict'] = {'field': scalar(conflict.get('field')),
                                'segments': sorted(segment_set(conflict.get('segments')) or [])}
        row['delivery_confirmed_by_observation'] = scalar(evidence.get('delivery_confirmed_by_observation'))
        row['manual_pending_count'] = sum(1 for v in manager.state.get('manual_queue', {}).values()
                                          if v.get('robot') in (None, robot))
        row['dispatch_cooldown'] = {key: scalar(manager.state.get('dispatch_cooldowns', {}).get(robot, {}).get(key))
                                    for key in ('at', 'code')}
        row['learning_sources'] = sorted(snapshot.get('learning_sources', {}))
        row['learning_issues'] = [scalar(room.get('room_learning_issue'))
                                  for key, room in manager.state['rooms'].items()
                                  if room.get('room_learning_issue') and key in manager.rooms
                                  and any(item['vacuum'] == robot for item in room_config.mappings(manager.rooms[key]))]
        marker = batch.get('recovery_dock') or {}
        row['dock_observation'] = {key: scalar(marker.get(key)) for key in ('first', 'last', 'map_id', 'count', 'history_at', 'review')}
        wait = batch.get('completion_wait') or {}
        row['completion_wait'] = {key: scalar(wait.get(key))
                                  for key in ('first', 'last', 'review', 'stalled', 'mop_phase')}
        issue = manager.state.get('completion_errors', {}).get(robot, {})
        row['last_completion_issue'] = {key: scalar(issue.get(key)) for key in ('code', 'at', 'recovered', 'original_code')}
        for key in ('active_segments', 'completed_segments', 'skipped_segments'):
            values = segment_set(snapshot.get(key))
            row['telemetry'][key] = sorted(values) if values is not None else None
        for item in sorted(history_entries(snapshot), key=lambda r: r['timestamp'], reverse=True)[:5]:
            row['history'].append({key: scalar(item.get(key)) for key in
                                   ('timestamp', 'completed', 'status', 'cleaned_area', 'cleaning_time')})
            row['history'][-1]['interrupted'] = history_interrupted(item)
            row['history'][-1]['cached_history_verified'] = item.get('cached_history_verified') is True
            for field in ('saved_map_id', 'cached_progress_end', 'mop_wash_count', 'dust_collection_count'):
                row['history'][-1][field] = scalar(item.get(field))
            row['history'][-1]['active_segments'] = sorted(segment_set(item.get('active_segments')) or [])
        intents = manager.state.get('immediate_requests', {})
        row['immediate_requests'] = [{'at': scalar(intent.get('at'))} for intent in intents.values()
                                     if intent.get('robot') == robot]
        interruption = manager.state.get('interruptions', {}).get(robot, {})
        row['interruption'] = {key: scalar(interruption.get(key)) for key in ('at', 'map_id', 'count')}
        row['interruption']['active'] = bool(interruption)
        row['interruption']['completed_count'] = len(interruption.get('completed', []))
        for kind in ('stop_cleaning', 'return_to_base', 'dock'):
            row['interruption'][kind] = {key: scalar(value) for key, value in interruption.get(kind, {}).items()
                                         if key in ('at', 'attempts', 'first', 'last', 'count')}
        order = batch.get('mop_order', {})
        row['mop_order'] = {key: order[key] for key in ('segments', 'toilets', 'types', 'planned_switches_avoided') if key in order}
        row['sequence_restoration_pending'] = robot in manager.state.get('sequence_restore', {})
        result['robots'].append(row)
    return result
