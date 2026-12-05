# Quality report – v0.1.8

## Scope and pre-change review

Baseline: the supplied v0.1.7 ZIP, extracted locally. The baseline suite ran successfully (173 tests). Reviewed profile normalization and options forms, entity resolution and parameter verification, coordinator reservations and guards, optimization and grouping, button lifecycle, service registration and translation files before editing. The scope was limited to the requested features and identified corrections. Model temperature cannot be directly configured here; a conservative implementation approach was used.

## Findings and corrections

1. Final profile confirmation could re-resolve a replaced/renamed entity and accept that entity instead of verifying the target used during preparation. A targeted simulated registry-change test failed on v0.1.7 and passed after comparing the complete prepared plan to the final resolution.
2. Moisture and route preparation can interact. Upstream map editor code shows that moisture updates affect packed mopping settings. A simulated moisture setter that resets the route caused the v0.1.7 preparation to fail; applying moisture before route fixes this regression scenario. Full-profile confirmation still blocks conflicting device feedback. This test is a simulation, not a physical reproduction on a robot.
3. Manual and scheduled dispatch share a coordinator lock, reservation, profile guard and command path. Configuration-pending and stopping checks were made explicit before reservation and during the final guard. Manual dispatch skips collection, scheduling and release thresholds, but honors the maximum room count. It does not update the persisted scheduled slot. Pending entries survive unavailable robots and failed preparation; attempted commands with uncertain outcomes remain reserved.

## Vendor interface verification

- https://dv.tasshack.com/guide/entities/room-entities
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/select.py (cleaning_times uses 1x–3x; per-room suction, water/humidity and custom_mopping_route)
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/dreame/device.py (humidity may set numeric wetness; room setters)
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/dreame/map.py (packed mopping settings, route and wetness interaction)

The raw shortcut mopping_settings field is not a public independent setter. Only the supported custom_mopping_route select is used. Water volume and numeric wetness, and ordinary/custom mopping routes, are mutually exclusive explicit settings. Missing water_volume can use the documented mop_pad_humidity alternative; an ambiguous or unavailable target is not bypassed. No guessed protocol calls. All configured values are verified against actual entity options before dispatch.

## Tests and checks

- 203 local tests: 173 baseline tests plus 30 targeted tests.
- Two targeted regressions executed against v0.1.7: registry binding failure and simulated route-reset error reproduced. Both pass on v0.1.8.
- Manual global/robot dispatch, empty queue, disabled automatic mode, concurrent clicks and timer, maximum batch size, busy/paused rooms, wrong map, storage failures, configuration lock, shutdown, uncertain command and profile preparation failure.
- Passes, suction, native water and humidity alternative, mopping route, unsupported values, ambiguous registry, irrelevant parameters, route ordering, final registry verification, config form persistence and validation, button cleanup and administrator-service registration.
- AST, JSON and YAML parsing with duplicate-key rejection, German/English translation-key parity, manifest version, archive integrity and extraction test run.
- Byte-level comparison against baseline ZIP verified scope of changes against the intended module allowlist.

## Limitations and security boundaries

Local tests use HA doubles, not an actual Home Assistant installation, cloud connection or robot. Service registration test verifies use of the administrator registration API, not the real HA authorization runtime. Buttons follow HA entity permissions and manual dispatch intentionally bypasses the automatic dispatch enable switch. Protect these buttons accordingly. Entity availability may depend on the current room mode, firmware and customized cleaning; a profile can require manual preparation before it becomes available. Changes already applied in Dreame may persist after subsequent preparation failure. HA state feedback is not independent physical confirmation. A robot-specific button follows the normal assignment result; it does not force a fallback. Robot-button identity uses the configured vacuum entity ID; renaming that ID requires correcting the assignment and may recreate the robot button. No live HA or physical robot validation performed. No water savings measured. Experimental release.
