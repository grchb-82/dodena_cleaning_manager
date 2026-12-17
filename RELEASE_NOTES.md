# v0.1.27 – Maintenance Advisories and Transparent Queue Diagnostics

## Fixes

- Treat the reviewed Dreame `clean_mop_pad` advisory as non-blocking for verified cleaning completion, learning, safe recovery and otherwise eligible dispatch.
- Evaluate simultaneous faults, conflicting error codes, unknown health data and station supply issues conservatively. Do not infer completion from an advisory alone.
- Requeue commands rejected by the known incompatible Dreame service signature without recording a failed physical cleaning.
- Expose the specific reason an unresolved cleaning remains under review.

## Features

- Add independent operational problem and maintenance advisory binary sensors, with per-robot health details.
- Display current dispatch blockers, collection status, the next automatic check, the last check and the earliest calendar-eligible start separately in the cleaning plan.
- Show rejected start commands separately from cleaning outcomes.
- Include a UTC generation timestamp, robot health and queue-blocker details in integration diagnostics.

## Operational notes

Only explicitly reviewed advisories are allowed through the health gate. Station supply issues prevent new dispatches; independently verified past cleaning outcomes can still be recorded. An actual mechanical obstruction requires safe recovery. Advisory messages are not automatically dismissed on the robot.
