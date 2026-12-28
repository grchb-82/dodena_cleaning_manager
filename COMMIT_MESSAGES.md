# Commit title

Add usage-based room cleaning intervals and correct cancellation due dates

# Commit notes

- Make PIR motion events and radar occupancy optionally determine earlier room cleaning due dates, bounded by configurable maximum intervals.
- Combine overlapping sensor activity and persist room usage credits until confirmed cleaning; fall back to time-based due dates when sensors are unavailable.
- Integrate usage-based work into regular collection, batch scheduling and separate vacuum/mop intervals.
- Display usage progress, sensor availability and maximum due dates in KATHARCH and its planning card.
- Correct cancellation handling so cancelling a queued request does not postpone the room's cleaning due date.
- Release DODENA KATHARCH 0.3.0.
