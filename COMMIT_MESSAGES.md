# Commit Title

v0.1.16 – Safe Batch Recovery and Completion Diagnostics

# Commit Description

- Tolerate shrinking active segment lists after a verified matching start without inferring completion from missing segments.
- Reject foreign segments, contradictory completion events and premature terminal results while robot or station activity is reported.
- Accept native integer and numeric string blocked-room identifiers with duplicate detection.
- Recover unresolved reservations after sustained verified docked telemetry, requeue unconfirmed rooms with retry delays and preserve settled outcomes.
- Exclude unresolved resource observations from consumption calibration.
- Separate running and review-required room states and notify users about blocked queues and recovery.
- Add compact native Home Assistant diagnostics and retain observed segment mismatches.
