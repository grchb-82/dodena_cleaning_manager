# Commit Title

Fix cleaning completion recovery and DeviceInfo compatibility

# Commit Notes

- Reconcile persisted cleaning commands after Home Assistant startup and a telemetry stabilization period.
- Recognize late explicit segment results using fresh history, matching room evidence and the cleaning counter.
- Distinguish current robot or station errors from interrupted cleaning history and normalize explicit no-interruption markers consistently.
- Extend continuous dock recovery to five minutes, reset it on new history or review progress, and keep normal waits out of the error channel.
- Escalate persistent terminal telemetry waits without releasing uncertain jobs or creating false successful cleaning records.
- Add bounded completion telemetry and recovery diagnostics.
- Construct resource device information using DeviceInfo and retain existing device identifiers.
- Release version 0.1.21.
