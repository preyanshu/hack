# Assumptions

- The supplied CSV inventory is the authoritative source of truth for current-state analysis.
- Producer-consumer relationships can be inferred from shared queue evidence and application roles.
- LLM enrichment is advisory only and never overrides hard optimization constraints.
- PCI-like and critical workloads require stricter placement controls than general workloads.
