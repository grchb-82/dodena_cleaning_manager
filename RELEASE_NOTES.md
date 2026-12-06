# DODENA Cleaning Manager v0.1.12

## Room Scheduling, Cleaning Outcomes and Retry Control

### Bug Fixes

- Preserve room-specific blocked and skipped reasons from correlated Dreame results.
- Record confirmed outcomes independently when other batch members remain unresolved.
- Prevent repeated failure counting and duplicate result processing after restarts.
- Reject contradictory room results and ambiguous blocked segment identifiers.

### Room Scheduling

- Add an optional room-specific start schedule with multiple daily ranges, weekday overrides, overnight windows and local time zone support.
- Disable room window enforcement to allow starts throughout the day, subject to robot-level restrictions.
- Allow explicitly configured single-room immediate requests to bypass only their room window.
- Exclude time-blocked rooms from scheduled batches and lookahead planning. Recheck timing before dispatch.

### Cleaning Results and Retries

- Add per-room Last cleaning result, Last cleaning failure, Last failed attempt, Consecutive failures and Earliest retry sensors.
- Preserve the original Dreame failure reason, including blocked doors, obstacles and skipped segments.
- Add a configurable retry delay from 0 to 10,080 minutes (default: 120; 0 disables the delay).
- Reset the consecutive failure count after confirmed successful cleaning.
- Add optional Home Assistant persistent notifications when a configured failure threshold is reached.

### Requirements and Limitations

- Room windows restrict batch starts, not the physical time at which the robot enters an individual room.
- Robot windows and retry delays remain binding for manual requests.
- Scheduled dispatch still requires an eligible XX:30 check; retry timestamps are earliest eligibility times, not scheduled starts.
- A partially resolved batch retains its robot reservation until all remaining outcomes are resolved. Known failures are queued without being sent again while the reservation is unresolved.
- Automatic results require correlated Dreame evidence; an absent blocked-room entry alone does not establish a successful room cleaning.
- Existing history is not retroactively converted into room results. The latest stored failure remains available after a later success.
- Notifications are opt-in Home Assistant persistent notifications, not mobile push messages.
- External concurrent cleaning commands may make result attribution ambiguous.

### Upgrade Instructions

1. Disable automatic dispatch and resolve any active batches.
2. Back up Home Assistant, install v0.1.12 and restart.
3. Open Configure → Room windows and retries to select each room and set its schedule, delay and notification threshold.
4. Review the new room result entities and enable automatic dispatch.

### Release Status

Experimental
