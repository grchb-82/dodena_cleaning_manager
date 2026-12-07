# DODENA Cleaning Manager v0.1.13

## Native Room Selection, Queue Visibility and Adaptive Branding

### Bug Fixes

- Reject contradictory terminal outcomes for previously settled room results instead of silently ignoring them.

### Native Room Selection

- Select a Home Assistant area or a DODENA room device in the action editor without entering a Dreame segment ID or an internal room key.
- Support area and device selection for immediate single-room cleaning and cancellation.
- Select multiple areas or room devices when requesting queued cleaning.
- Validate the entire multi-room selection and persist it as one transaction.
- Reject foreign, disabled, missing or ambiguous room devices and ambiguous area assignments.
- Support existing internal `room` keys in YAML automations.

### One-Time Cleaning Profiles

- Add optional native action fields for cleaning mode, cleaning route, suction, wetness, cleaning passes, water volume and custom mopping route.
- Leave a field unset to use the normal room profile.
- Support the existing YAML `profile` object as an alternative to individual fields.
- Reject mixed profile input methods and conflicting moisture or route settings.

### Queue Visibility

- Add Waiting rooms and Running rooms sensors to the central device.
- Expose pending and unresolved room details, priority, queue age timestamps, dispatch blockers and applicable recent start errors in the central queue attributes.
- Distinguish room and robot windows, retry delays, paused rooms, missing mappings, unavailable robots and unresolved reservations.
- Show the next temporally eligible automatic XX:30 check, where a matching slot can be found within the bounded forecast horizon.
- Provide a Markdown dashboard example for pending and unresolved room information.

### Branding

- Add transparent light and dark robot icons in standard and high-resolution sizes.
- Use the original DODENA wordmark with black DOD for light themes and white DOD for dark themes.
- Preserve the white badge and red ring design in both themes.

### Requirements and Limitations

- Area selection requires exactly one registered DODENA room device in each selected area; use device selection for ambiguous or unassigned areas.
- Choose exactly one target input method. Multi-room selection queues work; immediate single-room cleaning remains scoped to one room.
- One-time overrides require explicit normal profile values. The native action fields offer generic options; the robot and its active map determine actual support.
- Queue eligibility is a read-only estimate of current dispatch guards, not a guarantee of profile preparation or a physical start. Historical start errors may no longer apply.
- The temporal forecast searches approximately eight days after the current time or applicable retry deadline. Collection thresholds, device availability and active reservations can delay dispatch beyond that time.
- Long room-name sensor states are abbreviated; complete names remain in their attributes.
- Theme-specific local branding depends on Home Assistant frontend support and image caching.

### Upgrade Instructions

1. Disable automatic dispatch and resolve any remaining active batches.
2. Back up Home Assistant, install v0.1.13 and restart Home Assistant.
3. Assign each DODENA room device to its intended Home Assistant area, if using area selection.
4. Review the new action fields and central queue sensors.
5. Test a single-room action before enabling automatic dispatch.

### Release Status

Experimental
