# Commit messages — v0.1.5

## Combined upload (recommended for GitHub web UI)

**Title**

```text
v0.1.5 – Map-aware Dreame Discovery and Cleaning Feedback
```

**Extended description**

```text
- Fix unsafe segment-only mappings on robots exposing numeric map identities.
- Scope duplicate checks to robot, map and segment; preserve existing room IDs.
- Add guided map and segment selection for primary and fallback assignments.
- Add read-only capability, station and shortcut room-profile discovery.
- Correlate fresh cleaning history, counter and observed segment evidence.
- Requeue explicitly failed rooms only when the complete batch outcome is known.
- Keep ambiguous and interrupted observations available for manual review.
- Preserve hourly XX:30 dispatch, resource-aware batching and approved branding.
- Add regression tests for multi-map safety, result correlation, registry isolation and configuration flows.
- Update documentation, English release notes and quality report.

Experimental release. Live Home Assistant and physical Dreame validation are pending.
Existing map-less assignments on map-aware robots require explicit remapping.
```

## Optional separate commits

```text
fix: validate numeric map identity before segment dispatch
feat: add map-aware primary and fallback discovery
feat: expose read-only Dreame capabilities and correlate cleaning results
test: cover map safety, completion evidence and registry isolation
docs: document migration and experimental v0.1.5 release
```
