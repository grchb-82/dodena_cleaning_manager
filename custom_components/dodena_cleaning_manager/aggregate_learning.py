"""Bounded, independent estimates from comparable successful batch totals.

These are estimates, never room observations or water calibration weights.
Only confirmed single-pass room profiles contribute. Rank-deficient systems
and inconsistent measurements cannot create estimates.
"""
import math
from . import model, profiles, room_config

MAX_ROWS = 48
MAX_ROOMS = 20
MAX_RESIDUAL = 1.0  # vendor reports rounded square metres


def solve(rows):
    """Least squares with pivoting and redundant observations; pure Python."""
    keys = sorted({key for members, _ in rows for key in members})
    n = len(keys)
    if not 0 < n <= MAX_ROOMS or len(rows) <= n:
        return {}
    if any(sum(key in members for members, _ in rows) < 2 for key in keys):
        return {}
    matrix = [[0.0] * (n + 1) for _ in keys]
    for members, total in rows:
        indices = [i for i, key in enumerate(keys) if key in members]
        for i in indices:
            matrix[i][n] += total
            for j in indices:
                matrix[i][j] += 1
    for col in range(n):
        pivot = max(range(col, n), key=lambda i: abs(matrix[i][col]))
        if abs(matrix[pivot][col]) < 1e-8:
            return {}
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        scale = matrix[col][col]
        matrix[col] = [v / scale for v in matrix[col]]
        for i in range(n):
            if i != col:
                scale = matrix[i][col]
                matrix[i] = [v - scale*w for v, w in zip(matrix[i], matrix[col])]
    result = {key: matrix[i][n] for i, key in enumerate(keys)}
    if any(not math.isfinite(v) or not 0.1 <= v <= 10000 for v in result.values()):
        return {}
    if any(abs(sum(result[key] for key in members) - total) > MAX_RESIDUAL for members, total in rows):
        return {}
    return {key: round(value, 2) for key, value in result.items()}


def signature(config, robot, map_id, segment):
    if not any(m.get('vacuum') == robot and m.get('map_id') == map_id and m.get('segment') == segment
               for m in room_config.mappings(config)):
        return None
    return list(profiles.profile(config).values())


def record(state, configs, robot, batch, area, history_at):
    """Accept only like-for-like profiles and confirmed one-pass cleanings."""
    ev = batch['evidence']
    map_id = ev['map_id']
    members = {}
    for key, job in batch['jobs'].items():
        if key not in configs:
            return
        wanted = batch.get('learning_profiles', {}).get(key)
        mode = batch.get('learning_modes', {}).get(key, job.get('executed_mode'))
        actual_pass = batch.get('learning_passes', {}).get(key)
        if (not isinstance(wanted, list) or wanted != signature(configs[key], robot, map_id, job['segment'])
                or mode not in ('sweeping', 'mopping', 'sweeping_and_mopping')
                or actual_pass != 1 or wanted[3] not in (0, 1)):
            return
        members[key] = {'segment': job['segment'], 'profile': wanted, 'mode': mode}
    if len({v['mode'] for v in members.values()}) != 1:
        return  # do not mix task area semantics within one equation
    mode = next(iter(members.values()))['mode']
    raw = state.get('area_equations', [])
    raw = raw if isinstance(raw, list) else []
    equations = []
    for item in raw[-MAX_ROWS:]:
        if (not isinstance(item, dict) or not isinstance(item.get('members'), dict)
                or not item['members'] or type(item.get('area')) not in (int, float)
                or not 0 < item['area'] <= 10000 or type(item.get('history_at')) not in (int, float)):
            continue
        if item.get('robot') == robot and item.get('map_id') == map_id:
            if any(k not in configs or not isinstance(v, dict) or
                   v.get('profile') != signature(configs[k], robot, map_id, v.get('segment'))
                   or (k in members and members[k] != v) for k, v in item['members'].items()):
                continue
        equations.append(item)
    if any(item.get('robot') == robot and item.get('map_id') == map_id
           and item.get('history_at') == history_at for item in equations):
        return
    equations.append({'robot': robot, 'map_id': map_id, 'history_at': history_at,
                      'area': area, 'mode': mode, 'members': members})
    state['area_equations'] = equations = equations[-MAX_ROWS:]
    group = [item for item in equations if item.get('robot') == robot and item.get('map_id') == map_id
             and item.get('mode') == mode]
    # Solve connected components independently so an unrelated underdetermined
    # floor/room group does not block a well-observed group.
    remaining = set(members)
    while remaining:
        component = {min(remaining)}
        while True:
            enlarged = component | {k for item in group if component & set(item['members']) for k in item['members']}
            if enlarged == component:
                break
            component = enlarged
        remaining -= component
        subset = [item for item in group if set(item['members']) <= component]
        values = solve([(set(item['members']), item['area']) for item in subset])
        for key in component:
            if key not in state['rooms'] or key not in configs:
                continue
            old = state['rooms'][key].get('room_area_estimate', {})
            if not values and isinstance(old, dict) and old.get('binding', [None, None])[:2] == [robot, map_id]:
                state['rooms'][key].pop('room_area_estimate', None)
            if key in values:
                spec = next(item['members'][key] for item in reversed(subset) if key in item['members'])
                state['rooms'][key]['room_area_estimate'] = {
                    'binding': [robot, map_id, spec['segment']], 'profile': spec['profile'],
                    'mode': mode, 'area': values[key], 'observations': len(subset)}
