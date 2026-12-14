# Commit message

## Title

Fix cleaning completion and adaptive resource learning

## Description

- Correlate Dreame start and completion events with fresh room history and handle docked drying without premature completion.
- Read registry-owned telemetry and supported vacuum attributes, including room IDs, cleaning counters and station status.
- Learn confirmed single-room cleaning area independently of duration, cleaning mode and resource calibration.
- Use reconciled per-room measurements for mixed-mode resource accounting and count station water-refill phases as part of the same mop wash.
- Learn area from unambiguous externally initiated single-room runs without changing the cleaning queue.
- Prevent duplicate room observations and resource accounting; expose room learning and tank calibration diagnostics.
- Release version 0.1.20.
