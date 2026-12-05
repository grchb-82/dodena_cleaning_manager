# DODENA Cleaning Manager v0.1.3

## Batch sensor isolation and local branding

Experimental release based on v0.1.2. The existing hourly batch optimization remains unchanged.

### Fixed

- The active-batch sensor now publishes a deep copy of its batch data rather than exposing the coordinator's mutable queue. In-process consumers cannot accidentally modify the underlying batch state through the returned attributes.
- Added regression coverage for nested mutation and snapshot isolation. Both tests reproduced the issue on v0.1.2 before the fix.

### Added

- Approved black robot vacuum icon with the circular DODENA badge, supplied in 256 × 256 and 512 × 512 PNG formats. The original composition is retained.
- Original DODENA wordmark for the native Home Assistant device header, with standard and high-resolution assets. The transparent original is trimmed and proportionally resized; dark-mode variants retain the original colors on a white backing.
- Native local brand assets under `custom_components/dodena_cleaning_manager/brand/`. No frontend patches, additional HTTP endpoints or runtime dependencies are required.
- Tests for supported filenames, PNG integrity and asset dimensions.

### Compatibility and upgrade

- Minimum targeted Home Assistant version remains 2026.10.0. Local branding is supported by Home Assistant starting in 2026.3.
- Back up Home Assistant, disable automatic dispatch, resolve active batches, replace the integration files (including the `brand` folder), and restart Home Assistant. Do not remove the integration entry. Verify the update before re-enabling automatic dispatch.
- Existing room mappings, entity IDs, queue storage format, intervals and batch policies are unchanged.
- Device header branding applies to devices created by Cleaning Manager. Devices owned by Dreame or other integrations keep their respective branding. Actual display is controlled by Home Assistant's frontend and may be cached.

### Validation

All 70 local tests passed: 65 existing tests, 2 new sensor regression tests and 3 branding tests. The original tests were preserved byte-for-byte. The regression and packaging checks do not substitute for a real Home Assistant runtime test. Physical robot testing, actual UI rendering and Marketplace approval remain unverified.

### Known limitations

- Successful room cleaning still requires manual or externally verified confirmation.
- No automatic map validation, cleaning history reconciliation, separate vacuum/mop dispatch or Matter adapter yet.
- Actual mop washing and water consumption are controlled by the robot; no change to physical cleaning settings is included in this release.
