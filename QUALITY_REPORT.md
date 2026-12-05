# Quality report – v0.1.9

## Baseline and confirmed corrections

The supplied v0.1.8 ZIP was extracted into a new workspace. All 203 baseline tests passed before editing. The coordinator, queue model, policy, configuration flow, room profile adapter, action schema, entity lifecycle and translations were reviewed. Temperature 0.1 was used as an orientation for conservative implementation; actual model temperature is not adjustable here.

Three reproducible defects were observed against the extracted v0.1.8 code:

1. A disabled optimizer with a maximum batch size of one released three queued rooms. The cap now applies in that branch.
2. An edit form displaying a 24-hour interval, followed by a live Number change to 48 hours, staged the stale value of 24 hours when submitted. Unchanged form fields now preserve the newer value; conflicting changes are rejected. The coordinator also checks the previous value under its lock before committing staged options from multi-step flows.
3. A success timestamp `12:00+02:00` and a later cancellation at `11:00+00:00` were ordered lexically. At `12:00+00:00` with a two-hour interval, v0.1.8 incorrectly returned due=true. The calculation now compares actual instants and returns false.

## Design decisions

- Separate intervals are configured in room options, 0–720 hours. If either is positive, the general interval is not used for automatic scheduling. Explicit normal modes are required to make manual requests predictable. One shared cancellation postpones both schedules; lookahead is limited to the general schedule.
- Scheduled task types and one-time profiles are persisted with the request. When both separate tasks are due, a combined mode is used, preferring the configured sequential mode if applicable. Confirmed explicit modes determine which task timestamps advance. No mode is guessed for older or inherited jobs. New specialized work is rejected if it would replace an incompatible pending or active request. A normal queued request can be explicitly overridden; the queue still contains at most one waiting request per room.
- The scoped and all-room actions share the coordinator's lock, durable reservation, map checks, profile validation and command path. All-room starts skip unassigned, paused and active rooms. A blocked request stays pending; manual release is not a continuous retry engine.
- All dispatch paths honor optional daily per-robot start windows using the HA time zone. Windows are half-open, support midnight crossing and are rechecked after storage and profile preparation. They do not stop an ongoing batch.
- Overrides accept only known profile fields and require explicit normal and changed values. Configuration is not modified; device-side settings persist until the next applicable normal managed cleaning. No physical rollback is attempted. This limitation also applies if preparation only partially succeeds.
- Moisture selector adaptation uses the registry of an explicitly mapped active room. With an unknown or inactive mapping, fallback robot or configured alternative, fields remain available rather than guessing. Capability is not inferred from a missing live value. Dreame write support is verified again during dispatch. No base-station controls were added.

## External interface references

- https://dv.tasshack.com/guide/entities/room-entities
- https://dv.tasshack.com/guide/services/vacuum-services
- https://www.home-assistant.io/docs/blueprint/selectors/
- https://github.com/home-assistant/core/blob/dev/homeassistant/util/dt.py

## Checks

- 245 local unit and regression tests (203 baseline tests, 42 new tests). Existing button and service fixture assertions were extended for the new entities/actions.
- Baseline failure reproductions and post-fix checks for room cap, stale interval and offset comparison.
- Scoped room isolation, all-room selection, concurrent starts, pause and availability, duplicate suppression, storage failure, shutdown, profile failure/retry/restart, incompatibility rejection, explicit mode timestamps, separate intervals, window close during reservation and profile preparation, overnight and repeated DST hour, config dialog and moisture capability selection.
- Python compile, JSON/YAML duplicate-key rejection and translation parity; service description/schema registration checks; clean ZIP extraction and repeated regression run.

## Boundaries

The tests use isolated HA doubles and simulated Dreame states. No live HA frontend, authorization runtime or robot/firmware test was performed. Customized cleaning and the corresponding supported room entities are required; an unsupported combined or sequential mode blocks the affected batch. Confirmation of a room's success uses the existing conservative completion evidence; manual confirmation must accurately reflect the requested cleaning mode. The timestamp is the confirmation time, not an independently measured physical cleaning end time. Other applications can alter Dreame settings or trigger jobs outside this coordinator. The time windows and manual actions are not physical safety interlocks. Separate intervals do not calculate water savings. Experimental release.
