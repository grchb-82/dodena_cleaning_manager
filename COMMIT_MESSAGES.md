# Commit title

v0.1.17 – Priority Room Cleaning and Mop-Aware Ordering

# Commit description

- Make explicit single-room cleaning bypass scheduling and retry restrictions.
- Persist priority requests and safely interrupt active cleaning before dispatching the requested room.
- Preserve positively confirmed room results and requeue interrupted work without increasing failure counts.
- Group cleaning segments by assigned mop type and place designated toilets last within each group.
- Verify and restore temporary Dreame map cleaning sequences using persistent restoration records.
- Expose pending priority requests and interruption and mop-order diagnostics.
