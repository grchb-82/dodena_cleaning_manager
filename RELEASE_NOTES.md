# DODENA Cleaning Manager v0.1.19

**Adaptive Resource Learning and Consumable Management**

## Fixes

- Reject ambiguous moisture-weighted consumption estimates and detergent switch changes during cleaning.
- Invalidate affected resource estimates when unaccounted external activity is observed.
- Distinguish current cleaning counters from cumulative or historical counters.

## Adaptive Room Learning

- Learn cleaning area and duration for each robot, map, room and configured cleaning profile.
- Derive robust estimates from recent confirmed observations.
- Separate observed cleaning and station phases.
- Use learned room areas to improve water consumption weighting.
- Show learned values and sample details directly in the Cleaning Plan card.

## Detergent Management

- Configure three independent detergent compartments with individual names, capacities and warning thresholds.
- Configure floor and mop-washing dosing channels, including room-specific assignments.
- Learn compartment consumption from confirmed empty-to-full cycles.
- Support individual NFC refill and calibration confirmations.
- Display compartment estimates and unknown states in the Cleaning Plan card.

## Consumable Maintenance and Inventory

- Configure replacement thresholds for the main brush, side brush, filter and dust bag.
- Display replacement warnings and inspection hints in the Cleaning Plan card.
- Emit optional maintenance confirmation events after persistent NFC confirmations.
- Include unique booking keys for idempotent Home Inventory consumption actions.
- Configure inventory booking through Home Assistant event-triggered automations.

## Setup

Restart Home Assistant after installation and update the dashboard resource URL to:

`/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.1.19`

Configure detergent capacities and known dosing assignments in the resource settings. Learning requires attributable observations; ambiguous consumption remains unknown. See the README for NFC calibration and Home Inventory automation setup.

## Release Status

Experimental
