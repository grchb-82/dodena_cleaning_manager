# Commit message – v0.1.9

## Title

v0.1.9 – Scoped Immediate Cleaning and Independent Schedules

## Extended description

- Fix room caps when batch optimization is disabled.
- Prevent stale configuration dialogs from overwriting live cleaning intervals.
- Compare cancellation and completion timestamps chronologically.
- Add single-room and all-room immediate cleaning buttons and actions.
- Add persistent job-only profile overrides to queued and immediate requests.
- Add independent vacuuming and mopping intervals and confirmed timestamps.
- Combine simultaneous vacuum and mop requirements in a compatible room mode.
- Add per-robot local cleaning start windows, including overnight windows.
- Select moisture controls based on positively identified room capabilities.
- Add targeted tests for concurrent dispatch, profile overrides, schedules, storage and configuration safety.

Experimental release. All 245 local tests passed; live HA and physical robot validation remain pending.
