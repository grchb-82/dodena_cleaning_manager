# DODENA Cleaning Manager v0.1.10

## Room Cleaning Reliability and Dispatch Diagnostics

### Bug Fixes

- Fix premature profile preparation failures when changing the room cleaning mode makes dependent controls available.
- Wait for room settings and options to become available after a mode change before applying and confirming them.
- Recognize customized cleaning through the verified robot switch when the vacuum attribute is missing; reject conflicting reports.
- Reject disabled room entities and unsupported profile options explicitly.
- Validate numeric room segment requests before dispatch, without falling back to zone or whole-map cleaning.
- Correlate cleaning history with the actual command time and account for Dreame's whole-second timestamps.
- Observe additional robot state changes and collect matching completion evidence while returning or paused.
- Reject non-room cleaning evidence without recording successful room cleaning timestamps.
- Handle unknown, unavailable and malformed room timestamps in interval scheduling and timestamp sensors.

### Diagnostics

- Add a persistent **Last start error** sensor with per-robot error codes, details, affected rooms, and available batch and segment identifiers.
- Report preparation errors, unavailable controls, failed dispatch guards, invalid mappings and uncertain commands.
- Record the segment service and command time in active batch diagnostics.
- Report missing or conflicting completion evidence for manual review.

### Requirements and Limitations

- Explicit room profiles require customized cleaning to be enabled in Dreame. Unsupported or unavailable settings prevent dispatch rather than silently changing the requested profile.
- A failed profile preparation can leave previously applied Dreame settings in place.
- Uncertain commands and insufficient completion evidence require manual review; no automatic duplicate start is issued.
- Automatic completion requires sufficient matching room telemetry from the robot.

### Upgrade Instructions

1. Disable automatic dispatch and resolve active cleaning batches.
2. Create a Home Assistant backup.
3. Install v0.1.10 and restart Home Assistant.
4. Verify customized cleaning and the configured room profiles.
5. Test a single-room start within the allowed cleaning window.
6. Inspect the Last start error sensor and Dreame cleaning history if the start fails.
7. Enable automatic dispatch after confirming correct operation.

### Release Status

Experimental
