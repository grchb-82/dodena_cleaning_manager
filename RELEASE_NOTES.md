# DODENA Cleaning Manager v0.1.22

## Fixes

- Recognize Dreame mop installation and removal when Home Assistant reports the vacuum as idle. Wait for the mop change to finish before accepting a cleaning completion, releasing a reservation, or issuing another robot command.
- Keep unresolved rooms reserved when a correlated run advances the cleaning counter and its history or room results are still pending. Reconcile matching results when they arrive, including after a Home Assistant restart.

## Home Assistant

- Show mop changes as station activity and identify a stalled mop-change status in completion reviews.
- Use the dashboard example to display the Dreame live map and enable the cleaning path.

## Upgrade

Install version 0.1.22 and restart Home Assistant. To resolve a reserved run manually, verify the rooms in the Dreame cleaning history before recording their outcomes.
