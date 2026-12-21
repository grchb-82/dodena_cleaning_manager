# DODENA KATHARCH v0.2.1

## Fixes

- Finish ongoing cleaning before starting a priority room request, including cleaning started outside KATHARCH. Priority requests no longer issue stop commands.
- Preserve priority requests while the robot is busy or a required door is closed or unavailable. Recover previously attempted interruption records without issuing a new stop command.
- Prevent repeated priority requests for rooms already being cleaned from creating duplicate active work.

## Features

- Configure room access directly in the KATHARCH sidebar: **Rooms → Door access and NFC**. Select one or more binary door contacts and save without reloading the integration.
- Assign two optional Home Assistant tag IDs to each room. A regular NFC/RFID scan queues cleaning through normal planning; a priority scan promotes or queues that room for the next eligible start.
- Prevent duplicate tag assignments across rooms and maintenance actions. Repeated scans do not create duplicate pending requests.
- Respect room pauses for tag-triggered requests and retain door and robot readiness checks for both tag types.
- Add a dedicated **Map** page with accessible Dreame live and saved floor-map cameras, robot/floor selection, and room status markers when floor identity, segment mapping and camera calibration are verified.

## Installation and configuration

Back up Home Assistant, allow running cleaning to finish, then update the integration files and restart Home Assistant. Reload the browser and open **DODENA KATHARCH** from the sidebar.

- Configure contacts and tag IDs as an administrator in the room editor. NFC/RFID readers must publish Home Assistant `tag_scanned` events.
- Select an available Dreame map in **Map**. Live robot position and path depend on the Dreame camera; saved floor maps are not live views.
