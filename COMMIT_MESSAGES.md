# Commit Title

Handle Dreame mop changes and delayed cleaning results

# Commit Notes

- Treat Dreame mop installation and removal as active station phases and guard robot commands during those phases.
- Keep unresolved rooms reserved when a matched run advances the cleaning counter before complete results arrive.
- Surface stalled mop changes and pending room evidence in Home Assistant.
- Document the Lovelace live map and path setting. Bump the integration to 0.1.22.
