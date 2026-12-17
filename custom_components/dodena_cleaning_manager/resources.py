"""Conservative, persistent resource accounting for acknowledged DODENA jobs.

The learned unit is a workload proxy, not a physical flow measurement.
No external cleaning history is imported, and estimates never authorize motion.
"""
from datetime import datetime, timedelta, timezone
from copy import deepcopy
import math
import re
from zoneinfo import ZoneInfo
from . import completion, model, resource_config as rc, detergents, room_learning

from .history_evidence import station_count
from . import water_area_learning as water_area
from .resource_cycles import MAX_SAMPLES, number, new_cycle, rate, cycle_fraction
DEBOUNCE = timedelta(seconds=30)
WATER = ('fresh_water', 'dirty_water')
TERMINAL = {'fresh_water': 'low_water', 'detergent': 'low_detergent'}


def capacity(cfg, key):
    return cfg.get({'fresh_water':'fresh_capacity', 'dirty_water':'dirty_capacity',
                    'detergent':'detergent_capacity'}.get(key, ''), 1 if key == 'dust_bag' else 0)


def signature(cfg):
    return [cfg[k] for k in ('fresh_capacity','dirty_capacity','detergent_capacity','wash_weight')]


def new_record(cfg):
    return {'signature': signature(cfg), 'cycles': {key:new_cycle() for key in rc.CYCLES},
            'maintenance': {}, 'vendor': {}, 'statuses': {}, 'days': {},
            'totals': {'jobs':0, 'area':0.0, 'vacuum_area':0.0, 'mop_area':0.0,
                       'washes':0, 'emptyings':0, 'unclassified_jobs':0, 'incomplete_observations':0,
                       'fresh_estimated_l':0.0, 'fresh_estimated_jobs':0},
            'last_job': None, 'warnings': [], 'maintenance_history':[]}


def remove_legacy_costs(record):
    """Strip retired monetary fields without changing non-financial records."""
    if not isinstance(record, dict):
        return
    record.pop('cost', None)
    record.pop('cost_days', None)
    maintenance = record.get('maintenance')
    if isinstance(maintenance, dict):
        for item in maintenance.values():
            if isinstance(item, dict):
                item.pop('cost', None)
    history = record.get('maintenance_history')
    if isinstance(history, list):
        for event in history:
            if isinstance(event, dict):
                event.pop('cost', None)


def get_record(state, robot, cfg):
    records = state.setdefault('resources', {})
    record = records.setdefault(robot, new_record(cfg))
    # Optional data corruption must never invalidate the cleaning queue.
    if not isinstance(record, dict) or not all(k in record for k in new_record(cfg)):
        record = records[robot] = new_record(cfg)
    if record['signature'] != signature(cfg):
        record['signature'] = signature(cfg)
        record['cycles'] = {key:new_cycle() for key in rc.CYCLES}
        water_area.reset(record)
    water_area.ensure(record)
    detergents.ensure(record, cfg)
    return record



def validate_record(record):
    if not isinstance(record,dict) or not all(k in record for k in new_record(rc.DEFAULTS)):
        raise ValueError('Malformed resource record')
    for key in ('cycles','maintenance','vendor','statuses','days','totals'):
        if not isinstance(record[key],dict):
            raise ValueError('Malformed resource mapping')
    if not isinstance(record['warnings'],list) or not isinstance(record['maintenance_history'],list):
        raise ValueError('Malformed resource history')
    for cycle in [record['cycles'][key] for key in rc.CYCLES] + list(water_area.ensure(record).values()):
        if (not isinstance(cycle,dict) or type(cycle['valid']) is not bool
                or number(cycle['work']) is None or not isinstance(cycle['samples'],list)
                or len(cycle['samples'])>MAX_SAMPLES
                or any(number(v) is None or v<=0 for v in cycle['samples'])
                or cycle['at'] is not None and model.room_timestamp(cycle['at']) is None
                or cycle['terminal_work'] is not None and number(cycle['terminal_work']) is None):
            raise ValueError('Malformed resource cycle')
    if any(number(record['totals'].get(k)) is None for k in new_record(rc.DEFAULTS)['totals']):
        raise ValueError('Malformed resource totals')
    for item in record['maintenance'].values():
        if not isinstance(item,dict) or model.room_timestamp(item.get('at')) is None or number(item.get('count')) is None:
            raise ValueError('Malformed maintenance')
    for item in record['vendor'].values():
        if not isinstance(item,dict) or item.get('percent') is not None and number(item['percent'],100) is None:
            raise ValueError('Malformed manufacturer telemetry')


def invalidate(record):
    for cycle in record['cycles'].values():
        cycle['valid'] = False
        cycle['terminal_work'] = None
    water_area.invalidate(record)
    detergents.invalidate(record)


def mark_maintenance(record, cfg, action, now, source, *, active=False):
    """One event per material within debounce; never infer empty/full from a scan."""
    if action not in (*rc.ACTIONS, *rc.CHANNEL_ACTIONS):
        raise ValueError('Unknown maintenance action')
    if action == 'reset_learning':
        record.pop('refill_pending',None)
        record['cycles'] = {key:new_cycle() for key in rc.CYCLES}
        water_area.reset(record)
        detergents.reset(record, cfg)
        return [action]
    keys = WATER if action == 'water_change' else (action.removesuffix('_full'),) if action in ('dirty_water_full','dust_bag_full') else (action.removesuffix('_empty'),) if action in rc.CHANNEL_ACTIONS else (action,)
    changed = []
    for key in keys:
        previous = record['maintenance'].get(key, {})
        old = model.room_timestamp(previous.get('at'))
        if (key == 'fresh_water' and previous.get('source') == 'assumed_refill'
                and source != 'assumed_refill' and not active
                and record['cycles'][key]['work'] == 0
                and water_area.ensure(record)[key]['work'] == 0):
            # A later scan can confirm the automatically detected refill,
            # without starting a second cycle or counting another service.
            previous['source'] = source
            previous['confirmed_at'] = now.isoformat()
            changed.append(key)
            continue
        if old is not None and now - old < DEBOUNCE:
            continue
        if key=='fresh_water':
            record.pop('refill_pending',None)
            if source != 'assumed_refill' and record['statuses'].get(key) != 'installed':
                record['fresh_confirmation_awaiting_clear'] = True
        if key in rc.CHANNELS:
            detergents.maintain(record, cfg, key, empty=action.endswith('_empty'), now=now, active=active)
        if key in rc.CYCLES:
            cycle = record['cycles'][key]
            # Dirty tank and dust bag are ambiguous on Dreame. Only an explicit
            # full-and-serviced confirmation can train these models.
            work = cycle['work'] if action in ('dirty_water_full','dust_bag_full') else cycle['terminal_work']
            samples = list(cycle['samples'])
            if cycle['valid'] and not active and capacity(cfg,key)>0 and number(work) is not None and work > 0:
                samples = (samples + [work])[-MAX_SAMPLES:]
            record['cycles'][key] = {'at':now.isoformat(), 'work':0.0, 'valid':not active,
                                     'samples':samples, 'terminal_work':None}
        if key in WATER:
            water_area.maintain(record, key, capacity(cfg, key), now, action, active)
        record['maintenance'][key] = {'at':now.isoformat(), 'source':source,
                                       'count':previous.get('count',0)+1,
                                       'interval_days':previous.get('interval_days',0) + ((now-old).total_seconds()/86400 if old else 0),
                                       'interval_count':previous.get('interval_count',0) + int(old is not None)}
        record['maintenance_history']=(record['maintenance_history']+[{'item':key,'at':now.isoformat(),'source':source}])[-100:]

        changed.append(key)
    return changed


def observe_vendor(record, cfg, snapshot, now, *, active=False):
    """Observe vendor states; only unambiguous low signals calibrate automatically.

    Never turn NOT_INSTALLED_OR_FULL or CHECK into measured capacity.
    An optional low-water -> installed transition assumes a complete refill.
    """
    for key, field in rc.STATUS_FIELDS.items():
        value = snapshot.get(field)
        if key == 'fresh_water':
            warning = snapshot.get('low_water_warning')
            if warning == 'tank_not_installed':
                value = 'not_installed'
            elif value not in ('not_installed', 'checking') and warning in (
                    'no_water_left', 'no_water_left_after_clean', 'no_water_for_clean', 'low_water'):
                value = 'low_water'
        if not isinstance(value, str) or value in ('unknown','unavailable'):
            record['statuses'].pop(key, None)
            if key=='fresh_water':
                record.pop('refill_pending',None)
            continue
        record['statuses'][key] = value
        cycle = record['cycles'][key]
        awaiting_clear = key=='fresh_water' and record.get('fresh_confirmation_awaiting_clear',False)
        if not active and not awaiting_clear and value == TERMINAL.get(key) and cycle['valid'] and cycle['work'] > 0 and cycle['terminal_work'] is None:
            cycle['terminal_work'] = cycle['work']
        if key in WATER and not active and not awaiting_clear and value == TERMINAL.get(key):
            water_area.terminal(record, key)
        if key=='fresh_water':
            if awaiting_clear:
                record.pop('refill_pending',None)
                if value=='installed':
                    record.pop('fresh_confirmation_awaiting_clear',None)
            elif active:
                record.pop('refill_pending',None)
            elif value=='low_water':
                record['refill_pending']=True
            elif value=='installed':
                pending = record.pop('refill_pending',False)
                if cfg['auto_refill'] and pending:
                    mark_maintenance(record, cfg, key, now, 'assumed_refill')
            elif value not in ('not_installed','checking'):
                record.pop('refill_pending',None)
    for key in rc.MATERIALS:
        percent = number(snapshot.get(key+'_left'), 100)
        hours = number(snapshot.get(key+'_time_left'))
        if percent is None and hours is None:
            # Keep learning data, but do not expose stale manufacturer values.
            old = record['vendor'].get(key)
            if old:
                old['available'] = False
            continue
        old = record['vendor'].get(key, {})
        first = old.get('first')
        if not first or (percent is not None and (old.get('percent') is None or percent > old['percent'])):
            first = {'at':now.isoformat(),'percent':percent}
        item = {'percent':percent,'hours':hours,'first':first,'available':True,
                'at':old.get('at') if old.get('percent') == percent and old.get('hours') == hours else now.isoformat(),
                'percent_at':old.get('percent_at') if old.get('percent') == percent else now.isoformat()}
        if old.get('percent') is not None and percent is not None and percent >= 95 and percent-old['percent'] >= 20:
            item['vendor_reset_at'] = now.isoformat()
        elif old.get('vendor_reset_at'):
            item['vendor_reset_at'] = old['vendor_reset_at']
        record['vendor'][key] = item


def observe_batch(batch, snapshot):
    """Count observed station episodes, never presume a missed episode was zero."""
    initial = batch.get('resource_detergent')
    if initial is not None and list(initial) != [snapshot.get('mopping_with_detergent'), snapshot.get('mop_washing_with_detergent')]:
        batch['resource_detergent_changed'] = True
    tracking = batch.setdefault('resource_observation', {'wash':None,'empty':None,'washes':0,'emptyings':0,'complete':False})
    for field, current, running in (
            ('wash', snapshot.get('wash_status'), completion.WASH_ACTIVE),
            ('empty', snapshot.get('empty_status'), ('active',))):
        old = tracking[field]
        if field == 'wash' and current not in (*running, 'idle', 'drying'):
            tracking['complete'] = False
        elif current in running and old is not None and old not in running:
            tracking['washes' if field == 'wash' else 'emptyings'] += 1
        tracking[field] = current


def begin_batch(batch, snapshot, rooms):
    batch['resource_observation'] = {'wash':snapshot.get('wash_status'), 'empty':snapshot.get('empty_status'),
                                     'washes':0,'emptyings':0,'complete':snapshot.get('wash_status') in ('idle','drying')}
    batch['resource_profile'] = {key:{'area':rooms[key].get('area',0),
        'wetness':rooms[key].get('wetness_level',0),
        'detergent_channel':rooms[key].get('detergent_channel','inherit')} for key in batch['jobs']}
    batch['resource_detergent'] = [snapshot.get('mopping_with_detergent'), snapshot.get('mop_washing_with_detergent')]


def area_value(row):
    value = row.get('cleaned_area')
    if isinstance(value, str):
        match = re.fullmatch(r'([0-9]+(?:\.[0-9]+)?)\s*m²',value)
        return number(match[1]) if match else None
    return number(value)


def split_area(batch, area, successful):
    """Classify homogeneous modes; mixed allocation requires known weights and all rooms confirmed."""
    jobs = batch['jobs']
    modes = {key: model.MODE_TASKS.get(batch.get('learning_modes', {}).get(key, job.get('executed_mode'))) for key, job in jobs.items()}
    if any(v is None for v in modes.values()):
        return None, None, None
    if len(set(modes.values())) == 1:
        tasks = next(iter(modes.values()))
        weights = {key: number(batch.get('resource_profile',{}).get(key,{}).get('area')) or 0 for key in jobs}
        # Moisture weighting is only meaningful with a common value or known room shares.
        wet = [batch.get('resource_profile',{}).get(k,{}).get('wetness',0) or 16 for k in jobs]
        factor = (1 if 'mop' not in tasks else wet[0]/16 if len(set(wet))==1 else
                  sum(weights[k]*w for k,w in zip(jobs,wet))/sum(weights.values())/16
                  if all(weights.values()) and set(successful) == set(jobs) else None)
        return area if 'vacuum' in tasks else 0, area if 'mop' in tasks else 0, factor
    weights = {key:number(batch.get('resource_profile',{}).get(key,{}).get('area')) for key in jobs}
    if set(successful) != set(jobs) or not all(weights.values()):
        return None, None, None
    total = sum(weights.values())
    vacuum = area*sum(w for k,w in weights.items() if 'vacuum' in modes[k])/total
    mop = area*sum(w for k,w in weights.items() if 'mop' in modes[k])/total
    wet = sum(weights[k]*(batch['resource_profile'][k].get('wetness') or 16) for k in jobs if 'mop' in modes[k])
    mop_weight = sum(weights[k] for k in jobs if 'mop' in modes[k])
    return vacuum, mop, wet/mop_weight/16 if mop_weight else 1


def finish_batch(record, cfg, batch, snapshot, successful, now, zone):
    """Account once, only on the same correlated history used for resolution."""
    ev = batch.get('evidence') or {}
    command = model.room_timestamp(batch.get('command_at'))
    if not completion.recorded_segment_command(batch) or not ev.get('matched') or ev.get('invalid') or command is None:
        invalidate(record)
        return
    rows = [r for r in completion.history_entries(snapshot) if r['timestamp'] > ev['history_at'] and r['timestamp'] >= math.floor(command.timestamp())]
    if len(rows) != 1 or not completion.room_history(rows[0]) or snapshot.get('count') != ev['count']+1:
        invalidate(record)
        return
    row = rows[0]
    area = area_value(row)
    if area is None or row['timestamp'] > now.timestamp():
        invalidate(record)
        return
    previous = record.get('last_job') or {}
    if previous.get('batch_id') == batch['id'] or previous.get('history_at') == row['timestamp']:
        return
    # Current reconciled per-room measurements beat missing/stale area weights.
    if set(successful) == set(batch['jobs']):
        shares, _ = room_learning.attributed_measures(batch, area, room_learning.measure(row.get('cleaning_time'), 'min'))
        if set(shares) == set(batch['jobs']):
            batch = deepcopy(batch)
            for key, values in shares.items():
                batch.setdefault('resource_profile', {}).setdefault(key, {})['area'] = values[0]
    tracking = batch.get('resource_observation',{})
    washes, emptyings = tracking.get('washes',0), tracking.get('emptyings',0)
    historical_washes = station_count(row, 'mop_wash_count')
    historical_emptyings = station_count(row, 'dust_collection_count')
    if historical_washes is not None:
        washes = historical_washes
    if historical_emptyings is not None:
        emptyings = historical_emptyings
    vacuum, mop, factor = split_area(batch, area, successful)
    complete = ((bool(tracking.get('complete')) or historical_washes is not None) and not batch.get('resource_interrupted')
                and row.get('completed') is True and not completion.history_interrupted(row)
                and set(successful) == set(batch['jobs']) and vacuum is not None and factor is not None)
    delta = {'jobs':1,'area':area,'vacuum_area':vacuum or 0,'mop_area':mop or 0,
             'washes':washes,'emptyings':emptyings,'unclassified_jobs':int(vacuum is None),
             'incomplete_observations':int(not complete),'fresh_estimated_l':0.0,'fresh_estimated_jobs':0}
    # Independent area/wash proxy: no fabricated per-room wetness weights.
    aggregate_work = None
    if ((tracking.get('complete') or historical_washes is not None) and not batch.get('resource_interrupted')
            and row.get('completed') is True and not completion.history_interrupted(row)
            and set(successful) == set(batch['jobs']) and mop is not None):
        aggregate_work = mop + cfg['wash_weight'] * washes
    if aggregate_work is not None:
        alternate = water_area.ensure(record)['fresh_water']
        alternate_rate = rate(alternate, capacity(cfg, 'fresh_water'))
        if alternate['valid'] and alternate_rate is not None:
            delta['fresh_estimated_l'] = aggregate_work * alternate_rate
            delta['fresh_estimated_jobs'] = 1
    water_area.observe(record, aggregate_work)
    detergents.account(record, cfg, batch, snapshot, complete=complete,
                       mop_work=(mop or 0)*(factor or 1), wash_work=cfg['wash_weight']*washes,
                       successful=successful)
    if not complete:
        for key in ('fresh_water','dirty_water','detergent'):
            record['cycles'][key]['valid'] = False
            record['cycles'][key]['terminal_work'] = None
        if vacuum is None or batch.get('resource_interrupted'):
            record['cycles']['dust_bag']['valid'] = False
    else:
        workload = mop*factor + cfg['wash_weight']*washes
        # No multiplication by cleaning passes: history already reports a job area.
        detergent = batch.get('resource_detergent') or (None,None)
        final_detergent = (snapshot.get('mopping_with_detergent'),snapshot.get('mop_washing_with_detergent'))
        detergent_work = ((mop*factor if detergent[0]=='on' else 0) + (cfg['wash_weight']*washes if detergent[1]=='on' else 0))
        if batch.get('resource_detergent_changed') or list(detergent) != list(final_detergent) or any(v not in ('on','off') for v in detergent):
            record['cycles']['detergent']['valid'] = False
        fresh = record['cycles']['fresh_water']
        coefficient = rate(fresh,capacity(cfg,'fresh_water'))
        if coefficient is not None:
            delta['fresh_estimated_l'] = workload*coefficient
            delta['fresh_estimated_jobs'] = 1
        for key, work in (('fresh_water',workload),('dirty_water',workload),('detergent',detergent_work)):
            cycle = record['cycles'][key]
            if cycle['at'] and cycle['valid']:
                if cycle['terminal_work'] is not None and work > 0:
                    cycle['valid'] = False  # Used after endpoint without a confirmed refill.
                else:
                    cycle['work'] += work
    bag=record['cycles']['dust_bag']
    if bag['at'] and bag['valid'] and vacuum is not None and not batch.get('resource_interrupted'):
        if row.get('completed') is True and not completion.history_interrupted(row) and set(successful) == set(batch['jobs']):
            bag['work'] += vacuum
        else:
            bag['valid'] = False
    for k,v in delta.items():
        record['totals'][k] += v
    day = datetime.fromtimestamp(row['timestamp'], timezone.utc).astimezone(zone).date().isoformat()
    daily = record['days'].setdefault(day, {k:0 for k in delta})
    for k,v in delta.items():
        daily[k] += v
    for old in sorted(record['days'])[:-90]:
        del record['days'][old]
    record['last_job'] = {'batch_id':batch['id'],'history_at':row['timestamp'],'area':area,
                          'vacuum_area':vacuum,'mop_area':mop,'observed_washes':washes,'complete_observation':complete,
                          'wash_source':'history' if historical_washes is not None else 'live',
                          'emptying_source':'history' if historical_emptyings is not None else 'live'}


def estimate(record, cfg, key, now):
    cycle, estimate_source = water_area.select(record, key, record['cycles'][key])
    fraction = cycle_fraction(cycle)
    cap = capacity(cfg,key)
    remaining = (fraction if key=='dirty_water' else 1-fraction) if fraction is not None else None
    # Unambiguous vendor warnings override numeric estimates; ambiguous ones
    # remain status warnings, not fictitious exact volumes.
    status = record['statuses'].get(key)
    if status == TERMINAL.get(key) and status is not None:
        remaining = 0.0  # usable amount up to the manufacturer's warning, not physical tank volume
    percent = None if remaining is None else round(100*remaining,1)
    litres = None if remaining is None or key=='dust_bag' or not cap else round(cap*remaining,3)
    start = model.room_timestamp(cycle.get('at'))
    future = None
    if start and fraction is not None and cycle['valid'] and cycle['work']>0 and now-start >= timedelta(hours=12):
        seconds = (now-start).total_seconds()*(1-fraction)/fraction if fraction>0 else None
        if seconds is not None and 0 <= seconds <= 365*86400:
            future = now+timedelta(seconds=seconds)
    used = round(cap*fraction,3) if fraction is not None and cap and key!='dust_bag' else None
    learning_status = ('capacity_not_configured' if not cap else
                       'refill_confirmation_required' if not cycle['at'] else
                       'cycle_interrupted' if not cycle['valid'] else
                       'awaiting_refill_confirmation' if cycle['terminal_work'] is not None and not cycle['samples'] else
                       'awaiting_full_cycle' if not cycle['samples'] else 'calibrated')
    return {'percent':percent,'litres':litres,'used':used,'forecast':future,'samples':len(cycle['samples']),
            'learning_status': learning_status,
            'source':estimate_source,'status':status,'valid_cycle':cycle['valid'], 'at':cycle['at'],
            'work':cycle['work'],'rate':rate(cycle,cap)}


def vendor_forecast(item, now):
    first = item.get('first') or {}
    at, last = model.room_timestamp(first.get('at')), model.room_timestamp(item.get('percent_at') or item.get('at'))
    percent, initial = item.get('percent'), first.get('percent')
    if at is None or last is None or percent is None or initial is None or initial<=percent or last-at<timedelta(days=1):
        return None
    seconds = (last-at).total_seconds()*percent/(initial-percent)
    return last+timedelta(seconds=seconds) if 0<=seconds<=365*86400 else None


def warnings(record,cfg,now):
    result=[]
    for key in rc.CYCLES:
        est=estimate(record,cfg,key,now)
        status=est['status']
        if status in ('low_water','not_installed','not_installed_or_full','check','low_detergent'):
            result.append(key+':'+status)
        elif (threshold := cfg.get(key+'_warning_percent', cfg['warning_percent'])) and est['percent'] is not None and (est['percent'] >= 100-threshold if key=='dirty_water' else est['percent'] <= threshold):
            result.append(key+':estimated_threshold')
    for key,item in record['vendor'].items():
        threshold = cfg.get(key+'_warning_percent', cfg['warning_percent'])
        if item.get('available') and item.get('percent') is not None and threshold and item['percent']<=threshold:
            result.append(key+':vendor_threshold')
    for key, item in detergents.estimates(record, cfg).items():
        if item['warning_percent'] and item['percent'] is not None and item['percent'] <= item['warning_percent']:
            result.append(key+':estimated_threshold')
    return sorted(result)
