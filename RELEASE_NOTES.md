# DODENA Cleaning Manager v0.1.16

## Safe Batch Recovery and Completion Diagnostics

### Bug Fixes

- Handle shrinking active segment lists after a verified matching start without treating disappeared segments as completed rooms.
- Reject foreign segments, duplicate identifiers and contradictory completion events.
- Defer successful resolution when robot or station activity contradicts a terminal state.
- Accept native integer and numeric string identifiers in Dreame blocked-room history, rejecting duplicate or malformed identifiers.
- Prevent unresolved batches from indefinitely reserving a robot when explicit terminal docked telemetry is available.

### Safe Batch Recovery

- Release sent or uncertain unresolved batches only after at least 15 minutes from command/reservation and at least two minutes of repeated explicit docked and inactive observations.
- Require completed task status, no reported error, valid map and counter, available history, idle dust collection and no active robot or mop-washing activity. Station drying alone is permitted.
- Restart the observation interval after an integration reload, a map or counter change, contradictory or missing telemetry, or an observation gap exceeding 90 seconds.
- Retain already settled room outcomes and requeue unconfirmed rooms with their original waiting age and configured retry delay using `completion_unconfirmed`.
- Invalidate ambiguous resource calibration cycles without attributing their consumption to managed jobs.
- Resume normal dispatch eligibility after durable recovery; recovery itself does not send a cleaning command.

### Queue Visibility and Diagnostics

- Add a Rooms awaiting review sensor and separate review-required rooms from running room and batch counts.
- Expose `review_rooms`, `review_count`, `reserved_rooms` and `reserved_count` in the central queue attributes.
- Provide a persistent notification for a blocked queue and update it after recovery.
- Record observed mismatching segments when available and expose the original reason after recovery.
- Add compact native Home Assistant config-entry diagnostics with allowlisted telemetry and recent history, excluding map graphics, network details, NFC identifiers and room/entity names.

### Requirements and Limitations

- Recovery requires explicit supported Dreame station, activity and task telemetry. Missing or contradictory data keep the reservation in place for manual review.
- Station observations are read from Home Assistant states; they are not independent physical measurements.
- Unconfirmed rooms may be cleaned again because no successful result is fabricated. A global completed history entry alone does not establish multi-room success.
- External commands cannot always be distinguished from managed commands by a unique vendor task identifier.
- The central running counts exclude review-required reservations. Use `reserved_count` for automation guards that require all outstanding reservations. Per-room active binary sensors continue to indicate unresolved reservations.
- Resource estimates for an interrupted or ambiguous tank cycle may remain unavailable until a new qualified maintenance baseline is established.

### Upgrade Instructions

1. Back up Home Assistant and disable automatic dispatch.
2. Allow any physically running cleaning task to finish and ensure the robot is docked. Do not mark an unresolved batch successful without room-specific confirmation.
3. Install v0.1.16 and restart Home Assistant. Do not delete the integration or its persistent queue.
4. Review the running, review-required and waiting room sensors. A legacy unresolved batch can be requeued automatically after the required terminal observations.
5. If telemetry is insufficient, download integration diagnostics and review the batch manually.
6. Review any automations that use running counts as reservation guards, then resume automatic dispatch.

### Release Status

Experimental
