# Quality and safety report – v0.1.10

## Scope and evidence

Base: the supplied `dodena_cleaning_manager_v0.1.9.zip`. The HA activity screenshot shows three rooms reserved and returned to the queue at the same second at successive XX:30 checks. The Dreame app history shows separate zone-cleaning entries; neither screenshot identifies the caller or exact preparation exception. The earlier Herbert diagnosis shows customized cleaning disabled, room controls unavailable at that time, map 2 selected, and whole-second history timestamps. The current live robot configuration and Dreame integration version were not available.

The vendor's public service documentation and source confirm separate segment and zone services, device-scoped room unique IDs, mode-dependent availability, and the segment service's numeric room IDs. References:

- https://dv.tasshack.com/guide/services/vacuum-services
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/select.py
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/number.py
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/dreame/device.py
- https://github.com/Tasshack/dreame-vacuum/issues/1851 (upstream availability-refresh issue, not established on Herbert)

## Reproduced defects

Five targeted regression cases run against the original v0.1.9 archive fail as expected: mop moisture unavailable until a mode change; suction unavailable until a mode change; whole-second history excluded by a fractional command/reservation timestamp; invalid success timestamp breaking interval calculation despite a valid cancellation; invalid timestamp breaking the sensor. All five pass with the corrected implementation.

## Crosscheck and decisions

- Required registry identities, disabled entities, allowed options, ranges, and map guards are checked. Deferred validation is limited to mode-dependent controls when a verified mode transition is planned; no setting is written before it becomes available. All final requested values must be confirmed. Global customized cleaning is not automatically enabled. Unsupported fields are not silently ignored.
- Both coordinator and adapter reject invalid segment lists. There is no zone or whole-map fallback. Durable reservation precedes a physical start; a definite preparation failure returns requests, while a possibly sent command remains unresolved. Diagnostics do not replace the safety checks.
- Start diagnostics are persisted per robot and cleared for that robot on an accepted command. A subsequent observed non-room task/history can record a new error. Queue blockers are grouped in a separate module. Uncertain active batches are not automatically resent. The warning log also records start blockers; generic vendor exceptions are represented by type in the sensor, not by arbitrary exception payload.
- Completion requires matching segment observations, fresh history, the expected map and count, and positive per-room outcomes. A non-room task/history invalidates automatic correlation. Whole-second timestamps are accepted only in the presence of the other required evidence. Additional robot state-change observations do not constitute a completion guarantee; periodic observation remains necessary.
- Room timestamp parsing handles invalid strings, non-string values and missing timezone information. Invalid room history is treated as unknown; a positive interval may become due. Valid cancellation anchors are respected. Critical queued job and reservation timestamps are not silently normalized.
- No blind zone conversion, no automatic card switching, no unsupported raw device-setting writes, no automatic removal of existing active reservations after a crash. A batch can still be blocked by an unavailable explicitly configured field; earlier device-side profile changes can remain. No statistics or additional time-window features were added to this reliability-focused release.

## Local verification

- 245 original tests retained; 27 new targeted cases; 272 total pass.
- Reproduced five failing cases against v0.1.9, corrected, reran full suite through successive crosschecks.
- Python compilation, JSON/YAML parsing with duplicate-key rejection, translation-key parity, version metadata and bytewise comparison of original tests and branding assets verified.
- Original source files reviewed before modification; archive comparison identifies only the targeted modules, new diagnostics module/test, version metadata and documentation.
- Final archive checked by CRC and full test suite from a clean extracted archive (see TEST_RESULTS.txt).

## Remaining validation

This is an experimental release. No running Home Assistant installation, robot, fresh HA logs or physical command feedback were accessible. The simulated regressions demonstrate real code defects but do not prove which triggered the user's observed failures. The new sensor and a controlled single-room test should distinguish remaining Dreame limitations from manager-side errors. Firmware-specific unsupported modes/options must still be corrected in configuration or the vendor integration; no fallback silently changes cleaning intent.
