# Commit title

v0.1.12 – Room Scheduling, Cleaning Outcomes and Retry Control

# Extended description

- Preserve correlated room-specific failure reasons from Dreame history and skipped segments.
- Settle positively identified room outcomes independently of unresolved batch members.
- Prevent repeated result processing and conflicting confirmations after reloads.
- Add configurable room start windows, weekday schedules and overnight ranges.
- Add optional single-room manual window override while preserving robot restrictions.
- Add persistent room result, failure, failure streak and retry timestamp sensors.
- Add configurable retry delays and optional repeated-failure notifications.
- Exclude time-blocked rooms from batch planning and recheck timing before dispatch.
