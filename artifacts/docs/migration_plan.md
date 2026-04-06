# Migration Plan

## Phase 1

- Freeze the as-is inventory and validate source CSV completeness.
- Review application to queue manager assignments with SMEs.
- Approve security-sensitive applications before cutover.

## Phase 2

- Provision one target queue manager per application owner mapping.
- Create local consumer queues and producer-side remote queues.
- Create only the synthesized sender/receiver channel pairs listed below.

## Phase 3

- Repoint producers to their assigned local queue manager.
- Validate consumer reads from local queues only.
- Run message regression tests on every producer-consumer pair.

## Channel Set

- QM_CARD_A -> QM_FRAUD using QM_CARD_A.QM_FRAUD / QM_FRAUD.QM_CARD_A
- QM_FRAUD -> QM_LEDGER using QM_FRAUD.QM_LEDGER / QM_LEDGER.QM_FRAUD

## Assignment Decisions

- PPCSM: WL6ER2D
- PPACME: WL6ER2D
- APP8A: WL6EX2C
- APP0K: WL6EX2C
- CGW: QM_CARD_A
- FRD: QM_FRAUD
- LEDGER: QM_LEDGER
