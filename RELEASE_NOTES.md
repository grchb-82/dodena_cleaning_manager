# DODENA Cleaning Manager v0.1.20

**Cleaning Completion and Adaptive Resource Learning Fixes**

## Fixes

- Correlate exact Dreame task-start and completion events with fresh room-cleaning history, map identity and a new cleaning count.
- Recognize docked mop drying as a terminal phase when the cleaning result is verified; wait for active station washing and refilling to finish.
- Observe registry-owned room, counter, task and history entities and use supported vacuum attributes when dedicated telemetry is unavailable.
- Learn confirmed single-room area even when duration, inherited cleaning mode or resource calibration is unavailable.
- Use reconciled per-room measurements for mixed-mode resource accounting and avoid double-counting mop washes during the station's water-refill phase.
- Prevent duplicate observations and resource accounting across repeated processing of the same history entry.

## Enhancements

- Passively learn cleaning area from a fully observed, unambiguous external single-room cleaning. External observations do not settle DODENA jobs or calibrate tank consumption.
- Display room-learning rejection reasons and water calibration status.

## Upgrade

- Install version 0.1.20 and restart Home Assistant. For manually registered Lovelace resources, update the URL to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.1.20`.
- Confirm usable tank capacities and a complete refill or emptying before starting water calibration. A full, uninterrupted calibration cycle is required to estimate consumption; ambiguous batch totals are not split into room measurements.
