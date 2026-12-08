# DODENA Cleaning Manager v0.1.15

## Resource Tracking and Maintenance Notifications

### Bug Fixes

- Prevent malformed legacy monetary data from discarding valid resource learning and maintenance records during upgrade.

### Resource Management

- Remove material price configuration, cost calculations and monetary attributes.
- Remove cumulative material costs and the 30-day and 365-day cost sensors.
- Focus resource management on consumption estimates, consumable status, service records and maintenance notifications.
- Keep financial management outside Cleaning Manager, in Home Inventory. No automatic transfer or synchronization is included.

### Upgrade

- Automatically migrate v0.1.14 resource settings and remove legacy monetary fields from stored resource records.
- Retire the three former cost sensors per robot from the integration's entity registry, including renamed or disabled entries.
- Historical Home Assistant Recorder data is not purged automatically. Remove references to retired cost sensors from dashboards or automations if necessary.
- Create a Home Assistant backup, disable automatic dispatch, resolve active batches, install v0.1.15 and restart Home Assistant. Review resource settings and resume automatic dispatch.

### Release Status

Experimental
