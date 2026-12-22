# Commit title

Fix mop-change completion correlation and stalled priority cleaning

# Commit notes

- Defer transient segment conflicts during a confirmed Dreame mop change while preserving strict completion correlation.
- Suspend priority requests after confirmed pre-dispatch failures, retain their queued profiles and expose the cause without reserving the robot.
- Allow explicit retries or cancellation of suspended requests and prevent invalid map assignments from blocking eligible rooms.
- Restrict room profile choices when the required Dreame registry entity is missing.
