# v0.1.26 – Quarter-Hour Scheduling and Safe Cleaning Recovery

## Fixes

- Identify stalled completion outside the dock and provide a specific warning about possible docking or mop-change obstructions. Retain the unresolved reservation until safe recovery is possible.
- Reset stall observation when the cleaning counter or history advances; account for paused washing and station-return operations.
- Provide actionable history-cache and map-geometry diagnostics, including missing or rejected evidence.
- Use validated raw map pixels when optimized geometry provides incomplete segment coverage. Keep geometric areas labelled as estimates.
- Normalize duplicated maintenance device names.

## Features

- Evaluate automatic cleaning queues every quarter hour, at minutes 00, 15, 30 and 45, including matching collection planning and earliest-start forecasts.
- Reconsider pending work after a fully confirmed batch when the robot becomes safely ready, subject to normal cleaning windows, batching and dispatch conditions.
- Highlight the actual cleaning segment when reliable progress data is available, distinguish other rooms in the batch, and show reported outcomes and unresolved review states separately.

## Compatibility

The Dreame history bridge uses locally cached data. Missing or incompatible historical evidence is not treated as proof of a successful cleaning. An unresolved mechanical obstruction may still require manual intervention before automatic dispatch can resume.
