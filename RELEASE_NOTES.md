# DODENA KATHARCH v0.2.3

## Fixes

- A fresh scan of a room's priority NFC tag can retry a suspended priority request after a pre-dispatch failure. The original job, its queue position and its cleaning profile are retained.
- Repeated scans of an already queued request do not create extra cleaning jobs. Events fired before the recorded failure cannot rearm it.
- Retried requests wait for ongoing cleaning to finish and for safe robot readiness, the assigned map and open configured doors. Required room settings are checked again before the cleaning command. If preparation fails again, the request is suspended without reserving the robot or repeatedly attempting to start.

## Upgrade

Back up Home Assistant and let ongoing cleaning finish before applying the update. Restart Home Assistant and reload the browser. If using the manually registered Lovelace card, update its module URL to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.2.3-katharch`.

Correct the cause of an existing priority start failure, then scan the priority tag or select **Clean now**. For an unsupported Dreame room property, select a supported room setting or inherit the Dreame setting as appropriate. Cancel an incompatible queued one-time profile and recreate it with supported values.
