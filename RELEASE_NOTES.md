# v0.1.5 — Map-aware Dreame Discovery and Cleaning Feedback

Experimental release for Home Assistant 2026.10 or later (minimum target, not a live runtime compatibility guarantee).

## Fixes

- Prevent dispatch of legacy, map-less assignments when the robot exposes numeric map metadata. Identical segment numbers on different confirmed maps are no longer treated as duplicates. Ambiguous map catalogues are rejected.
- Revalidate the map and available pre-dispatch history baseline after durable reservation. Keep queued requests if validation fails before the service call.
- Avoid applying stale multi-step room edit or fallback drafts after the room configuration changes.

## New features

- Select a robot, saved map and room using guided options forms; inactive maps can be configured without switching the robot's map. Name-based suggestions require explicit confirmation.
- Read-only capability sensor with map catalogue, room shortcut profiles and available station/cleaning settings. Zone coordinates are excluded; no settings or shortcuts are applied.
- Conservative automatic reconciliation using a persisted history/counter baseline, observed matching active segment set, per-segment success/failure evidence, and a fresh matching room-cleaning history record. Explicitly blocked or skipped segments override positive observations. New requests and original retry age remain preserved.
- Show eligible map assignments in the queue and evidence in active batch attributes.

## Upgrade

Back up Home Assistant, disable automatic dispatch, resolve active batches and replace the integration files. Do not remove the integration. On map-aware robots, explicitly bind any old map-less rooms to a map and segment using **Discover Dreame room** or **Edit room** before re-enabling dispatch. Existing room IDs, intervals, queued requests and branding remain unchanged. No automatic floor changes.

## Limitations

- No live HA or physical multi-robot validation yet. An idle diagnostic is insufficient to confirm live segment telemetry; missing or ambiguous observations require manual resolution. Restarts invalidate correlation for active batches to avoid false confirmations.
- No guaranteed external task identifier: concurrent external cleaning requests are not supported for automatic correlation. Do not start another cleaning during the controlled test.
- No automatic application of shortcut profiles, mixed cleaning modes, separate vacuum/mop intervals, automatic area extraction, room occupancy logic or Matter support in this release. Native Dreame cleaning and washing settings remain authoritative.
- Water savings have not been measured. The existing XX:30 dispatch and batch optimization rules are unchanged.

See `QUALITY_REPORT.md` and `TEST_RESULTS.txt` for local verification and test limitations.
