# DODENA KATHARCH v0.2.0

## Fixes

- Restore the native Home Assistant integration configuration button so room and door contact settings can be opened without a navigation loop.

- Preserve queued requests and manual dispatch intents when access is lost during preparation of an unsent batch, without recording a failed cleaning or imposing a failure retry delay.
- Prevent access-blocked priority requests from claiming a robot or interrupting an unrelated cleaning run. Keep already attempted interruption recovery separate from new cleaning requests.

## Features

- Introducing DODENA KATHARCH, with a native Home Assistant sidebar entry and a responsive, localized interface that follows the DODENA design language.
- View configured rooms, queued requests, confirmed current cleaning activity and door-blocked requests at a glance.
- Access room status, the cleaning timeline, robot maintenance, resource estimates and integration settings from the new panel.
- Submit room cleaning requests, priority requests and cancellations through administrator-authorized actions.
- Configure optional Home Assistant binary door contacts per room, including multiple required contacts and sensors shared across rooms.
- Defer inaccessible rooms without starting a cleaning attempt when any required contact is closed, missing, unknown, unavailable or restored-only.
- Apply access checks to automatic and manual cleaning, priority requests, fallback robots, continuation batches and speculative early rooms. Recheck access throughout preparation and immediately before sending the cleaning command.
- Keep inaccessible work queued while accessible rooms remain eligible for batch planning.
- Display door access, waiting reasons and automatic check times in the panel, planning card and queue sensor.

## Configuration and operation

After installation and a Home Assistant restart, open **DODENA KATHARCH** in the sidebar. Use **Settings** to access the native integration options.

Under **Door access per room**, assign contacts that report `on` when open and `off` when closed. Select all contacts required for passage into a room. An empty selection disables the room's door gate.

Automatic cleaning reconsiders deferred work at eligible quarter-hour and post-completion checks. Door changes refresh the display without independently triggering automatic cleaning. Explicitly queued manual and priority requests are reconsidered by the runtime monitor. Closing a door after command delivery does not automatically stop the current cleaning.

For a separate Lovelace dashboard, use `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.2.0-katharch` as the JavaScript module resource. If updating an earlier 0.2.0 build, apply the new files, restart Home Assistant and reload the browser.
