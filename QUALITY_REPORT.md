# Quality and security report — v0.1.5

## Scope and baseline

Base: the supplied v0.1.4 ZIP, extracted without modification. The original 94 local tests passed before edits. Inspection of `room_config.py`, `manager.py`, `config_flow.py`, `adapters/dreame.py` and the entity modules preceded changes. The supplied diagnostic shows identical segment IDs across different numeric map IDs and `completed: true` entries containing `blocked_rooms`. A separate check on the original code reproduced both map-safety defects: cross-map duplicate rejection and acceptance of a legacy unbound segment on another selected map.

## Correction and second review

- Map-aware conflict checks allow identical segment IDs on distinct numeric maps; unbound duplicate assignments remain conservative. Numeric map/segment validation runs again immediately before dispatch. Invalid/missing catalogue data does not silently select another map. Existing manual assignments on map-aware robots require explicit remapping; legacy configurations are not guessed or erased.
- Guided configuration supports all available saved maps and primary/fallback assignment. Multi-step edit drafts are rejected if the room changed meanwhile. Active-mapping protection and config reload lock remain in the manager.
- Completion correlation is isolated from queue mutation; it uses local read-only sensor states from the same Dreame device/config entry, rejects ambiguous matches and never invokes services. Reservation retains the existing verified-write mechanism. A second review added stale-segment baseline rejection, explicit numeric map identity checks, limits for malformed history identifiers, and device-scoped sensor matching. Blocked/skipped evidence overrides success. No global completed flag alone confirms a room.
- Monitoring does not send physical commands, including on restart. Incomplete evidence leaves a batch unresolved. A known complete outcome requeues failed rooms through the existing queue model, retaining original deadlines and newer requests. Correlation is invalidated on reload/restart to avoid claiming success during unobserved activity. External simultaneous actions cannot be identified with absolute certainty without a unique device task ID.
- Diagnostics expose allowlisted fields and room shortcut parameters only, not zone coordinates or full historical payloads. The private source diagnostic is not shipped. No network calls, new dependencies, new HTTP endpoints, credentials, or permission changes. Existing service permissions and approved brand assets remain unchanged.

## Verification

| Check | Result |
|---|---|
| Original test suite before changes | 94 passed |
| Original test files after changes | 94 passed; byte-identical |
| New map/optimizer-coordinator/feedback tests | 29 passed |
| New adapter registry tests | 4 passed |
| New guided flow tests | 6 passed |
| Total | 133 passed |
| Actual diagnostic parser check (local only) | 4 maps, 20 rooms, 11 room profiles across 2 shortcuts; zone-only shortcut excluded |
| Python AST/compile, JSON and YAML parsing | Passed |
| Duplicate JSON/YAML key checks | Passed |
| German/English translation leaf key parity | Passed |
| Branding byte comparison | Passed |
| File comparison | 29 unchanged, 13 changed, 5 new, 0 removed (47 files) |

Tests use isolated HA and voluptuous test doubles plus pure Python code, not a running Home Assistant installation. `TEST_RESULTS.txt` contains the executed local test log. The original queue model, optimizer, service access checks, entity ID generation, registry cleanup, room buttons/switches/numbers, and brand images are unchanged. Existing module changes are confined to adapter, room mapping, manager, config flow, sensor and metadata/translations. New modules: `capabilities.py`, `completion.py`.

## Outstanding validation / known limits

- Real Home Assistant 2026.10+ runtime, selector rendering, entity registry behavior and physical Dreame tests remain outstanding. HA and voluptuous are not installed in the local test environment. Test doubles cannot prove those APIs work in the user's specific installed versions.
- Live `active_segments`, `completed_segments` and `skipped_segments` shapes/population have not been captured on the physical robot. The supplied snapshot is idle. The implementation accepts integer lists/tuples and requires positive room-level evidence. A short cleaning could be missed by 30-second local polling. No automatic success is guaranteed for devices with missing per-room evidence. Manual resolution remains supported.
- No automatic map switch, separate vacuum/mop schedules, automatic application of shortcut profiles, area extraction, water-saving measurement or Matter adapter. Existing Dreame settings remain authoritative. Map rebuilds reusing the same map/segment identifiers cannot be guaranteed detectable. Station diagnostics are read-only; they do not change safety policies or water settings.
- Upgrade requires explicit map binding for existing manual assignments on map-aware devices. Disable automatic dispatch and resolve active batches before updating. Keep an HA backup; do not delete the integration.
- The requested model temperature of 0.1 was treated as a conservative implementation guideline; the runtime model temperature cannot be changed here.

References for external interfaces: https://dv.tasshack.com/guide/services/vacuum-services ; https://dv.tasshack.com/guide/entities/room-entities ; https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/vacuum.py ; https://contributors.home-assistant.io/blog/2026/07/21/device-registry-single-config-entry/ .
