"""Passive, single-room learning from an observed external run.

No queue settlement, service calls, tank accounting or import of old history.
The baseline is deliberately in memory: a restart cannot bridge an observation gap.
"""
from datetime import timedelta
import math
from . import robot_health
from . import completion, profiles, room_config, room_learning

MAX_GAP = timedelta(seconds=90)
MAX_RUN = timedelta(hours=12)


class ExternalLearning:
    def __init__(self):
        self.observed = {}

    def forget(self, robot):
        self.observed.pop(robot, None)

    def observe(self, state, configs, robot, snapshot, now):
        previous = self.observed.get(robot)
        if previous and (now < previous['seen'] or now - previous['seen'] > MAX_GAP):
            previous = None
            self.forget(robot)
        map_id = snapshot.get('map_id')
        count = snapshot.get('count')
        if (type(map_id) is not int or type(count) is not int or count < 0
                or snapshot.get('state') in (None, 'unknown', 'unavailable')):
            self.forget(robot)
            return
        if previous and (map_id != previous['baseline']['map_id']
                         or count not in (previous['baseline']['count'], previous['baseline']['count']+1)):
            previous = None
            self.forget(robot)
        active = completion.segment_set(snapshot.get('active_segments'))
        if previous and 'room' in previous:
            previous['seen'] = now
            if now - previous['start'] > MAX_RUN:
                self.forget(robot)
                return
            if (snapshot.get('state') in ('cleaning', 'paused', 'returning') and
                    (snapshot.get('segment_cleaning') is False and snapshot.get('state') == 'cleaning'
                     or snapshot.get('zone_cleaning') is True or snapshot.get('spot_cleaning') is True
                     or snapshot.get('shortcut_task') is True or snapshot.get('mapping') is True
                     or snapshot.get('task_status') in ('zone_cleaning', 'spot_cleaning', 'auto_cleaning', 'fast_mapping')
                     or (active is not None and active and active != {previous['segment']})
                     or (snapshot.get('active_segments') is not None and active is None))):
                self.forget(robot)
                return
            if (robot_health.blocks_observation(snapshot) or
                    snapshot.get('skipped_segments') not in (None, [], ())):
                self.forget(robot)
                return
            if (completion.terminal_state(snapshot) and not completion.terminal_busy(snapshot)
                    and snapshot.get('task_status') == 'completed' and count == previous['baseline']['count']+1):
                rows = [r for r in completion.history_entries(snapshot)
                        if r['timestamp'] > previous['baseline']['history_at']
                        and math.floor(previous['start'].timestamp()) <= r['timestamp'] <= now.timestamp()]
                if not rows:
                    return  # history may be published after the counter
                self.forget(robot)
                if len(rows) != 1:
                    return
                row = rows[0]
                area = room_learning.measure(row.get('cleaned_area'), 'm²')
                if (area is None or not completion.room_history(row) or row.get('completed') is not True
                        or completion.history_interrupted(row) or row.get('blocked_rooms')
                        or not robot_health.permits(snapshot) or row.get('map_id', map_id) != map_id):
                    return
                key = previous['room']
                binding = room_learning.identity(robot, map_id, previous['segment'])
                if key not in configs or key not in state['rooms'] or not room_learning.mapped(configs[key], binding):
                    return
                # The external cleaning profile is not controlled by DODENA.
                # Preserve area only, under the inherited pass/profile setting.
                profile = list(profiles.DEFAULTS.values())
                room_learning.save_sample(state['rooms'][key], configs[key], binding, 'inherit', profile,
                                          area, None, f'external:{row["timestamp"]}', now,
                                          'external_single_room_history', row['timestamp'])
            return
        if (previous and snapshot.get('state') == 'cleaning' and snapshot.get('docked') is not True
                and active and len(active) == 1 and (snapshot.get('segment_cleaning') is True or
                    (snapshot.get('segment_cleaning') is None and snapshot.get('task_status') == 'room_cleaning'))
                and not any(snapshot.get(flag) is True for flag in ('zone_cleaning', 'spot_cleaning', 'mapping', 'shortcut_task'))):
            segment = next(iter(active))
            binding = room_learning.identity(robot, map_id, segment)
            candidates = [key for key, cfg in configs.items() if room_learning.mapped(cfg, binding)]
            if len(candidates) == 1 and candidates[0] in state['rooms']:
                previous.update(room=candidates[0], segment=segment, start=previous['seen'], seen=now)
                return
        # An idle baseline with cleared segments must precede any observed run.
        baseline = completion.baseline(snapshot, map_id)
        if baseline and not completion.terminal_busy(snapshot) and robot_health.permits(snapshot):
            self.observed[robot] = {'baseline': baseline, 'seen': now}
        else:
            self.forget(robot)
