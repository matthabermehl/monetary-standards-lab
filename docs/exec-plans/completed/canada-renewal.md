# Project renewal and working capital in Canada

Started on 30 December 2026 UTC from 5555154. The previous model can stop investment across every business and suppress future proposals. Test whether new plans and current-order finance reduce this failure without concealing losses. Preserve the earlier studies and G01 decision. The extension can be reverted independently.

## Implementation

Separate builders cover projects, lending, conversion and timing, household assets and reporting. Integration owns the common transition and calibration. Independent reviewers examine economics, finance, source custody and replication. Keep external archives outside Git.

1. Schedule maintenance independently from expansion. Vary thresholds, renewal dates and cancellation incentives. Test missed repairs and recovery.
2. Quote financing before approvals. Use approved external invoices, indicative customer orders, lagged receipts and projected debt service. Trace settlement, shortfalls and defaults. Compare prior projects and lending separately and jointly.
3. Compare the change in reserve pressure with the previous level rule and zero pressure. Keep fiat at +2% and fixed stock at −2% initially, with a common-prior control and an identical fixed-stock twin.
4. Reconstruct conversion through 2013 Q4, test the legacy estimate and productivity timing, and incorporate independent household deposits with a legacy buffer comparison.

## Calibration and verification

Train fiat through 2013 Q4 using 67 quarterly growth rates and 64 four-quarter inflation rates. Preserve prior bounds, three starts, two weights, profiles and both shock laws. Use study 1 worlds 101001–101032 for search and 101033–101064 for recheck. Require all eight moments within 0.20 points and Monte Carlo standard error within 0.10 points on both batches. Select by search loss among dual passes, else preserve the best complete diagnostic. Run training pilots only before freezing choices.

Use 128 fresh training worlds from 102001 and 128 study 2 worlds from 103001, simulating from 1997 Q1 and scoring 2015 Q1–2019 Q3. Preserve failures and withhold comparisons with incomplete arms. Report zero bases, conditional growth and changes in mean levels. Keep the earlier model at both its previous and the new settings. Reproduce selected settings and full replay from a clean checkout. Verify source custody, regression tests and delivery. No pandemic or evaluation scores and no policy ranking. The initial graph has 35 of 42 tasks reviewed and G01 remains open.

## Outcome and evidence

Completed as a diagnostic on 30 December 2026 UTC. The [implementation](../../../studies/fit/renewal/README.md) covers the four experiments and uses one transition for all monetary arms. A payroll rounding regression prompted a full restart before development scoring. The [review record](../../REVIEWS.md) describes four independent checks. An archive creation error was corrected before the first completed replay and is now covered by an exclusive-create regression.

The corrected search used six workers. Both 32-world batches were reproduced for both selected diagnostics. None of 510 candidate settings passed. The first-quarter working capital shock alone precludes fitting the selected uniform GDP moments. The final 63 growth rates remain too volatile. The 128-world controls show strong sensitivity to the old cash target and reserve rule. G01 remains open and no ranking follows.

At 3f4283b using Python 3.12.16, `sh tools/check_python.sh` passed 738 tests, including 40 for this study. The separate `python3 -B tools/plan.py verify G01` historical regression passed 16 tests on the unchanged original study. The [replay commands](../../../studies/fit/renewal/methods.md#reproduce) with five workers and four workers produced byte-identical summaries and world records. The clean checkout used an independent household recapture. The earlier adaptive replay also matched both stored artifacts byte for byte. No raw captures or per-world histories are included.
