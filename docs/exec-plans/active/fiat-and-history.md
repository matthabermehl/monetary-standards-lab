# Fiat production and a Canadian historical check

Starting point is the reviewed tree merged at c5af007. The two open tasks are [G01 and G02](../../../protocol/work.json). [Stage G](../../../PLAN.md#G--external-challenge) and the [inference rules](../../INFERENCE.md) govern the scope.

1. Acquire only the Canadian training and development slices. The data builder extracts dated releases from The Daily. Integration independently resolves WDS vintage members and cross-checks growth. Keep raw responses outside Git. Keep present-day revisions separate. Stop before 2020.
2. The fiat builder owns the two-household monetary production model. A separate builder compares an independent stock-flow implementation with settled bank events. Integration compares consumption and output under common shocks with the isolated one-asset benchmark and records closure differences.
3. The fitting builder owns the parameter search and recovery. Historical moments must come from training vintages. Use the last vintage available before the existing March 2015 training freeze. Treat 1997 Q1 as a level and the first available growth as 1997 Q2. For the initial stationary model, test mean and standard deviation of real quarterly consumption and GDP growth in percentage points, without subtracting historic trend. Keep model failures. Do not infer changes in household hardship from an aggregate fit.
4. A separate builder scores rolling development forecasts against first releases. Report missing targets. Independent internal reviews cover economics, econometrics and data stewardship before acceptance. Reproduce all runnable checks from a clean export. Record the reviewed revision and remaining limits.

No registration, evaluation scores or release. If a source changes, isolate its capture and withhold dependent results. A failed empirical fit stays in the report. Reverting this branch leaves the reviewed F04 reference in place. No old receipts are changed by adding new comparison cases.
