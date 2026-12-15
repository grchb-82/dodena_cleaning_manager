# DODENA Cleaning Manager v0.1.21

**Cleaning Completion Recovery and Home Assistant Compatibility**

## Fixes

- Restore acknowledged cleaning commands after Home Assistant reaches its running state and a 90-second stabilization period. Recover missing room-start evidence only from matching observations, not idle history alone.
- Reconcile late explicit room completion and skipped-segment results even when Dreame has cleared the active-room list. Require a matching command, map, counter increment and fresh room history.
- Distinguish current robot or station errors from historical cleaning interruptions. Interpret explicit no-interruption markers consistently in completion, room learning and resource accounting.
- Wait for five minutes of continuous safe dock observations before requeuing unresolved rooms, with a minimum command age of 15 minutes. Restart the observation window when history or review progress changes.
- Classify normal station and telemetry waits as informational. Report stalled terminal telemetry separately without treating an unverified cleaning as successful.
- Preserve confirmed room results and learned measurements; update room intervals only when completion is confirmed. Exclude interrupted resource observations from calibration.
- Use the Home Assistant DeviceInfo constructor for resource entities while preserving their existing device identity.

## Diagnostics

- Include bounded robot status, station status, cleaning counter, active flags and history-result indicators in completion issue diagnostics.
- Expose restart and dock observation timing and stalled completion waits in the integration diagnostics.

## Upgrade

- Install version 0.1.21 and restart Home Assistant. For manually registered Lovelace resources, update the URL to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.1.21`.
- Allow startup and completion reconciliation to finish before manually resolving an active job. If history or segment evidence remains ambiguous, unconfirmed rooms remain reserved until safe recovery or explicit manual resolution.
