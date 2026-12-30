# Canadian investment by industry

Completed study, 30 December 2026 UTC. Integration owns the shared transition, calibration and delivery. The starting point is the unmerged investment study at 77941ad on top of main fb2579a. No merge is part of this work. Revert this extension to remove it, keeping the aggregate investment replay intact.

## Objective and limits

The prior aggregate model severely underestimated the known 2015–16 investment contraction. Test whether concentrating oil exposure and propagating orders, expectations, delayed projects and credit decisions improves historical fidelity. This is a retrospective G01 study. Keep external responses, individual histories and search archives outside Git. Use only reference periods through 2013 Q4 in the new searches. Revised inputs preclude a real-time forecasting claim. Retain 2014 as a bridge and 2015 Q1 through 2019 Q3 for development. Keep the crisis and later evaluation periods closed. Do not change acceptance criteria or issue a G01 receipt.

## Design before fitting

- Separate builders own the Canadian buyer series, asset mix and integer allocation. Independent reviewers examine stewardship, economics and replication. Group investment into direct extraction, construction, manufacturing, transportation and a residual. Use real flows and mean shares from 1997–2013. Relative volatility of annual log changes scales the assumed response to adverse news. Use the prior 1998–2013 lagged oil slope in extraction alone. Use the prior fixed-share exposure in the aggregate benchmark.
- Treat purchases of structures, equipment and intellectual property as orders for construction, manufacturing and other activities. This is an asset proxy, with no measured domestic sourcing fractions or direct extraction or transportation supply contracts. Allocate completed goods once. Keep the consolidated production account, bank debt, national prices and wages. Each industry has its own stock, investment plans, fulfilled sales, confidence and postponed projects. Use only previously delivered sales when updating expectations. Discount project lending limits using lagged sales and collateral. Record deferred, released, credit-denied and production-limited lots separately.
- Estimate the common four macro parameters for both aggregate and industry models under the two existing shock laws. Use the original bounds, three starts, two weightings, profiles, 32 search and 32 recheck histories from 71001. Fit means and standard deviations for C, Y, their gap and four-quarter inflation using 67 quarterly and 64 annual changes. Keep 0.20 point errors and 0.10 point simulation error limits. Minimize equal-domain search loss among settings passing both batches or retain the best search diagnostic if none passes. Do not choose settings by later performance.
- Use 128 new matched training worlds from 72001 and development worlds from 73001. Also report the legacy through-2014-Q3 training window. Pair fiat and the two identical fixed-base arms with identical state, information, lending standards and shocks. Contrast the new fit with its aggregate counterpart, the same macro parameters without sector detail, and one-at-a-time removal of supplier feedback, deferral, project credit or the oil shock. Include flat oil after 2014 Q2, a common expectations prior and smoothed hours. Retain failures, withhold affected cells, compare annual changes for each industry and national investment per worker, and report dated macro errors.

## Verification

The graph checked 35 reviewed tasks, with G01 ready. Opening oracle and 24 tests passed. Verify cases with deliberate violations, fresh retrieval and offline replay, prior study results unchanged, full Python and G01 checks and independent reviews on the implementation. Record discrepancies before interpreting the outcomes.

## Follow-up after inspecting the first replay

The primary uniform fiat run resubmitted about 13,104 lots while deferring only 308 during 2015–16. It predicted a 3.56% increase in national investment per worker. With the same parameters, common worlds and identical histories through 2014 Q4, test three temporary changes separately. Suspend resubmission in 2015–16, exclude deliveries of resubmitted lots in these two years from the following quarter’s persistent plan, or remove project limits and collateral discounts only during these two years. For the second test give resubmissions first priority within each industry. Retain every original case. Do not use the episode to choose new coefficients.

## Outcome

Code revision `9618089` ran on Python 3.12. Fresh source captures matched earlier observation bytes and each offline summary matched acquisition. A clean checkout passed 597 tests via `sh tools/check_python.sh`. Repeating the [documented commands](../../../studies/fit/network/README.md#reproduction) reproduced all four candidate archives, calibration summary, full report and private per-world archive byte for byte. The earlier investment study also reproduced its complete report and per-world records. See the [reviews](../../REVIEWS.md).

None of 1,419 candidate records cleared both calibration batches. The industry model underestimated cuts in extraction and predicted growth elsewhere. Suspending resubmission or excluding returning projects from the next plan reduced the simulated expansion without reversing it. Keep G01 open. Direct evidence of permanent cancellations and domestic supplier transactions would discriminate among the remaining mechanisms.
