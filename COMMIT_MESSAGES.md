# Commit Title

Collect and dispatch Dreame rooms by mop type

# Commit Notes

- Create separate room batches for each Dreame mop type when automatic mop changing is enabled.
- Release each mop group at an eligible dispatch check when no matching room can join before its collection deadline.
- Apply room limits and lookahead within each group. Recheck mop assignments before starting the robot.
- Release version 0.1.23.
