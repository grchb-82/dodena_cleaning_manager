# Quality report – v0.1.4

## Baseline and change control

Source: exact v0.1.3 delivery ZIP, extracted into a new directory. Baseline: 70/70 tests passed. The scope was restricted to flexible room lifecycle, mapping, area association, registry reconciliation and necessary coordinator fixes. No change to branding, Dreame service adapter, batch policy algorithm, action definitions or previous test files. The model temperature was not configurable; development followed the requested conservative approach.

## Review, correction and re-review

1. Reviewed configuration, queue, storage, optimizer, entity platforms and setup before editing. The previous mapping guard did not serialize option changes with reservations or requests. A lock-protected validation and runtime freeze now prevent stale requests between validation and reload. Loading rejects orphaned unresolved jobs. The no-op options path avoids an unnecessary runtime freeze.
2. Added per-room pause and ordered assignments. Initial regression run exposed two mock readiness sequence failures and one missing duplicate-mapping diagnostic; preserved the legacy single-mapping readiness sequence and restored fail-closed logging. All 70 existing tests then passed unchanged.
3. Reviewed fallback, selected-map attributes and area/device registry APIs. Discovery uses selected map metadata and checks optional numeric map identity immediately before physical dispatch. The map guard does not guess when data is missing. Unchanged manual mappings still require operator verification of the active map.
4. Reviewed registry scope again. Cleanup is constrained by config entry, domain and exact room entity unique IDs (not prefixes), then deletes only empty, owned room devices. Added tests for foreign entities/devices, detached entities and prefix collisions. Used config-entry-scoped device lookup rather than ambiguous legacy lookup.
5. Re-ran full regression suite; checked Python syntax, duplicate JSON/YAML keys, translation key parity, original-file byte comparison, ZIP integrity and a fresh extraction test.

## Test results

- 70 existing tests, unchanged.
- 20 new room lifecycle/coordinator tests.
- 4 new registry safety tests.
- Total: 94 local tests, all passing.
- New coverage includes queue retention, pause/resume, archived IDs, unresolved-job deletion protection, stale configuration and request serialization, primary/fallback selection, active-room non-rerouting, duplicate mappings, selected-map change during reservation and registry ownership.

## Change inventory

- 22 of 38 original files byte-identical; 16 updated; 4 new; no deletions. 42 files total.
- New production modules: `room_config.py`, `registry.py`; new tests: `test_room_management.py`, `test_room_registry.py`.
- Existing approved PNG assets unchanged. `optimizer.py` and `adapters/dreame.py` unchanged.

## Safety and limitations

Tests use isolated HA doubles, not an installed Home Assistant instance. GUI selectors, device registry lifecycle and real Dreame attribute variants still need live verification. This is not a full security audit. Direct service authorization remains unchanged. A manual mapping without map metadata depends on the active map; identical identifiers after a map rebuild cannot reliably be detected. No automatic map change or cleaning completion confirmation; no Matter or separate vacuum/mop modes. Fallback is deterministic, not global fleet optimization. If options are not applied after a runtime freeze, reload manually. Back up before installing and keep dispatch disabled until mappings are checked. Do not remove the integration during upgrade.

## External API review

- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/vacuum.py
- https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/dreame/const.py
- https://contributors.home-assistant.io/core/entities/registry/
- https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/device_registry.py

Source review is not proof of compatibility with the user's installed versions.
