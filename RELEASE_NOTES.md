# DODENA Cleaning Manager v0.1.24

## Cleaning Completion Recovery and Adaptive Learning

### Fixes

- Reconcile unconfirmed Dreame dispatches against fresh matching task evidence; distinguish the known `water_stain_cleaning` signature rejection from uncertain delivery.
- Re-evaluate transient segment-result conflicts without accepting foreign rooms or treating an aggregate history entry as proof of individual room completion.
- Preserve explicitly observed completed rooms after a genuine interruption and release unresolved work after sustained safe dock observations.
- Process manually selected pending requests immediately by mop type, including subsequent groups, while retaining device, map and reservation safeguards.
- Keep per-room area measurements independent of unavailable or ambiguous duration counters.
- Consolidate repeated completion notifications and normalize duplicate robot display names.

### Adaptive learning

- Derive separately labelled area estimates from consistent, comparable one-pass cleaning batches with sufficient independent observations.
- Use explicit per-room completion and station-count fields from correlated cleaning history when exposed by the Dreame history sensor.
- Add an independently calibrated aggregate mop-area and wash-count water workload model, allowing homogeneous mop batches to contribute without a per-room moisture split.

### Installation

Install v0.1.24 over v0.1.23 and restart Home Assistant. Refresh the Lovelace resource to `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.1.24`. Confirmed full tank cycles are required before the new water model can estimate consumption. Historical metadata support depends on what the installed Dreame integration exposes in its history sensor.
