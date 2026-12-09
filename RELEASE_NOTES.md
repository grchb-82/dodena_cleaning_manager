# DODENA Cleaning Manager v0.1.17

## Priority Room Cleaning and Mop-Aware Ordering

### Fixes and priority cleaning

- Explicit **Clean room now** bypasses room and robot time windows, room pause, retry delays and batch thresholds.
- Persist priority requests and process them without waiting for the hourly dispatch slot, including when automatic dispatch is disabled.
- Request a controlled stop of an active cleaning task and wait for verified inactive docked telemetry before sending the single-room request.
- Retain positively correlated completed rooms and requeue unfinished managed rooms without a new failure count or interruption-related retry delay.
- Protect against concurrent starts, repeated stop commands and stale interruption observations after reload.
- Expose pending priority requests on room entities and in queue attributes.

### Mop-aware ordering

- Read available Dreame room mop assignments and group matching mop types together.
- Prefer the reported mounted mop when its type can be interpreted.
- Add an explicit toilet designation per room. Place toilets last within their respective mop group.
- Persist the original complete map sequence, verify the planned sequence before dispatch and restore the original after the reservation ends, provided the selected map and observed sequence still match.
- Preserve externally changed sequences rather than overwriting them.
- Expose planned mop ordering in diagnostics.

### Requirements and limitations

- Physical device readiness, verified map and device identity, station activity and error checks remain mandatory. A priority request may wait when safe interruption or dispatch cannot be established.
- An interrupted external cleaning task cannot be reconstructed by Cleaning Manager.
- Incomplete or ambiguous consumption observations are excluded from calibration.
- Mop-aware ordering requires supported Dreame room assignments and a verifiable complete map sequence. A pending restoration on another map can delay dispatch.
- The mounted-mop reading is an ordering hint, not an independent hardware measurement.
- No additional washing or cleaning batches are generated to force a mop wash. Actual execution and washing remain controlled by the robot.

### Upgrade

1. Back up Home Assistant and disable automatic dispatch.
2. Allow the robot to finish and dock; install the update and restart Home Assistant.
3. In room configuration, designate toilets explicitly.
4. Check the priority request indicator and the robot's cleaning sequence before resuming automatic dispatch.

### Release status

Experimental
