# Suggested commit messages – v0.1.2

These are proposed commit messages, not commits already pushed to GitHub. All files are included in the repository ZIP.

## 1. Fix existing queue and configuration behavior

```text
fix: preserve retry deadlines and guard against stale room mappings

Keep the original waiting time when a failed batch overlaps a newer pending
request without replacing the new request ID. Snapshot room configuration so
in-place option changes cannot bypass the pre-dispatch consistency check.
Reject fractional segment IDs rather than silently truncating them.
```

## 2. Add configurable batching

```text
feat: optimize per-robot cleaning batches at half-hour windows

Add a pure batch planner with minimum rooms, maximum waiting time, optional
area threshold, batch cap, room overrides, urgency and lookahead. Preserve
persist-before-send, idle checks, and the one-command-per-robot window.
Expose settings in the options flow and urgent requests in the domain action.
```

## 3. Cover regressions and document release

```text
test: cover batch policy, retries and pre-dispatch rollback

Retain the original regression scenarios with legacy batching enabled in the
fixture, update the failed-followup assertion to cover preserved queue age,
and add policy and simulated coordinator tests.
```

```text
docs: prepare v0.1.2 release and upgrade instructions

Document defaults, upgrade impact, deadline semantics, deferred mode-specific
cleaning and remaining Home Assistant runtime validation.
```

Suggested tag: `v0.1.2`

Single-commit alternative: `feat: add resource-aware cleaning batch optimization`
