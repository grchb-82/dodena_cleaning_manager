# Commit title

Fix batch completion using cached Dreame history and map-based learning

# Commit notes

- Reconcile completed room batches against locally cached Dreame history, stable map IDs, normal completion progress and matching command evidence.
- Recover matching cleaning outcomes after restarts and uncertain delivery, preserving explicit failures and previously settled rooms.
- Treat intermediate battery recharging as active work and allow late history evidence within bounded recovery windows.
- Use validated historical end timestamps, cleaning profiles, mop-wash counts and dust-emptying counts.
- Derive separately labelled geometric and calibrated room-area estimates without replacing direct observations.
- Expose area quality and compact cache-evidence diagnostics; fall back to public telemetry when the vendor cache is unavailable.
- Release version 0.1.25.
