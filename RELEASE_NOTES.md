# DODENA Cleaning Manager v0.1.8

## Extended Room Profiles and Manual Batch Dispatch

### Fixes

- Reject final profile confirmation if a room setting resolves to a different registry entity than the one used during preparation.
- Apply moisture settings before route settings, then verify the complete profile together.
- Check configuration and shutdown guards before dispatch reservations and commands.

### New features

- Configure one to three cleaning passes per room using Dreame's room cleaning-times select.
- Configure quiet, standard, strong or turbo suction per room.
- Configure low, medium or high water volume. Self-wash robots can use the supported three-level mop-pad humidity select instead.
- Configure the custom mopping route (off, standard, intensive or deep) where the robot exposes that room-level control.
- Add a central **Clean now** button and a button for each assigned robot.
- Add the administrator-registered `dodena_cleaning_manager.clean_now` action, optionally scoped to a robot.
- Dispatch pending rooms immediately in one batch per eligible robot without waiting for XX:30 or minimum batch release thresholds.
- Respect the maximum batch size, paused rooms, map constraints, device readiness and unresolved batches during manual dispatch.
- Remove obsolete per-robot buttons from this integration's entity registry on reload.

### Usage

```yaml
action: dodena_cleaning_manager.clean_now
```

Optional robot selection:

```yaml
action: dodena_cleaning_manager.clean_now
data:
  robot: vacuum.herbert
```

Manual dispatch deliberately bypasses the automatic dispatch enable switch. It does not collect newly due rooms or add speculative rooms. A robot-specific button filters the normal assignment result; it does not force reassignment. Buttons use Home Assistant entity permissions.

### Requirements and limitations

- Enable customized cleaning in Dreame before using explicit room profiles.
- Select either water volume or numeric wetness; select either cleaning route or custom mopping route.
- The raw packed shortcut `mopping_settings` value is not written. The documented room-level custom mopping route is used when supported. On robots exposing only the ordinary cleaning route, leave custom mopping route set to inherit.
- Unsupported or unavailable room settings prevent batch dispatch. Previously applied settings may remain stored when later preparation fails.
- Physical robot operation and live Home Assistant validation are pending. The release is experimental.

### Quality assurance

- 203 local tests passed, including 30 new tests.
- Two targeted regression tests reproduced failures on v0.1.7 before passing on v0.1.8.
- Manual dispatch, simultaneous triggers, storage errors, map checks, profile validation and action registration tested with isolated HA test doubles.
- Python, JSON, YAML and ZIP validation completed; tests repeated after archive extraction.

### Upgrade

Disable automatic dispatch, finish active batches and create a Home Assistant backup. Update to v0.1.8, restart Home Assistant, configure the new profile fields and test manual dispatch with a small queue before enabling automatic operation.
