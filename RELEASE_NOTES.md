# DODENA KATHARCH v0.3.0

## Fixes

- Cancelling a queued request no longer postpones the room's next cleaning due date. Due dates are anchored to the last confirmed cleaning, including separate vacuum and mop due dates. An overdue room may be collected again at the next scheduled check; pause the room to defer automatic requests.

## Usage-based cleaning

- Configure one or more PIR motion or radar presence sensors per room, a usage-phase threshold, and a radar occupancy-duration threshold.
- A room becomes due as soon as its usage threshold or maximum cleaning interval is reached. Rooms without usable sensors follow their maximum interval.
- Overlapping detections are counted once. Sustained invalid detections, incomplete observations and robot activity do not earn usage credits. Completed usage credits are stored across restarts and retired after confirmed cleaning.
- Usage-based requests enter the regular cleaning collection and batch scheduling process, including independent vacuum and mop intervals.
- Room cards and the cleaning timeline show usage progress, sensor availability and the maximum due date.

## Configuration and upgrade

Back up Home Assistant, finish ongoing cleaning and apply the update files. Restart Home Assistant and reload the browser. For manually registered Lovelace cards, update the resource URL to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.3.0-katharch`.

Open **DODENA KATHARCH → Settings → Configure integration**, select the integration entry's options and choose **Usage-based cleaning per room**. Assign motion and presence sensors and set the maximum cleaning interval. The initial adjustable usage thresholds are 100 usage phases or 720 minutes of radar occupancy. Separate vacuum/mop maximum intervals are configured under **Edit room**.
