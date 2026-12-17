# Commit title

Fix Dreame advisory handling and expose dispatch blockers

# Commit notes

- Classify reviewed Dreame maintenance advisories separately from operational faults and missing telemetry.
- Reconcile verified cleaning outcomes and learning after mop-pad advisories, including safe recovery of unresolved jobs.
- Detect simultaneous station supply and fault conditions and expose separate maintenance advisory and operational problem entities.
- Distinguish rejected cleaning commands from failed cleaning outcomes and surface current queue blockers and previous start issues.
- Show the next automatic check separately from calendar eligibility and record collection decisions for the current queued request.
- Add timestamped health and queue diagnostics.
- Release version 0.1.27.
