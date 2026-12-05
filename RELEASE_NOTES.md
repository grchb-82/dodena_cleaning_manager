# DODENA Cleaning Manager v0.1.9

## Scoped Immediate Cleaning and Independent Schedules

### Bug Fixes

- Enforce the configured maximum batch size even when batch optimization is disabled.
- Prevent stale room dialogs and staged map-selection updates from overwriting newer cleaning interval changes.
- Compare completion and cancellation timestamps chronologically, including different UTC offsets.

### New Features

- Add **Clean room now** to start a selected room without dispatching unrelated queued rooms.
- Add **Clean all rooms now** to queue enabled, assigned rooms regardless of their intervals and attempt immediate batch dispatch.
- Add `dodena_cleaning_manager.clean_room_now` and `dodena_cleaning_manager.clean_all_now` actions.
- Accept optional job-only `profile` overrides in `request_cleaning` and `clean_room_now`.
- Add independent vacuuming and mopping intervals (0–720 hours).
- Combine vacuuming and mopping when both tasks are due, using supported room modes.
- Add separate confirmed vacuuming and mopping timestamps.
- Add per-robot daily start windows in local Home Assistant time, including overnight windows.
- Adapt the moisture fields to positively identified room capabilities where possible.

### Safety and Scheduling

- Persist queued overrides and requested cleaning tasks before attempting dispatch.
- Apply configured start windows to automatic and manual starts, with final checks before sending.
- Keep blocked or failed requests queued; prevent duplicate active jobs.
- Validate overrides, reject conflicting specialized requests and prevent invalid mode combinations.
- Respect maximum batch size and require explicit normal values for changed override parameters.

### Quality Assurance

- All 245 local tests passed (42 additional tests).
- Reproduced three defects on v0.1.8 and verified corrections.
- Test scoped dispatch, concurrency, restart persistence, storage failures, profile conflicts, independent intervals, window boundaries and DST.
- Validate Python, JSON, YAML and German/English translation keys.
- Verify archive integrity and rerun tests from the extracted release archive.

### Requirements and Limitations

- A positive separate interval takes precedence over the general cleaning interval. Separate intervals require an explicit default cleaning mode and supported Dreame room modes.
- Separate interval configuration is available in room options; no additional interval Number entities are provided.
- Previously unverified cleaning modes are not retroactively counted as vacuuming or mopping.
- One-time overrides are applied per request; Dreame retains its device-side values until another applicable configuration is written. Immediate device rollback is not implemented.
- Start windows control starts, not completion times. Blocked requests remain queued; there is no immediate automatic retry when a robot becomes free.
- Capability-based moisture fields require a positively identified room on the active map. Unknown capabilities and existing configured alternatives remain visible.
- Base-station washing settings are not controlled.
- Live Home Assistant and physical Dreame validation remain pending.

### Upgrade Instructions

1. Disable automatic dispatch and resolve active batches.
2. Back up Home Assistant.
3. Install v0.1.9 and restart Home Assistant.
4. Configure optional separate intervals and start windows.
5. Test a single-room start with customized cleaning enabled.
6. Enable automatic dispatch after verifying the result.

### Release Status

Experimental
