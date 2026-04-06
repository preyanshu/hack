# Rollback Plan

- Preserve as-is topology export before cutover.
- Migrate by application cohort.
- Validate queue reachability after each cohort.
- If high-severity policy or regression failures appear, revert affected producers to prior queue managers.
