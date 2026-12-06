# DODENA Cleaning Manager v0.1.11

## Reliable Room Completion and Adaptive Dreame Profiles

### Bug Fixes

- Resume previously verified room-cleaning evidence after integration reloads and restarts, provided the recorded command and correlation data remain valid.
- Recognize completed single-room requests using matching room history, map identity, observed segments, cleaning counter and successful completion status when completed-segment telemetry is missing.
- Correlate Dreame task completion events with fresh history and exact segment assignments for supported multi-room batches.
- Keep blocked, skipped and insufficiently evidenced rooms from being incorrectly marked as cleaned.
- Record a correlated completion observation time where available instead of always using the later confirmation time.
- Update the last request timestamp when an existing queued room is explicitly requested again, without losing its original queue age.
- Handle cleaning-mode-dependent route availability and isolate identified room-specific preparation failures before dispatch.

### Improvements

- Filter room profile choices using identifiable active-map Dreame controls and their advertised options.
- Support Standard, Quick, Intensive and Deep routes where offered by the robot.
- Allow a positively identified inapplicable optional route to be omitted with a diagnostic warning; enable strict route enforcement to reject that room instead.
- Add optional automatic activation of customized cleaning, with device-specific verification and explicit opt-in.
- Add persistent Last completion error and Profile warnings sensors with per-robot details and German diagnostic messages.

### Requirements and Limitations

- Previously invalidated, uncertain or insufficiently correlated batches still require manual review; they are not automatically restarted or accepted as successful.
- Multi-room completion requires sufficient segment-specific evidence or a matching completion event together with fresh successful history.
- The recorded completion time is a correlated observation, not necessarily the exact physical end of each room's cleaning.
- Available options depend on the robot, active map and cleaning mode. Reopen room configuration after changing the mode to refresh live choices.
- Global activation of customized cleaning is optional and remains enabled after use. Unsupported mandatory settings are not silently substituted.
- External concurrent cleaning commands cannot always be distinguished without a manufacturer-issued job identifier.

### Upgrade Instructions

1. Disable automatic dispatch and resolve any active batches.
2. Back up Home Assistant and install v0.1.11.
3. Restart Home Assistant and check the room profiles and per-robot options.
4. Perform a single-room cleaning within the allowed start window and check its completion timestamps.
5. Inspect the completion and profile diagnostics if needed before enabling automatic dispatch.

### Release Status

Experimental
