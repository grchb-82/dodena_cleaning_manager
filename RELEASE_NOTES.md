# DODENA Cleaning Manager v0.1.1

**Experimental maintenance release.** Based on the supplied v0.1.0 repository. The public domain, room identifiers, entities, service names, config-entry version and storage version remain unchanged.

## Fixed

- Restrict batch dispatch to the actual local minute `XX:30`; reject delayed or repeated callbacks and distinguish daylight-saving folds by absolute time.
- Recheck robot readiness, current mappings, shutdown and the dispatch window after persisting a batch. Restore pending requests when no command has been attempted.
- Reject duplicate segment mappings for an entire robot, including rooms not currently queued.
- Use atomic storage writes and confirm persisted state before issuing a physical command. Do not retry an uncertain dispatch automatically.
- Prevent remapping a room with an active batch through the options flow. Stop dispatching during configuration reload/unload.
- Register domain actions once during integration setup and refuse calls without exactly one loaded entry. Direct user calls now require administrator rights; internal automation calls without a user context are still supported. `successful_rooms` must be a list.
- Reject invalid interval values, including fractional and nonnumeric values.

## Validation

The original queue-model tests are retained unchanged. Additional isolated coordinator regression tests cover timing, persistence failure, restart recovery, concurrency, readiness, stale mappings and invalid inputs. A GitHub Actions workflow runs syntax compilation and unit tests. See `QUALITY_REPORT.md` for the actual results and outstanding checks.

## Upgrade

Back up Home Assistant before replacing `custom_components/dodena_cleaning_manager`. Restart HA and confirm the existing configuration and queue are intact. No storage migration is intended. Disable automatic dispatch before updating or editing room mappings. Review existing user-triggered automations for the new authorization requirement. On an existing installation, the enabled flag is restored, not reset.

## Known limitations

- This release has not been installed or tested in a live Home Assistant instance or with a physical Dreame vacuum. The minimum HA version is an unverified development target.
- Completion remains manual or externally verified. A sent command or a docked state is not proof of cleaning. An uncertain batch blocks further dispatch to that robot until resolved.
- Each vacuum must stay on the manually verified active map; map validation, map switching, Matter, automatic room discovery and automatic history-based completion are not implemented.
- The integration does not coordinate commands from other integrations or automations. A race with external robot commands remains possible.
- No HACS or Marketplace listing approval or repository publication has been performed.
