"""Persist room-specific outcomes without guessing unobserved results."""


def failure_code(reason):
    text = reason.casefold()
    if 'door' in text:
        return 'blocked_by_door'
    if 'obstacle' in text:
        return 'blocked_by_obstacle'
    return 'blocked'


def outcomes(batch, successful, failed, blocked, at, *, source='dreame'):
    result = {}
    for key, job in batch['jobs'].items():
        segment = job['segment']
        if segment in failed:
            reason = blocked.get(segment)
            result[key] = {'result': 'failed', 'code': failure_code(reason) if reason is not None else 'skipped',
                           'detail': reason or 'Skipped segment', 'at': at, 'source': source}
        elif segment in successful:
            result[key] = {'result': 'success', 'code': 'none', 'at': at, 'source': source}
    return result


def manual_outcomes(batch, successful, at):
    return {key: {'result': 'success' if key in successful else 'failed',
                  'code': 'none' if key in successful else 'manual_not_confirmed',
                  'at': at, 'source': 'manual'}
            for key in batch['jobs'] if key not in batch.get('settled', {})}


