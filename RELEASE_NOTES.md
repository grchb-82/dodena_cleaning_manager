# DODENA Cleaning Manager v0.1.7

## Room-specific Cleaning Profiles

This experimental release introduces configurable cleaning profiles for individual rooms while retaining the existing resource-aware batch scheduler.

### New Features

- Configure a cleaning mode per room: inherit Dreame settings, vacuum only, mop only, vacuum and mop, or vacuum then mop.
- Configure the cleaning route: inherit, quick or standard.
- Configure mop wetness from 1 to 32; 0 means inherit. The actual device range and step are checked before dispatch.
- Edit profiles when adding or editing a room, or during direct Dreame room discovery.
- Prepare different room profiles for a single segment cleaning command, without splitting the cleaning batch.
- Preserve the existing room cleaning interval controls and stored values.

### Safety and Compatibility

- Existing rooms default to inherited settings. No migration of queue data is required.
- Explicit profiles require customized cleaning to be enabled on the Dreame robot and a verified numeric map assignment.
- Device-scoped registry unique IDs identify the room controls, including renamed entities.
- Supported options, device ranges and reported Home Assistant states are checked before sending a cleaning command.
- Unsupported or unconfirmed settings leave the batch pending. No silent mode substitution or automatic separate cleaning run is performed.
- Profile preparation is bounded and remains inside the XX:30 dispatch window.
- Profile changes for rooms in an active batch are rejected.
- No automatic changes to global cleaning settings, mop washing, shortcuts or map selection.
- Existing room IDs, intervals, queues, optimizer, completion logic and branding remain unchanged.

### Upgrade Instructions

1. Disable automatic dispatch and resolve any active batches.
2. Create a Home Assistant backup and update to v0.1.7.
3. Restart Home Assistant without removing the integration.
4. Open room configuration and set the desired profiles.
5. Enable customized cleaning in the Dreame integration for robots using explicit room profiles.
6. Verify that the room entities offer the desired options and wetness range.
7. Test a small batch under supervision, then re-enable automatic dispatch as appropriate.

### Known Limitations

- Dreame room settings are persistent, not one-shot overrides. Successfully written settings may remain changed if later preparation fails. No automatic rollback is performed.
- Inherit means no override, not restore previous values.
- Vacuum then mop and mixed modes are subject to model and firmware support in the room entities. Global mode support is insufficient.
- Mop wetness is not applied when vacuum-only mode is explicitly selected.
- Home Assistant state confirmation is not independent physical verification. Concurrent external app changes cannot be excluded atomically.
- A failed profile preparation can delay the entire batch until the next eligible window; no automatic split or substitute is attempted.
- Separate vacuuming and mopping intervals, automatic map switching and Matter support are not included.
- Automatic room completion remains dependent on reliable Dreame telemetry.

### Quality Assurance

- 173 local tests passed: 150 existing tests and 23 new profile tests.
- Existing test files and approved branding assets remain byte-for-byte unchanged.
- Tests use isolated Home Assistant doubles; live Home Assistant and physical Dreame validation remain pending.

**Release status: Experimental / Pre-release.**
