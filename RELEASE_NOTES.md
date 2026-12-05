# DODENA Cleaning Manager v0.1.2

**Experimental release.** This release adds resource-aware batching to reduce separate robot starts. It does not claim measured water savings or verified hardware compatibility.

## Fixes (prioritized)

- Preserve the original waiting age and urgency when a failed batch is merged into a newer pending request, while retaining the newer request ID.
- Snapshot room mappings and compare the current options before dispatch so that in-place changes cannot bypass the stale-configuration guard.
- Reject fractional segment IDs rather than silently coercing them to integers; use validated number selectors for new settings.

## Added

- Per-robot batch optimization with a default minimum of three distinct pending rooms and a four-hour release deadline.
- Optional area threshold, maximum room count, per-room area and waiting-time overrides, and urgent requests.
- Opt-in lookahead that fills an already released batch with soon-due rooms, without triggering a standalone cleaning.
- German and English options flow labels.
- Queue attributes for urgency and original waiting time; active batches report their release reason and early rooms.
- Pure `optimizer.py` module, independent of Home Assistant and the robot adapter.

## Safety and compatibility

- Dispatch remains restricted to local XX:30 windows, at most one segment command per robot per window. Urgency does not bypass this schedule or robot readiness.
- Reservations are verified in persistent storage before sending. Existing restart and uncertain-dispatch safeguards remain in place.
- Overdue jobs precede new urgent work. Unselected rooms remain pending. A waiting deadline releases work at a scheduled check; it is not a guaranteed start time.
- If a reserved batch is safely cancelled before a command attempt, speculative lookahead rooms are restored.
- The Dreame adapter, integration domain, room identifiers and existing entity unique IDs remain unchanged. No storage schema migration is necessary; absent optional fields use defaults.

## Upgrade notes

Back up Home Assistant, disable automatic dispatch, resolve active batches and replace the integration files without deleting the config entry. Restart Home Assistant. Optimization defaults apply to both new and existing robots; the global dispatch switch retains its saved value. Disable per-robot optimization to restore the previous send-all-pending behavior. Configure and verify room mappings before re-enabling dispatch.

## Validation

65 local unit/regression tests passed: 33 previous scenarios (legacy-policy fixture and intentional retry-age assertion updated), plus 32 additional tests. Python compilation, JSON/YAML parsing, German/English translation-key parity, baseline file comparison and fresh ZIP extraction tests were performed. See `QUALITY_REPORT.md` and `TEST_RESULTS.txt`.

## Known limitations

- No real Home Assistant runtime, options flow rendering, physical robot, or Marketplace acceptance test was performed.
- Automatic verification of successfully cleaned rooms is still not implemented; resolve active batches manually or using verified external automation.
- No separate vacuum/mop intervals or dynamic cleaning mode switching. The documented Dreame segment action has no direct cleaning-mode parameter; device-specific capability and state handling need verification.
- No map switching/validation, Matter support, water metering, or control of internal mop-washing frequency. Water savings depend on actual robot behavior and are not measured by this release.
