# Quality and security report – v0.1.2

## Scope and baseline

The exact delivered `dodena_cleaning_manager_v0.1.1.zip` was extracted as the development baseline. The original 33 local tests passed before modifications. The work deliberately retains the original architecture, storage version, domain, room identifiers and entity unique IDs. The model temperature is not adjustable here; the requested 0.1 is treated as guidance for conservative development.

## Review before changing each component

| Component | Review finding and change |
|---|---|
| `model.py` | Failed batches merged into a newer pending job previously lost their original waiting age. Preserve it separately, keeping the newer ID and request timestamp; preserve urgency on retry. Duplicate urgency upgrades do not replace the job. Sort by actual timestamp. |
| `manager.py` | The old guard compared potentially aliased room mappings. Take a deep snapshot and verify both room and batch-policy snapshots before sending. Insert the planner before durable reservation, record release reason, and restore early rooms if no command was attempted. Preserve existing shutdown/readback and timeout behavior. |
| `config_flow.py` | Existing integer coercion could silently truncate fractional segment IDs. Replace numeric inputs with HA number selectors and explicit whole-number checks. Add only the necessary per-robot and per-room settings; preserve unrelated options. |
| `optimizer.py` | New pure module: validated defaults, independent robot policies, release criteria, priority ordering, cap and optional lookahead. No side effects or HA dependencies. |
| `services.py` / `services.yaml` | Add optional urgency flag with default false; existing admin authorization and action names remain. |
| `sensor.py` | Add waiting age and urgency to the existing queue attributes; existing entity IDs remain unchanged. |
| `translations/*.json` | Add matching DE/EN labels and validation errors for new options. |
| `manifest.json` | Version bump only. |
| Tests and documentation | Adapt previous coordinator test fixture to explicitly disable optimization so it continues testing the legacy dispatch safeguards; update the failed-followup assertion to cover preserved original queue age. Add new cases and release materials. |

The Dreame adapter, entry lifecycle, constants, shared entity class, buttons, switches, interval entities, binary sensors, HACS metadata, GitHub workflow and gitignore were reviewed and left byte-identical.

## Crosscheck and corrections

1. Baseline: all 33 previous local tests passed.
2. Initial implementation: original test suite exposed expected differences due to default batching (no single-room immediate dispatch) and the intentional retry-age correction; the old tests also assumed room mapping aliasing. Correct the fixture to select legacy mode, preserve its original safety assertions, and assert the new retry metadata. All 33 scenarios pass again.
3. Source review: use HA's serializable `NumberSelector` rather than a custom schema validator that may not render in the options flow. Validate integer boundaries on submit and in the pure policy module. Recheck urgency, per-room deadlines, cap, early-room rollback, stale policy/mapping and malformed policy rejection.
4. Re-run the expanded suite: 65 tests pass (13 model scenarios, 20 original coordinator scenarios, 20 pure optimizer tests and 12 new coordinator tests). No tests skipped. Validate Python compilation, strict JSON/YAML duplicate-key checks, DE/EN translation-key parity, version consistency and package contents. Re-run tests from freshly extracted release ZIP.

## Safety coverage

- No new network clients, external dependencies, credentials, subprocess or dynamic evaluation in the integration. The adapter is byte-identical.
- Direct integration actions still use HA admin-service registration. New urgency is validated and cannot bypass the time window, robot readiness, global dispatch switch, active reservation, storage verification or stale-option guards.
- Duplicate room requests do not create duplicate jobs. Invalid policy values (including malformed mappings, booleans in numeric fields, fractions and NaN) fail closed; an invalid policy skips that robot.
- Existing regression coverage includes busy/unavailable robots, duplicate segments, delayed callbacks, DST, concurrent ticks, silent storage failures, uncertain service errors, stale completions and restart recovery.
- Added cases cover independent robots, preserving waiting time across reloads, prioritizing overdue work, limits, area, urgent upgrades, rollback of unattempted speculative rooms and options mutations during persistence.

## Source verification and limitations

- Dreame action documentation: https://dv.tasshack.com/guide/services/vacuum-services (Clean Room action supports a list of segments but not a direct cleaning-mode parameter).
- HA options-flow documentation: https://contributors.home-assistant.io/core/integrations/options-flow/ (options flow reload and suggested values).
- HA Store implementation reviewed: https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/helpers/storage.py (write failures may be logged; pending writes may be returned by load). Existing shutdown guard and readback kept. This is not a durability guarantee against hardware failure, power loss, or unrelated concurrent writes.

The local environment has no Home Assistant runtime or voluptuous installation. Coordinator tests use HA and storage test doubles; the GUI, authorization behavior in a real HA instance, actual storage implementation, robot hardware and Marketplace installation were **not** executed. No measured water or mop-washing reduction is claimed. Actual cleaning success still requires manual or externally verified resolution. Separate mode-specific intervals, automatic map validation and Matter remain deferred. No independent external security audit was performed.

## Decisions and upgrade impact

Default optimization is enabled for both new and existing robots (3 rooms / 4 hours / urgency allowed). Area and lookahead default to off; maximum size is unlimited. Global dispatch and room intervals retain their saved state. Legacy behavior is available by disabling optimization per robot. The maximum wait is a scheduled release threshold, not a hard completion deadline. Overdue work precedes newly urgent work, then earliest deadlines. The cap applies after release; area is based on the total eligible queue. Lookahead only supplements a released batch and does not change the robot cleaning mode. These choices favor fewer separate starts without speculative device settings changes.

## Delivery

Full repository ZIP contains 30 files: 12 unchanged from the 28-file baseline, 16 changed, and 2 new. `COMMIT_MESSAGES.md` contains proposed commit text (not pushed commits), `RELEASE_NOTES.md` contains English release notes, and `TEST_RESULTS.txt` contains the local test output. No live installation or GitHub push has been performed.
