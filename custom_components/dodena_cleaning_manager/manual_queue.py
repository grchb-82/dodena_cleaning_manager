"""One-shot manual drain of existing pending requests, without interrupting runs."""
from . import model, room_config
from .completion import aware_time

RETRY_SECONDS = 300


def attempt_allowed(intent, now):
    last, current = aware_time(intent.get('last_attempt')), aware_time(now)
    return current is not None and (last is None or (current-last).total_seconds() >= RETRY_SECONDS)


def pending_ids(state, configs, robot=None):
    return {key: room['pending']['id'] for key, room in state['rooms'].items()
            if key in configs and isinstance(room.get('pending'), dict)
            and isinstance(room['pending'].get('id'), str) and model.room_enabled(state, key)
            and not model.in_flight(state, key)
            and any(robot is None or mapping['vacuum'] == robot for mapping in room_config.mappings(configs[key]))}


def valid(state, configs):
    raw = state.get('manual_queue', {})
    if not isinstance(raw, dict):
        return {}
    result = {}
    for key, intent in raw.items():
        if not isinstance(intent, dict) or key not in configs:
            continue
        robot = intent.get('robot')
        if pending_ids(state, {key: configs[key]}, robot).get(key) == intent.get('id') and isinstance(intent.get('id'), str):
            result[key] = intent
    return result


def request(state, configs, robot):
    intents = valid(state, configs)
    for key, job_id in pending_ids(state, configs, robot).items():
        intents[key] = {'id': job_id, 'robot': robot}
    state['manual_queue'] = intents


def consume(state, keys):
    for key in keys:
        state.get('manual_queue', {}).pop(key, None)
