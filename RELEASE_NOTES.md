# v0.1.4 – Flexible Room Management and Robot Assignment

**Experimental release.**

## Fixes first

- Serialize configuration changes with queue mutations and dispatch reservations; reject stale runtime operations during configuration changes.
- Prevent room removal while a job is queued or reserved. Refuse to load externally altered configurations that orphan unresolved work.
- Keep archived internal room IDs reserved so old room-key service calls cannot target a newly created room.

## Features

- Empty initial configuration for new installations; existing rooms are retained.
- Add, rename, remove, pause and resume rooms through Home Assistant without YAML helpers.
- Import existing Home Assistant areas or associate them with individual room devices.
- Discover Dreame segments from the selected map and bind new or existing rooms to them. Recheck map name, optional map ID and segment existence before sending.
- Configure a primary robot and ordered fallback robots with independent segment IDs. Each room is assigned to at most one robot per dispatch window; no fallback is attempted after a command has been attempted.
- Preserve hourly XX:30 batching and per-robot resource-aware optimization. Queued room attributes now include enabled state and candidate assignments.
- Remove only registry entries owned by the removed room and this integration. Keep approved DODENA branding unchanged.

## Upgrade

Back up Home Assistant, disable automatic dispatch, resolve active batches, replace integration files and restart. Do not remove the integration. Existing room keys, active/queued jobs, intervals, entity unique IDs and policies remain compatible. Rooms are enabled by default unless paused. New assignments and map constraints are optional. The previous preset list is not created for fresh installations.

## Known limitations

- Tested locally with isolated HA doubles; full HA runtime, GUI rendering, actual Dreame attributes and physical robot operation still need validation.
- Discovery depends on available selected-map attributes and does not switch maps. Legacy/manual mappings without map metadata require a correct active map. Map changes preserving identical identifiers are not detectable.
- Fallback selection is deterministic and availability-based, not a global fleet optimizer. Only configure fallback robots that can reach the same physical room.
- Automatic successful-room detection, separate vacuum/mop modes and Matter support are not implemented. Explicit batch resolution remains necessary.
- After an interrupted configuration update, reload the integration if its runtime remains locked. A removed room's archived key is not reusable; Home Assistant may recycle generated entity IDs independently.
