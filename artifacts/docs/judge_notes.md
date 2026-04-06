# Judge Notes

- We added a data-quality validation layer before optimization, so the solver does not blindly trust inconsistent inventory.
- We added a policy guardrail layer with hard and soft constraints to reflect enterprise security and operating standards.
- We added richer assignment scoring with explicit decision traces, so every app-to-QM decision is explainable numerically.
- We support a routing mode called `backbone` to compare direct demand-driven channels with a sparse backbone design.
- We expanded the complexity score beyond channel count to include hops, density, fan-out, security crossings, cycles, and isolation.
- We generate architect-facing artifacts for assumptions, migration, risks, policy violations, and data quality.

- Input quality score: 1.0
- Severe validation issues: 0
- High-severity policy violations: 1
