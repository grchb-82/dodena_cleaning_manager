# Commit messages – v0.1.7

## Recommended single commit

```text
feat: add room-specific Dreame cleaning profiles
```

```text
Add room-specific cleaning mode, route and mop wetness to configuration.
Preserve existing cleaning intervals and inherited Dreame settings.
Apply explicit profiles through device-scoped Dreame room entities before dispatch.
Validate the active map, supported options and reported settings before starting.
Keep one segment cleaning command per robot and hourly dispatch window.
Keep pending requests when preparation fails; never split batches silently.
Add 23 regression tests and update German and English translations and documentation.
```

## Optional separate commits

- `feat: add validated room cleaning profile configuration`
- `feat: apply and verify Dreame room profiles before batch dispatch`
- `test: cover profile preparation and fail-closed dispatch`
- `docs: prepare v0.1.7 experimental release`
