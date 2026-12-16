# DODENA Cleaning Manager v0.1.23

## Fixes

- Keep rooms with different Dreame mop assignments out of the same cleaning command. Leave rooms with unavailable assignments queued and check the selected rooms again before dispatch.

## New behavior

- Collect rooms separately for each mop type when automatic mop changing is enabled. A single room can form its own batch.
- Release a group at an eligible check when no room with the same mop can join before the group's first collection deadline. The forecast considers due dates, compatible start windows and retry delays.
- Apply room-count and area thresholds, batch caps and eligible lookahead rooms to each mop group. Collect vacuum-only requests separately on multi-mop robots.

## Upgrade

Install v0.1.23 and restart Home Assistant. Review room mop assignments on the active Dreame map. Automatic batches are considered at the regular hourly dispatch check at :30.
