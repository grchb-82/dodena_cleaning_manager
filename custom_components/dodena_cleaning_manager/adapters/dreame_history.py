"""Read-only bridge for the Dreame v2.0.5 in-memory history layout.

Never call history_map(), which can download from the cloud. Only small,
validated scalar summaries cross the adapter boundary. Missing data is normal.
"""
from datetime import datetime
import math
from ..completion import segment_set, room_history, history_interrupted

MAX_HISTORY = 5
MAX_PIXELS = 2_000_000
MODES = {'SWEEPING': 'sweeping', 'MOPPING': 'mopping',
         'SWEEPING_AND_MOPPING': 'sweeping_and_mopping'}


def name(value):
    return getattr(value, 'name', None)


def number(value, unit):
    if isinstance(value, str) and value.endswith(unit):
        try:
            value = float(value[:-len(unit)].strip())
        except ValueError:
            return None
    if type(value) in (int, float) and 0 <= value <= 100000 and math.isfinite(value):
        return value
    return None


def _pixel_areas(pixels, dims, segments):
    if dims is None or pixels is None:
        return {}
    grid, width, height = dims.grid_size, dims.width, dims.height
    if (type(grid) is not int or not 10 <= grid <= 200 or
            type(width) is not int or type(height) is not int or
            not 0 < width * height <= MAX_PIXELS or width <= 0 or height <= 0
            or pixels.shape != (width, height) or pixels.dtype.kind != 'u' or pixels.dtype.itemsize != 1):
        return {}
    import numpy as np  # already required by Dreame; optional for DODENA
    counts = np.bincount(pixels.ravel(), minlength=256)
    result = {}
    for key, segment in segments.items():
        # In this decoded format IDs 1..60 denote room floor pixels;
        # offset values and 249..255 denote other pixel classes.
        if type(key) is int and 1 <= key <= 60:
            area = float(counts[key]) * (grid / 1000) ** 2
            if 0.1 <= area <= 10000 and not getattr(segment, 'unmapped', False):
                result[key] = round(area, 2)
    return result


def room_geometry(map_data):
    """Use one consistent decoded floor raster, with raw-map fallback.

    Optimized maps can temporarily contain no room pixels or mismatched
    dimensions. Do not mix areas from different rasters or count walls.
    """
    segments = getattr(map_data, 'segments', None)
    if not isinstance(segments, dict) or getattr(map_data, 'empty_map', True):
        return {}
    def areas(pixel_attr, dimensions_attr):
        try:
            return _pixel_areas(getattr(map_data, pixel_attr, None),
                                getattr(map_data, dimensions_attr, None), segments)
        except (AttributeError, TypeError, ValueError, OverflowError, ImportError, IndexError):
            return {}

    raw = areas('pixel_type', 'dimensions')
    optimized = areas('optimized_pixel_type', 'optimized_dimensions')
    # Prefer the raster covering more known segments; ties prefer optimized.
    return optimized if len(optimized) >= len(raw) else raw


def progress_summary(progress):
    """A normal segment step means visited, not individually completed."""
    steps = getattr(progress, 'steps', None)
    if (getattr(progress, 'completed', None) is not True or getattr(progress, 'loading', None) is not False
            or not isinstance(steps, list)
            or not 1 <= len(steps) <= 256):
        return None
    if name(steps[-1].stage) != 'END' or steps[-1].completed is not True:
        return None
    profiles = {}
    times = []
    for index, step in enumerate(steps):
        if name(step.stage) == 'END' and index != len(steps) - 1:
            return None
        stamp = step.timestamp
        if type(stamp) is not int or stamp <= 0 or (times and stamp < times[-1]):
            return None
        times.append(stamp)
        if step.segment is not True:
            continue
        seg = step.segment_id
        if type(seg) is not int or not 1 <= seg <= 255 or name(step.segment_type) != 'NORMAL':
            return None
        mode = MODES.get(name(step.cleaning_mode))
        passes = step.cleaning_times
        wetness = step.wetness_level
        profile = {'mode': mode, 'passes': passes if type(passes) is int and 1 <= passes <= 3 else None,
                   'wetness': wetness if type(wetness) is int and 1 <= wetness <= 32 else None}
        if seg in profiles and profiles[seg] != profile:
            return None
        profiles[seg] = profile
    if not profiles:
        return None
    return profiles, times[0], times[-1]


def cache_metadata(item, map_data, row, *, diagnostic=None):
    """Correlate the cached object with the exact public history row."""
    def reject(reason):
        if diagnostic is not None:
            diagnostic['reason'] = reason
        return {}

    if not isinstance(item.date, datetime) or item.date.timestamp() != row.get('timestamp'):
        return reject('history_timestamp_mismatch')
    if not room_history(row) or row.get('completed') is not True or history_interrupted(row):
        return reject('public_history_not_successful')
    if (name(item.status) != 'SEGMENT_CLEANING' or item.completed is not True
            or name(item.cleaning_status) != 'COMPLETED'
            or name(item.task_interrupt_reason) not in (None, 'TASK_COMPLETED')
            or (item.task_interrupt_reason is not None and name(item.task_interrupt_reason) is None)):
        return reject('vendor_history_not_successful')
    if (map_data.history_map is not True or map_data.completed is not True
            or name(map_data.cleaning_status) != 'COMPLETED'
            or name(map_data.task_end_type) != 'NORMAL_RECHARGING'
            or map_data.last_updated != row['timestamp']):
        return reject('map_not_normal_completed_history')
    for field, unit in (('cleaned_area', 'm²'), ('cleaning_time', 'min')):
        value = number(row.get(field), unit)
        if value is None or value <= 0 or value != getattr(item, field) or value != getattr(map_data, field):
            return reject('history_measure_mismatch')
    saved = map_data.saved_map_id
    selected = segment_set(map_data.active_segments)
    if (type(saved) is not int or saved <= 0 or not selected
            or ('saved_map_id' in row and row['saved_map_id'] != saved)
            or ('active_segments' in row and segment_set(row['active_segments']) != selected)
            or ('completed_segments' in row and (segment_set(row['completed_segments']) is None
                    or not segment_set(row['completed_segments']) <= selected))
            or any(getattr(map_data, field, None) for field in ('active_areas', 'active_points', 'active_cruise_points', 'skipped_areas'))):
        return reject('map_or_segments_invalid')
    explicit = getattr(map_data, 'completed_segments', None)
    if explicit is not None and (segment_set(explicit) is None or not segment_set(explicit) <= selected):
        return reject('explicit_room_result_invalid')
    # Conservative: never infer a complete group from blocked/skipped data.
    if (item.blocked_segments or map_data.blocked_segments or map_data.skipped_segments
            or row.get('blocked_rooms') or row.get('skipped_segments')):
        return reject('blocked_or_skipped_room')
    info = progress_summary(map_data.cleaning_progress_info)
    if info is None:
        return reject('progress_incomplete_or_invalid')
    profiles, first, last = info
    if set(profiles) != selected or abs(first - row['timestamp'] * 1000) > 15 * 60 * 1000 or last < row['timestamp'] * 1000:
        return reject('progress_segments_or_time_mismatch')
    result = {'saved_map_id': saved, 'active_segments': sorted(selected),
              'cached_history_verified': True, 'cached_progress_end': last / 1000,
              'cached_room_profiles': profiles}
    for field in ('mop_wash_count', 'dust_collection_count'):
        value = getattr(map_data, field, None)
        if type(value) is int and 0 <= value <= 10000 and field not in row:
            result[field] = value
    if diagnostic is not None:
        diagnostic['reason'] = 'verified'
    return result


class CachedHistory:
    def __init__(self, hass):
        self.hass = hass
        self._geometry = {}

    def status(self, entry):
        # Registry binding was already validated by DreameAdapter. Each
        # supported Dreame config entry owns exactly one coordinator/device.
        coordinator = self.hass.data.get('dreame_vacuum', {}).get(entry.config_entry_id)
        return getattr(getattr(coordinator, 'device', None), 'status', None)

    def live_progress(self, entry):
        """Return the latest normal room-progress step, not the robot position."""
        try:
            status = self.status(entry)
            progress = getattr(status, 'cleaning_progress_info', None)
            steps = getattr(progress, 'steps', None)
            if (getattr(progress, 'completed', None) is not False
                    or getattr(progress, 'loading', None) is not False
                    or not isinstance(steps, list) or not steps):
                return {}
            step = steps[-1]
            segment, stamp = step.segment_id, step.timestamp
            if (step.segment is True and name(step.segment_type) == 'NORMAL'
                    and type(segment) is int and 1 <= segment <= 255
                    and type(stamp) is int and 0 < stamp <= 253402300799000):
                return {'progress_segment': segment, 'progress_at': stamp / 1000}
        except (AttributeError, TypeError, ValueError, OverflowError, RuntimeError):
            pass
        return {}

    def enrich(self, entry, snapshot):
        diagnostics = {}
        snapshot['cache_diagnostics'] = diagnostics
        try:
            rows = snapshot.get('history')
            if not isinstance(rows, dict):
                diagnostics['status'] = 'public_history_unavailable'
                return
            # Private proof keys are never taken from public entity attributes.
            result = {key: {k: v for k, v in row.items() if not isinstance(k, str) or not k.startswith('cached_')}
                      if isinstance(row, dict) else row for key, row in rows.items()}
            snapshot['history'] = result
            status = self.status(entry)
            history = getattr(status, '_cleaning_history', None)
            cache = getattr(status, '_history_map_data', None)
            if status is None:
                diagnostics['status'] = 'vendor_status_unavailable'
                return
            if not isinstance(history, list) or not isinstance(cache, dict):
                diagnostics['status'] = 'vendor_history_unavailable'
                return
            diagnostics['status'] = 'available'
            diagnostics['cached_maps'] = len(cache)
            diagnostics['history_items'] = len(history)
            reasons = diagnostics['rows'] = []
            # Bound diagnostic and processing work to the five latest rows.
            from ..completion import history_entries
            latest = sorted(history_entries({'history': result}), key=lambda row: row['timestamp'], reverse=True)[:MAX_HISTORY]
            for row in latest:
                reason = {'timestamp': row['timestamp']}
                reasons.append(reason)
                if row.get('completed') is not True or history_interrupted(row):
                    reason['reason'] = 'public_history_not_successful'
                    continue
                matches = [item for item in history[:MAX_HISTORY] if isinstance(item.date, datetime)
                           and item.date.timestamp() == row['timestamp']]
                if len(matches) != 1:
                    reason['reason'] = 'history_item_missing_or_ambiguous'
                    continue
                item = matches[0]
                map_data = cache.get(item.object_name) if item.object_name else None
                if map_data is None:
                    reason['reason'] = 'map_not_cached'
                    continue
                try:
                    extra = cache_metadata(item, map_data, row, diagnostic=reason)
                    if extra:
                        extra['cached_geometry'] = self._areas(entry.config_entry_id, map_data, 'history')
                        reason['geometry_segments'] = len(extra['cached_geometry'])
                        row.update(extra)
                except (AttributeError, TypeError, ValueError, OverflowError, KeyError):
                    reason['reason'] = 'unsupported_map_layout'
        except (AttributeError, TypeError, ValueError, OverflowError, KeyError, RuntimeError):
            # Unknown vendor layout: retain the public telemetry unchanged.
            diagnostics['status'] = 'unsupported_vendor_layout'

    def geometry(self, entry, map_id, *, diagnostic=None):
        def reject(reason):
            if diagnostic is not None:
                diagnostic['reason'] = reason
            return {}

        try:
            status = self.status(entry)
            if status is None:
                return reject('vendor_status_unavailable')
            maps = status.map_data_list
            if not isinstance(maps, dict) or type(map_id) is not int:
                return reject('saved_map_list_unavailable')
            data = maps.get(map_id)
            if data is None or data.saved_map is not True or data.map_id != map_id or data.temporary_map:
                return reject('saved_map_unavailable_or_mismatched')
            areas = self._areas(entry.config_entry_id, data, 'saved')
            if diagnostic is not None:
                diagnostic['reason'] = 'available' if areas else 'no_valid_room_pixels'
                diagnostic['segments'] = sorted(areas)
            return areas
        except (AttributeError, TypeError, ValueError, OverflowError, KeyError, RuntimeError, ImportError):
            return reject('unsupported_map_layout')

    def _areas(self, entry_id, data, kind):
        try:
            key = (entry_id, kind, data.map_id, data.last_updated if kind == 'history' else None)
            marker = (id(data), id(data.pixel_type), id(getattr(data, 'optimized_pixel_type', None)),
                      getattr(data, 'frame_id', None), getattr(data, 'timestamp_ms', None),
                      id(getattr(data, 'dimensions', None)), id(getattr(data, 'optimized_dimensions', None)),
                      tuple(sorted(k for k in (getattr(data, 'segments', None) or {}) if type(k) is int)))
            previous = self._geometry.get(key)
            if previous and previous[0] == marker:
                return dict(previous[1])
            areas = room_geometry(data)
            if len(self._geometry) >= 32:
                self._geometry.clear()
            self._geometry[key] = (marker, areas)
            return dict(areas)
        except (AttributeError, TypeError, ValueError, OverflowError, KeyError, RuntimeError, ImportError, IndexError):
            return {}
