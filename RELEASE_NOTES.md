# DODENA Cleaning Manager v0.1.18

## Compact Lovelace Cleaning Timeline

### Fixes

- Classify normal final station activity separately from completion errors.
- Add a dedicated completion activity sensor.
- Identify historical room cleaning errors and expose the current failure status.

### Cleaning Planning Card

- Add a compact, responsive Gantt-style Lovelace card for all configured rooms.
- Show the last confirmed cleaning, interval start, next due date and earliest possible cleaning start on a shared timeline.
- Highlight overdue intervals in red and display a moving current-time marker.
- Display waiting, priority, active, interrupted, paused and review-required room states alongside interval status.
- Add automatic planning sensor discovery, optional source selection, urgency and alphabetical sorting, and configurable past and future time ranges.
- Expand individual rows to inspect interval anchors and separate vacuuming and mopping due dates.
- Support German and English labels, Home Assistant time zones, and light and dark themes.

### Planning Data

- Add a central planning sensor with language-independent structured room data.
- Publish confirmed cleaning times, interval forecasts and reservation status for dashboard visualization.
- Provide the bundled card through a static JavaScript module resource without an additional frontend integration.

### Setup

1. Install v0.1.18 and restart Home Assistant.
2. Add `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.1.18` as a JavaScript module under dashboard resources.
3. Add a manual dashboard card:

```yaml
type: custom:dodena-cleaning-card
title: Cleaning plan
past_hours: 72
future_hours: 48
sort: urgency
```

The earliest start marker represents a possible scheduled batch check, not a confirmed appointment. Active rooms represent managed reservations, not necessarily current physical cleaning. The card is read-only.

### Release Status

Experimental
