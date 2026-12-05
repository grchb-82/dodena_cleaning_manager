# Commit messages — v0.1.6

## Combined GitHub upload

**Title**

```text
v0.1.6 – Restore Room Cleaning Interval Configuration
```

**Extended description**

```text
- Restore the cleaning interval field in room creation and editing dialogs.
- Support interval entry during HA area import and direct Dreame room discovery.
- Prefill existing intervals from the persistent runtime state.
- Apply explicit configuration changes once after reload to prevent stale values from overriding subsequent Number edits.
- Validate whole-hour intervals from 0 to 720 and preserve existing pending requests.
- Preserve existing mappings, entity IDs, branding, completion logic and XX:30 batch scheduling.
- Add regression coverage for dialog input, reloads, storage failures and invalid values.
- Update German and English translations, documentation and release notes.

Experimental release. Live Home Assistant GUI and physical robot testing remain pending.
```

## Suggested individual commits

```text
fix: restore persistent room interval configuration in options flows
```

```text
test: cover interval input, idempotent reload and storage failures
```

```text
docs: document room interval configuration and v0.1.6 upgrade
```
