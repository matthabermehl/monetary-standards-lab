# Did unexpected GDP growth predict Canadian equity returns?

**Neither comparison establishes a trading advantage.** Over 20 sessions starting at the third close after publication, the monthly surprise rule beat reported growth by 18.6 basis points per event after assumed costs. Both chose the better asset 29 times in 53 attempts. The quarterly difference was 0.45 bp with four fewer correct choices. Both rules based on surprises trailed a frictionless allocation with the same average equity exposure.

Hit counts compare gross returns. Thirteen of the 53 monthly gaps were smaller than half the advance’s 0.1-point reporting increment. The direction of a small discrepancy can depend on rounding.

## What counted as news?

- **Monthly.** Subtract Statistics Canada's preceding numeric advance from the first monthly real industry GDP growth rate, using both levels from the new release. For example, [January 29, 2021](https://www150.statcan.gc.ca/n1/daily-quotidien/210129/dq210129a-eng.htm) projected +0.3% for December. [First-release levels](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610049101) implied +0.097% in March. Growth was positive but fell short. Include the manually recovered May 2022 estimate. Omit 15 qualitative estimates, one corrected preview and one unresolved preview, as described in the [advance archive](../pulse/advance.md). This selects against quiet months. Two more releases lacked complete return windows, leaving March 2, 2021 through October 30, 2026.
- **Quarterly.** Subtract the [two-month bridge](../pulse/nowcast.md) from the [first expenditure GDP growth rate](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101), quarter over quarter without annualization. Carry the second month's industry GDP level into month three and compare quarterly averages from that vintage. Industry and expenditure measures differ in valuation and scope. Three of 47 releases fell outside complete windows, leaving December 1, 2015 through August 28, 2026.

Both benchmarks are proxies for expectations. Neither measures consensus or incorporates all information available just before publication. An advance rounded to a tenth can differ from the level-based outcome through rounding alone. A positive difference selects XIU, otherwise XSB. The comparator applies exactly that rule to first growth alone. Only 16 monthly and 14 quarterly decisions differed. The two samples share news and dates and should stay separate.

## Returns around the release

Each column reports the mean surprise rule return minus the growth rule return in CAD basis points on identical dates. The first two columns use the eventual signal in hindsight. They cover 20 sessions ending the day before publication and the next close-to-close change, respectively. Neither represents an executable forecast or isolates the effect of GDP. The final columns measure 20 sessions beginning at the first or third common trading close strictly after publication.

| Release | Prior, gross | Release day, gross | First, net | Third, net | Third, descriptive 95% range |
|---|---:|---:|---:|---:|---:|
| Monthly | −65.9 | −3.4 | +22.9 | +18.6 | −5.1 to +36.4 |
| Quarterly | −12.1 | −0.6 | +14.1 | +0.45 | −39.6 to +45.2 |

Treat each event as an isolated switch from short bonds and back. Each sale and purchase costs 10 bp of value, so an equity gross wealth factor is multiplied by ((1−0.001)/(1+0.001))². Staying in XSB incurs no cost. [Total returns](../pulse/returns.md) reinvest cash distributions at ex-date close and ignore taxes, payment lag and fractional-unit constraints. Costs are scenarios. No cumulative portfolio is implied.

- Monthly surprises chose equity 32 times versus 40 for growth. At 0 and 25 bp per side the advantage was +12.6 and +27.5 bp. Quarterly surprises chose equity 27 times versus 35 and the differences were −6.8 and +11.3 bp. Higher costs favour fewer switches.
- Against a frictionless blend weighted by each surprise rule's own retrospective equity frequency, net results were −19.5 and −24.3 bp. Charging the same event costs to that blend gives +4.8 and +0.2 bp. These controls use hindsight.
- Nine monthly pairs overlapped. Keeping the earliest trade and skipping entries before the last retained exit left 44 events and +7.6 bp. Quarterly trades never overlapped. Omitting each release year in turn gave +12.5 to +26.8 bp monthly and −15.9 to +11.9 quarterly. The ranges in the table resample whole release years with replacement 5,000 times, seed 26, weighting each event equally. Six monthly and twelve quarterly year groups give limited precision. Adjacent years may share risks. The earlier entry is a sensitivity check.
- Both rules chose equities on May 31, 2022 and February 28, 2020. They missed by 7.68 and 20.40 percentage points respectively against short bonds before costs. Such shared losses cancel in paired comparisons.

## Replay

The sign, windows, costs and comparisons were recorded privately before matching these signals to returns. Earlier research had already examined the market history. This retrospective check has no fresh holdout. From the repository root, point GDP_PULSE to the archived advance, nowcast and returns directories' common parent and dest to a private output root.

```sh
mkdir -p "$dest/growth"
python3 -B -m studies.fit.direction.growth "$GDP_PULSE" > "$dest/growth/report.json"
python3 -B -m unittest studies.fit.direction.test_growth
```

The report preserves input hashes, excluded dates outside the trading window, all scored event dates and decimal returns, gross directional misses and paired differences in basis points.
