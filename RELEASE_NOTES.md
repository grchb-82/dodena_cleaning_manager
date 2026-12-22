# DODENA KATHARCH v0.2.2

## Fixes

- Correctly recognize a Dreame mop change when Home Assistant reports an idle vacuum while the previous cleaning mode is still present. Transient conflicting segment events no longer invalidate an otherwise verifiable cleaning run.
- Suspend priority requests when preparation fails before a cleaning command is sent. The original request and profile remain queued, but the robot can process other eligible rooms.
- Display the priority start failure in the room and overview pages. Select **Clean now** to explicitly retry after correcting the cause, or **Cancel request** to discard the queued request.
- Prevent a priority request with an invalid floor assignment from reserving the robot.
- Do not offer unsupported room profile values when the required Dreame registry entity is known to be absent on the verified active map.

## Installation

Back up Home Assistant and let any ongoing cleaning finish before applying the update. Restart Home Assistant and reload the browser. If using the manually registered Lovelace card, update its module URL to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.2.2-katharch`.

Cancel any previously queued incompatible one-time profile and recreate the request with supported settings. Existing unverified historical results are not automatically rewritten.
