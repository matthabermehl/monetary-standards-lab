# How foreign bids affect public investment

**Post hoc sensitivity.** We examined the [2015 Q4 forecast discrepancy](structural.md#what-actually-moves) before choosing these tests. The original forecasts, failed calibration checks and scoring decisions remain in force. We use the first eight paired uniform worlds (163001–163008) for all three rules. The original-rule numbers below therefore differ from the 32-world headline results.

## What changes at the auction

Hold each case's simulated history fixed until the issue quarter. From the issue through four quarters later, change how much of the foreign investor's earmarked cash is eligible to bid for new bonds. Recalculate the earmark each quarter using the original federal coupon, currency expectations, target and transfer rules. A change in actual purchases can affect subsequent cash and spending. Existing holders can still roll over maturing principal separately.

* **Original.** Bid the entire earmark when the federal coupon meets the required return, otherwise zero. Recompute this zero-width control and require exact agreement with archived levels, growth rates and completion status.
* **Spread.** Distribute required returns uniformly across a range from 50 basis points below the original hurdle to 50 above it. A federal coupon 25 basis points below the hurdle qualifies one quarter of the earmark. A coupon at the hurdle qualifies half. Round down to whole nominal ticks. This illustrative spread has no empirical calibration.
* **Regional.** Separately, use the regional coupon (federal plus 50 basis points) for the all-or-nothing eligibility decision. This remains one shared bid ceiling. It does not implement separate demand schedules for each issuer.

The fiscal simulation settles each auction, budgets and trade normally. The additional audit checks the bid against the earmark, issuance less maturing foreign principal against the bid, and closing foreign deposits against opening cash plus interest, principal returned and imports, less issuance and exports.

## The 2015 Q4 issue

The target was 2016 Q4. The first release showed real government investment growth of 2.77% and GDP growth of 1.95%. The following percentages average annual changes measured within each world, with differences in percentage points.

| Bid rule | Investment baseline | Informed | Difference | GDP baseline | Informed |
|---|---:|---:|---:|---:|---:|
| Original | −12.82 | 55.40 | +68.23 | 1.238 | 1.238 |
| Spread | −0.11 | 26.12 | +26.23 | 1.238 | 1.461 |
| Regional | 51.40 | 6.80 | −44.60 | 1.238 | 1.863 |

Only regional bonds were issued at the target auction in all 48 paths. Originally none of the eight baseline investors bid new cash, while all eight informed investors bid their entire earmark. With dispersed thresholds, all sixteen made partial bids. With the regional reference all sixteen bid their entire earmark, yet the forecast difference reversed.

The timing of purchases explains how that can happen. In informed world 163001 the regional reference already unlocked 24.255 billion ticks of net foreign purchases in 2016 Q3, compared with zero under the original rule. The balance available to bid in Q4 then fell from 25.347 billion to 6.143 billion ticks. Regional capital deliveries rose from 394 to 5,821 lots in Q3 and fell from 5,713 to 1,815 in Q4. The original annual comparison sees only the endpoint change. These are simulated cash and projects, with no evidence of a corresponding threshold in Canada.

## Accuracy across the sample

**The entire apparent investment gain from dispersed thresholds depends on the issue that prompted this test.** Removing that one issue worsens the investment error for both forecasts. Including it, dispersed thresholds reduce mean absolute investment error but add a false decline call in both cases. The regional reference improves GDP errors and catches two additional investment declines, while worsening investment errors. Neither change offers a consistent improvement.

Errors below are mean absolute errors in percentage points against both endpoints in the first national accounts release for each target. Direction counts a decline versus no decline. There were six investment declines and no GDP declines, so the perfect GDP direction counts tell us nothing about recession detection.

| Rule | Case | Investment error, 15 issues | Investment error excluding 2015 Q4, 14 issues | Investment direction | GDP error, 15 issues | GDP direction |
|---|---|---:|---:|---:|---:|---:|
| Original | Baseline | 12.36 | 12.13 | 6/15 | 1.077 | 15/15 |
| Original | Informed | 14.77 | 12.06 | 7/15 | 1.065 | 15/15 |
| Spread | Baseline | 11.88 | 12.53 | 5/15 | 1.083 | 15/15 |
| Spread | Informed | 13.31 | 12.59 | 6/15 | 1.069 | 15/15 |
| Regional | Baseline | 17.61 | 15.40 | 8/15 | 1.013 | 15/15 |
| Regional | Informed | 15.10 | 15.89 | 8/15 | 0.982 | 15/15 |

All 912 paths finished across 19 issues. All 304 original-rule paths reproduced the archive exactly. The 4,560 forecast-quarter checks found no cash discrepancy and no new federal issue, a limitation of the model’s earlier fiscal path. Only 15 issues have eligible outcomes through 2019 Q3. No subsequent Canadian observations enter. The overlapping targets, eight worlds, single shock law and retrospective choice of the episode preclude treating this sensitivity as fresh validation.

## Starting levels and timing

The 2015 Q4 growth reversal applies to the two year-end quarters. Within each case and world the starting levels agree across rules. Summing regional deliveries over all four quarters of 2016 under the regional rule gives an average of 8,038 lots in the informed case and 6,200.625 in the baseline. The annual total and the endpoint comparison can point in opposite directions.

Elsewhere changing the rule changes the nowcast itself. The spread changes the starting GI level in at least one world for six of 15 issues and the regional rule for five. In particular, **both additional correct decline calls under the regional rule come from the denominator**. In the 2018 Q1 and Q2 issues, both rules put 7,117 public lots in each target quarter in every world. Regional eligibility raises the starting level in four and eight worlds respectively. That moves forecast growth from zero to −2.93% and −11.34% without changing the projected deliveries at either endpoint one year ahead.

## Reproduction

Use the fourteen ordered [training inputs](../fiscal/reproduction.md), the original [structural forecast archive](structural.md#reproduction), and the dated [outcome captures](accounts.md). Choose an unused output directory outside the repository. The diagnostic temporarily substitutes the fiscal model's reference to the external portfolio module within individual steps in separate worker processes. Do not run overlapping steps on different threads in one process.

```sh
umask 077
python3 -B -m unittest studies.fit.yearahead.test_bids -v
python3 -B -m studies.fit.yearahead.bids "$@" "$scratch/bids" --jobs 4 --worlds 8 \
  --bank "$scratch/bank-cache" --releases "$scratch/releases" \
  --cpi "$CANADA_CPI" --originals "$scratch/engine/paths.jsonl"
```

The report retains all issue means and the 15 first releases. To reproduce the omission column, average the absolute difference between `grid[issue]["means"]["GI"]` and `actual[issue]["GI"]` for every key of `actual` except `2015Q4`. Each line of `paths.jsonl` records a world, case and rule. Auction entries are ordered from the issue to the target, with rates in annual fractions, cash in nominal ticks and lots in federal then regional order.
