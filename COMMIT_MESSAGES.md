# Commit messages – v0.1.4

Suggested single upload commit:

```text
v0.1.4 – Flexible Room Management and Robot Assignment
```

Extended description (or separate logical commits):

```text
fix: serialize room configuration with queue and dispatch operations

Prevent removal of rooms with unresolved work and reject stale runtime
mutations. Preserve archived room IDs and fail closed on orphaned jobs.
Avoid locking the coordinator on unchanged options.

feat: support flexible room management and fallback robot mappings

Start new installations with an empty room list. Add room removal,
persistent pause switches, HA area import and association, and Dreame
segment discovery for the selected map. Allow ordered fallback robots
with independent segment mappings and one assignment per room per window.
Check discovered map identity again immediately before dispatch.

test: cover room lifecycle, mapping safety and registry cleanup

Preserve all existing tests and approved branding assets. Add tests for
configuration races, pause and resume, archive safety, fallback selection,
map changes and scoped registry removal.

docs: release v0.1.4 with updated configuration and validation notes

Document manual map limitations, fallback priority, migration behavior,
and remaining Home Assistant runtime and physical robot validation.
```
