# v0.1.6 — Restore Room Cleaning Interval Configuration

Experimental release for Home Assistant 2026.10 or later (minimum target, not a live runtime compatibility guarantee).

## Fixes and improvements

- Restore the room cleaning interval field when creating or editing a room.
- Allow interval entry during HA area import and direct Dreame room discovery. Leaving the optional discovery field blank preserves the existing interval, or defaults to disabled for a new room.
- Display the current persisted interval rather than an old configuration value. Accept whole hours from 0 to 720, with 0 disabling automatic due checks.
- Apply explicit options changes exactly once after a successful reload. The existing Number entity remains authoritative for later changes; restarts do not reapply stale options.
- Preserve pending requests, room IDs, map assignments, existing entity IDs, branding and resource-aware batch scheduling at XX:30.
- Add regression tests for multi-step configuration, validation, persistence, failed writes and subsequent Number edits.

## Upgrade

Back up Home Assistant, disable automatic dispatch, resolve active batches and replace the integration files. Do not remove the integration. No manual migration of existing intervals is required. After reload, check the room configuration and re-enable dispatch. Editing options reloads the integration as before; avoid doing so during active cleaning because existing completion correlation is invalidated on reload.

## Limitations

This update does not add separate vacuum/mop intervals or alter the robot's cleaning settings. Interval 0 does not cancel already queued jobs. Automatic completion still requires sufficient correlated evidence; physical robot and live HA GUI tests remain pending. No new dependencies or external access are introduced.

See `QUALITY_REPORT.md` and `TEST_RESULTS.txt` for local verification.
