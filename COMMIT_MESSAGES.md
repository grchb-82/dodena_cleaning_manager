# Commit message – v0.1.10

## Title

v0.1.10 – Room Cleaning Reliability and Dispatch Diagnostics

## Extended description

- Fix room profile preparation when a cleaning mode change unlocks dependent controls.
- Recognize customized cleaning through the verified robot switch when the vacuum attribute is missing.
- Improve verification of room settings and report unavailable or unsupported options.
- Validate segment requests before dispatch and reject invalid room identifiers.
- Correlate cleaning history with the actual command time and Dreame's timestamp precision.
- Observe robot state changes and reject non-room cleaning evidence.
- Handle unknown and malformed room timestamps without interrupting interval scheduling.
- Add a persistent Last start error sensor with per-robot dispatch details.
