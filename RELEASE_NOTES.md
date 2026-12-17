# DODENA Cleaning Manager v0.1.25

## Historical Cleaning Reconciliation and Map-Based Learning

### Fixes

- Confirm matching room batches from cached Dreame v2.0.5 history when live room results are missing, including after Home Assistant restarts and uncertain dispatches.
- Correlate the saved map ID, requested and visited segments, fresh history, cleaning counter and normal overall completion; preserve explicit skipped, blocked and previously settled room outcomes.
- Use the validated historical end step rather than the history start timestamp, and treat intermediate battery recharging as a normal running-job phase.
- Allow bounded reconciliation of late history metadata before safely requeueing unresolved work.

### Adaptive learning and resource accounting

- Display geometric room-area estimates from locally available saved maps and separate calibrated estimates from comparable confirmed historical batch geometry.
- Distinguish geometric estimates, calibrated estimates, direct measurements and consistent learned areas in the planning card.
- Use correlated historical cleaning profiles, mop-wash counts and dust-emptying counts without treating an interrupted tank cycle as a valid calibration.
- Add compact historical evidence diagnostics. The read-only Dreame cache adapter falls back to public telemetry if compatible cached data is missing; it does not download maps or send commands to Dreame.

### Installation

Install over v0.1.24 and restart Home Assistant. Refresh the Lovelace resource to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.1.25`. Cached historical map support targets the Dreame v2.0.5 object layout. Geometric areas are estimates, not direct coverage measurements; water consumption still requires confirmed tank cycles.
