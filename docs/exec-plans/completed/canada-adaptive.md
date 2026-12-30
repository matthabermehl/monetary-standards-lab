# Expectations, corporate vulnerability and external demand in Canada

Completed as a diagnostic, 30 December 2026 UTC. The firm study was merged at 8cb2e56. Keep the earlier results and the G01 acceptance rules intact. Deliver this retrospective extension on a separate branch. Reverting it should leave the earlier studies usable.

## Objective and responsibilities

The previous model produced rapid growth outside extraction and a large swing in fixed-stock investment when its inflation anchor changed. This study asks how the results change when actual transactions inform forecasts, historical corporate accounts constrain firms and buyers face lagged external conditions. Separate builders own beliefs, corporate statements, formal insolvencies, trade inputs and supplier clearing. Integration owns the financial transition and calibration. Independent reviewers check methods, source custody, accounting and numerical replication.

## Design before fitting

- Begin fiat at +2% and fixed stock at −2%. Use the same update after each realized CPI change, with experience, forecast error, credibility and reserve pressure. Preserve the old static rule and common opening beliefs as controls.
- Use training-period Canadian nonfinancial cash and borrowing relative to revenue for balance sheets, and earnings and interest coverage to assess financing. Keep missing industry detail explicit. Use formal business filing rates as a separate distress benchmark. A loan default in a small simulated economy cannot be read as a Canadian filing probability.
- Split each industry into two businesses with different sizes, cash, leverage and customer concentration. Book actual payments. Where a quarter of bills precedes revenue, permit an explicitly underwritten operating line and repayment from completed sales. Keep equity, deposits, collateral and reserves reconciled. No automatic rescue.
- Use lagged export growth, the Canadian price of US dollars and the price of equipment in investment decisions. These are conditional Canadian inputs in all arms. Do not infer a Bitcoin exchange rate from Canadian history.
- Fit only fiat using 67 quarterly growth and 64 four-quarter inflation observations ending 2013 Q4. Retain both shock distributions, the four previous bounds, three starts, two weightings, profiles, 32 search and 32 recheck draws beginning at 91001. Keep the 0.20 point discrepancy and 0.10 point simulation error criteria. Select by equal-domain search loss among dual passes, otherwise keep the best complete search diagnostic. Use 128 fresh training worlds from 92001 and 128 matched development worlds from 93001. Keep 2014 as a bridge and score 2015 Q1–2019 Q3. Do not fit to the downturn or open the pandemic or evaluation windows.
- Retain the prior calibration as a benchmark and rerun the prior model at the new macro settings. Check common starting beliefs, fixed expectations, financing assumptions, external signals and firm differences at unchanged settings. Keep failures in private archives and suppress affected comparisons. No ranking or historical acceptance follows from a diagnostic.

## Verification

The initial graph, oracle and 24 tests passed. Start with synthetic inputs and deliberate violations. Then verify the source captures and calendar, run a training pilot, freeze choices, fit and replay, repeat from a clean checkout and obtain independent reviews. Keep raw captures, search histories and the handoff outside Git.

## Outcome and decisions

The shared model and search were frozen at `7a25a1d`. The paired replay and decomposition are at `7652af3`. Prior to fitting, a one-world training pilot using the prior uniform settings produced −4.87% annual inflation. Dividends before final sales trapped liquidity at suppliers selling to households. The revised model settles after final collections and protects the operating line. In the same pilot mean inflation was −1.94%. Testing a credibility-weighted reserve term instead of the inherited pressure weight gave −2.16% for fiat and −8.68% for fixed stock in that pilot. We retained the inherited pressure coefficient as the shared control. These pilot observations influenced design and supply no independent validation.

The [new results](../../../studies/fit/adaptive/README.md) reject both fitted variants. All 30,816 calibration histories and 10,752 replay histories completed. The search window stops at 2013 Q4. An inherited conversion parameter used observations through 2014 Q3. This limits any independence claim for the bridge year. No protocol status was changed.

Source recapture reproduced all retained payloads. A clean checkout reproduced both candidate archives and the calibration using three workers after the initial five-worker search. The complete new report and world archive reproduced byte for byte using four workers in a clean checkout. The earlier five-business replay reproduced its full archive and published results. The historical G01 command passed all 16 reproduction checks. The initial integrated Python suite passed 697 checks. The missing-ratio regression brought that to 698 including 52 adaptive tests. See [independent reviews](../../REVIEWS.md) and [diagnostic follow-ups](../../../studies/fit/adaptive/diagnosis.md).

The first fit took about five minutes on five workers and the paired replay about two minutes. Resource needs are small relative to new data and modeling work. Household credit and default measurement, project renewal and working-capital timing, and defensible expectation formation remain open. Historical and comparative acceptance cannot be scheduled from these results.
