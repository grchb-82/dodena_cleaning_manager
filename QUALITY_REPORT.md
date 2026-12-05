# Quality report – v0.1.3

## Scope and process

Baseline: exact v0.1.2 release ZIP (30 files). Conservative changes only. The requested temperature 0.1 is an orientation, not a configurable model setting in this session.

1. Reviewed coordinator, model, optimizer, adapter, entity grouping, configuration, service and storage boundaries. Ran all 65 original tests successfully before modifications.
2. Reproduced the mutable batch sensor attribute defect with two new tests on the original sensor. Both failed. Added a deep copy at the publishing boundary in `sensor.py` only; reran all 67 tests successfully. This protects against accidental in-process mutation, not against a malicious integration with arbitrary Python execution.
3. Verified native local branding against the Home Assistant contributors documentation and the device frontend source. The device header requests the primary integration's `logo`; its integration row requests the `icon`. Added image files only, no application code for branding.
4. Kept the chosen icon composition exactly as supplied, using proportional Lanczos downsampling. Verified pixel equality with the expected resampling result. Trimmed the supplied wordmark using alpha > 1 to ignore nearly invisible stray alpha pixels and resized proportionally. Added dark-mode white backing to preserve original black/red lettering. PNGs decoded successfully with Pillow; automated tests check chunk CRCs, filenames and dimensions using the standard library.
5. Repeated regression tests and static syntax/duplicate-key checks, verified exact file differences against the baseline. Release version updated to 0.1.3. No new runtime dependency, network endpoint, credentials, permissions or physical robot command.
6. Reopened the delivery ZIP, checked archive integrity and reran all tests in a clean extracted directory.

## Change scope

- 23 baseline files byte-identical.
- 7 baseline files updated: sensor.py, manifest.json, README.md, COMMIT_MESSAGES.md, RELEASE_NOTES.md, QUALITY_REPORT.md, TEST_RESULTS.txt.
- 8 new files: six brand PNGs and two test modules.
- 38 files total, no deletions. The coordinator, queue model, optimizer, adapter, config flow, entity grouping, translations, remaining entity platforms, services, CI workflow and all original tests are unchanged.

## Test evidence

- Baseline 65/65 passed.
- Two new sensor tests failed before the fix, passed afterward.
- Post-fix 67/67 passed.
- Final 70/70 passed (65 previous + 2 sensor + 3 asset tests).
- Python AST and compile checks; JSON and YAML parsing with duplicate-key rejection; PNG decoding, CRCs and sizes; archive validation and exact baseline comparison.

## Safety and limitations

The active-batch sensor no longer hands out live mutable queue references. No changes were made to dispatch cadence, existing permissions, persistent storage, command logic or cleaning policy. Existing simulated failure/restart tests continue to pass. No full vulnerability audit, real HA runtime, frontend rendering, Dreame hardware test, or Marketplace approval was performed. The dark-mode wordmark is a white-backed variant chosen to preserve brand colors. The approved icon's original light background is retained, not made transparent. Other integrations' devices are not rebranded. Existing limitations documented in README remain in effect.

## External implementation references

- https://contributors.home-assistant.io/blog/2026/02/24/brands-proxy-api/
- https://contributors.home-assistant.io/core/integrations/brands/
- https://github.com/home-assistant/frontend/blob/dev/src/panels/config/devices/ha-config-device-page.ts (device header logo and integration icon)
- https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/storage.py (review of storage semantics)
