# v0.1.8 – Extended Room Profiles and Manual Batch Dispatch

## Suggested single commit for a complete repository upload

```text
feat: extend room profiles and add manual batch dispatch

Fix final profile target verification and moisture/route preparation order.
Add per-room cleaning passes, suction level, water volume and custom mopping route.
Add central and robot-specific Clean now buttons and an admin-registered action.
Use shared durable reservation and dispatch guards for immediate queued batches.
Validate conflicting settings and clean up obsolete robot buttons.
Add regression coverage and release documentation.
```

## Optional logical commits

```text
fix: verify prepared room entity bindings and apply moisture before routes
```

```text
feat: add extended Dreame room cleaning parameters
```

```text
feat: dispatch queued batches on demand via buttons and service
```

```text
test: cover manual dispatch, profile constraints and registry cleanup
```

```text
docs: publish v0.1.8 release notes and quality report
```
