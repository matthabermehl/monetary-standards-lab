# Household services, credit and settlement

## Starting point

At c44b228 the register contains 16 accepted tasks. The D04 and E03 acceptance commands fail because their test modules are absent. The first objective is to preserve people and payments through displacement and settlement. The next is a reproducible comparison of contracts under fixed prices and explicit funding assumptions.

## Sequence

1. Build D04 and E03 in separate worktrees. Check the household denominator, required work, cash priorities, reserve settlement, equity and funding limits independently.
2. Once their prerequisites have passed, join household and pool histories for D05, model durable services in I01, and add bank resolution and fiscal operations in E04 and F02. Test exposures that change hands across modules.
3. Follow the [work register](../../../protocol/work.json) for the research note, pricing, settlement rules and later work. Record each accepted revision and any limits in the [review log](../../REVIEWS.md). Leave blocked dependencies visible.

## Acceptance and recovery

Use small synthetic CPU cases. Each builder and independent reviewer uses the named task acceptance command. The integration owner checks changes, runs affected tasks and regressions in clean exports and maintains the register. Any material change to a prerequisite reopens its dependent reviews. Restart from the register and the next-task command in the README.

No empirical validation, confirmation sample or release is authorized by a passing software check. Preserve missing sources, economic failures and denied needs. Before delivery check the full Python suite, both Julia bridges, the publication diff and hosted checks.
