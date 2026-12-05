# Suggested Git commit messages

These are proposed messages, not commits already created or pushed.

## Recommended single commit

```text
fix: harden cleaning batch dispatch and persistence

- Restrict batch dispatch to the current local XX:30 window
- Verify atomic storage writes and recheck robot readiness before dispatch
- Protect active room mappings and stop dispatch during reload or unload
- Register admin-only domain actions and validate loaded entry and inputs
- Add coordinator regression tests and repository CI
- Bump version to 0.1.1 and document release limitations
```

## Optional split commits

```text
fix: enforce dispatch window and verify persisted batch reservation
```

```text
fix: protect active mappings and integration action lifecycle
```

```text
test: cover coordinator failure modes and concurrent dispatch
```

```text
docs: document v0.1.1 changes and validation limitations
```

Suggested release tag: `v0.1.1`. Suggested release title: `DODENA Cleaning Manager v0.1.1 — Dispatch and persistence hardening`.
