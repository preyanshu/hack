# Regression Test Plan

- Verify one queue manager per application.
- Verify no channel objects for same-QM flows.
- Verify deterministic sender/receiver naming.
- Verify policy violations are emitted when PCI and non-PCI apps mix.
- Compare direct and backbone routing outputs.
