# Quality report – v0.1.7

## Baseline and scope

Baseline: supplied v0.1.6 ZIP. All 150 existing tests passed before changes. No independently reproduced pre-existing defect was found in the targeted profile-related scope. No unrelated refactor was performed. Temperature 0.1 was treated as a conservative development preference; the actual model temperature was not configurable.

## Review and corrections

- Reviewed the options flow, persistent interval handling, coordinator reservation and dispatch, map validation, vendor adapter, and completion correlation before modifying code.
- Verified Dreame room entity availability, numeric wetness controls, shared entities across maps, and persistent customized cleaning settings against upstream documentation and source.
- Introduced pure profile validation and a separate room-settings adapter. Existing rooms without explicit fields use the original dispatch path.
- Reviewed the new code and tightened target selection to verified upstream registry unique IDs (no guessing from mutable entity names), finite numeric ranges, all-action preflight and repeated identity/map checks.
- The first additional test run exposed nine test-fixture import errors caused by the isolated module restoration. Corrected the test harness and reran all tests. Added a preflight test for missing actions.
- Original source modules outside the options flow and coordinator were preserved, apart from version metadata and translations.

## Security and integrity

- No raw vendor commands, credential handling, new network endpoints or dependencies.
- Strict profile validation. Configuration edits to active rooms are rejected.
- Verify device, config entry, platform and unique room identity before writing.
- Persist reservation before external writes; verify settings and dispatch guard before starting. Abort and restore queued jobs on failed preparation.
- No silent substitutions, retries outside the hourly window, or extra cleaning starts.
- Existing queue format, authorization checks and branding retained.
- Persistent vendor writes cannot be rolled back atomically, and external apps can race device state. HA state readback may be optimistic. These are documented limitations, not proven physical guarantees.

## Verification

- Baseline 150 tests passed; final suite 173 tests passed (23 added).
- Includes dialog preservation, validation, mixed profiles, unavailable/unsupported options, foreign/ambiguous targets, map guard, missing action, unconfirmed state, queue recovery and active-room edit protection.
- Local simulated tests only. No HAOS runtime, GUI rendering, firmware or physical cleaning test performed.
- Release file comparison, syntax validation and archive test results are recorded below.

## Sources

- https://dv.tasshack.com/guide/entities/room-entities
- https://github.com/Tasshack/dreame-vacuum/discussions/1115
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/select.py
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/number.py
- https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/selector.py

- Python AST, JSON and YAML parsing (duplicate keys rejected): passed.
- Files: 38 unchanged, 10 modified, 3 added, none removed.

### Modified files
- `COMMIT_MESSAGES.md`
- `QUALITY_REPORT.md`
- `README.md`
- `RELEASE_NOTES.md`
- `TEST_RESULTS.txt`
- `custom_components/dodena_cleaning_manager/config_flow.py`
- `custom_components/dodena_cleaning_manager/manager.py`
- `custom_components/dodena_cleaning_manager/manifest.json`
- `custom_components/dodena_cleaning_manager/translations/de.json`
- `custom_components/dodena_cleaning_manager/translations/en.json`

### Added files
- `custom_components/dodena_cleaning_manager/adapters/room_profiles.py`
- `custom_components/dodena_cleaning_manager/profiles.py`
- `tests/test_room_profiles.py`
