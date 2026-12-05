# Quality and security report — v0.1.6

## Scope and pre-change analysis

Baseline: exact v0.1.5 distribution ZIP. All 133 original tests passed before modification. The current options schema omitted the interval field; the persistent interval, Number entity, due checks and optimizer were already present. A new dialog regression test against the unmodified baseline reproduced the missing field. No changes to the underlying scheduling algorithm were necessary.

## Changes and rationale

- `config_flow.py`: restore the interval field in add/edit/import/discovery flows; preserve existing values and multi-step drafts; validate whole hours. Omitted discovery input preserves the existing interval.
- `room_config.py`: use a unique token to stage explicit interval edits. Apply the token once during reload. This avoids two independently editable interval values and prevents a stale option from undoing a later Number edit.
- `manager.py`: apply interval updates to the existing persistent state during load, before verified commit and before enabling dispatch. Malformed updates fail closed. No change to dispatch, monitoring or Number mutation code.
- `manifest.json` and both translation files: bump version and localize the new fields.
- New test file, documentation, release metadata and test report only. No new runtime dependencies, credentials, network endpoints or robot services.

## Crosscheck and correction

Initial new tests exposed two incorrectly prepared fixtures: both attempted to reuse a segment on another map while the existing room still had a legacy map-less mapping. Corrected the fixtures to use an explicit existing map; did not relax the safety check. Re-ran the complete suite successfully. Reviewed the options save/reload path, map drafts, unchanged values and missing input; the existing queue and mapping safety checks remain intact.

## Regression and safety verification

- 133 original tests unchanged, 17 new tests: 150 total passed using the repository's local test doubles.
- New coverage: current-value display, new room default, normal edit, zero disabling automatic due checks, unchanged token, multi-step discovery, area import, invalid input, persistent initial values, storage failure/retry, malformed update, pending queue preservation, normal XX:30 due behavior and subsequent Number edits across reloads.
- Python compilation, JSON/YAML parsing with duplicate-key rejection and German/English translation-key parity passed.
- No changes to entity IDs, `number.py`, `model.py`, `optimizer.py`, Dreame adapter, completion logic, service authorization, registry logic or branding. No deletion of files.
- Byte comparison against baseline: 36 of 47 original files unchanged, 11 modified (including documentation/test results), one new test file. All original tests and PNG assets are byte-identical.
- Distribution checked for safe relative archive names, duplicate entries and CRC integrity; full tests repeated from a fresh extraction.

## Limitations

Tests use simulated HA components and storage, not a running Home Assistant installation. The live form rendering, reload behavior and physical robot operation remain unverified. Options changes trigger the existing integration reload, so avoid editing during an active cleaning batch. A failed reload may require a manual reload; interval changes only take effect when the persistent commit succeeds. Interval 0 does not cancel already queued jobs. Automatic completion limitations from v0.1.5 remain unchanged. Actual model sampling temperature is not adjustable here; the requested 0.1 was treated as guidance for conservative changes.
