# Commit title

Improve stalled cleaning recovery and quarter-hour scheduling

# Commit notes

- Distinguish stalled undocked robots and paused station operations from normal completion waits, preserving unresolved reservations until safe recovery.
- Reset stall observation when completion evidence advances and expose detailed history-cache and geometry diagnostics.
- Schedule automatic queue checks every 15 minutes and align start forecasts and collection planning with the new cadence.
- Reconsider queued work after a fully confirmed batch when the robot is safely ready, respecting automatic dispatch conditions.
- Fall back to decoded map geometry when optimized pixel coverage is incomplete.
- Display current cleaning progress, reported room outcomes and unresolved review states, and normalize duplicate maintenance labels.
- Release version 0.1.26.
