# Population decline, bank losses and production

**At 1.6 births per woman, output in the last quarter was nearly identical under the two monetary systems. At 0.8, the fixed-base economy finished ahead in all 32 histories. Fiat produced more over the full century in 31 of those same histories.** These are synthetic development results. The reversal illustrates why a final observation cannot establish which economy served its population better.

[Methods and limitations](METHOD.md) · [All 40 comparisons](comparisons.csv) · [Demography](population.md) · [Birth response](feedback.md) · [Household loans](mortgage.md)

## What changes when workers become scarce?

The table holds migration at zero, longevity stable, and annual labour-efficiency trend growth at 1%. Values are means over 32 paired histories, with opening population and production each indexed to 100. The last quarter is Q400. The cumulative columns sum all 400 quarters and divide by the amount produced if the opening pace had persisted. They use no discounting. Cumulative output is an additional diagnostic chosen after inspecting final output.

| Births per woman | Final population | Final fiat output | Final Bitcoin output | Cumulative fiat | Cumulative Bitcoin | Histories with higher final Bitcoin output |
|---:|---:|---:|---:|---:|---:|---:|
| 0.8 | 14.01 | 33.79 | 35.38 | 91.98 | 90.35 | 32 |
| 1.2 | 29.29 | 80.58 | 81.71 | 114.67 | 111.85 | 22 |
| 1.6 | 53.27 | 151.16 | 151.15 | 141.29 | 137.32 | 16 |
| 2.1 | 100.00 | 273.48 | 272.08 | 178.41 | 172.52 | 13 |
| 2.5 | 155.00 | 404.28 | 399.60 | 212.64 | 205.56 | 7 |
| 3.0 | 252.30 | 615.70 | 605.29 | 262.58 | 254.15 | 1 |

At 1.6, the final workforce was 52.00% of opening. Allowing migration sufficient to replace missing workers raised the final output indices to 275.25 under fiat and 274.01 under Bitcoin. The rule supplies workers with no measured migration cost. Those gains depend on this strong assumption.

In the 1.6 case the mean Bitcoin-minus-fiat gap in **per-person** output was −0.02 index points, with simulation standard error 1.55. Against replacement fertility (2.1), the change in this paired gap was +1.38 points (standard error 1.33). Under the income shock the corresponding change was −1.73 points (0.66). The assumed credit and income environment changes the comparison. At 1.6, average annualized inflation over the entire path was +0.41% under fiat and −0.28% under Bitcoin. The fiat model misses its 2% target. Neither price path validates a Canadian counterfactual.

At 0.8 the fixed-base economy produced 4.69% more than fiat in the final quarter on average, but less earlier on. At year 25 the production indices were 126.64 for fiat and 119.25 for Bitcoin. By year 75 they were 63.28 and 65.28. Both lost most of their workers. The share of cumulative pension promises missed was 28.58% for fiat and 29.29% for Bitcoin. In both systems six of the 32 histories recorded at least 12 consecutive quarters below 90% essential coverage. This is a poor basis for a national survival claim.

## How the credit and population channels interact

At 1.6 births per woman, shifting three quarters of the lower group's normal pay share to higher earners for eight quarters produced roughly one mortgage default per history in both arms. The bank wrote down its asset and lost equity. With the 10% capital target, average quarters of rationed business credit rose from 15.5 to 238.3 in fiat and from 10.6 to 185.6 in Bitcoin. The lending minimum and the distribution target coincide. Distributing earnings can keep the constraint binding long after the initial loss. Removing the investment covenant raised final output under stress from 146.18 to 151.85 in fiat and from 145.89 to 151.50 in Bitcoin. The mortgage-free comparison has no corresponding sale or housing benefit.

The larger 12.5% retention target offered another way to restore lending room. One bank in each arm lost its equity in history 53012 at Q88 with fertility 1.6, and at Q84 with 2.1. **We withhold the buffered 100-year comparison.** Comparing only the surviving banks would change the sample.

For the 1.6 stress case, the average share of essentials missed was 0.421% under fiat and 0.418% under Bitcoin. Bitcoin missed more in 26 of the 32 histories. A large difference in the other direction in history 53012 moved the mean. The median paired difference was +0.021 percentage points, the mean −0.003 points and its simulation standard error 0.018 points.

In the stress variant with responsive births, the previous year's fraction of low-income family essentials missed proportionally reduces births. This is a deliberately strong hypothetical relationship. Compared with the same shock and fixed fertility of 1.6, final population fell from 53.27 to 51.76 under fiat and 51.72 under Bitcoin. Total output fell in all histories. Mean output per person rose because population fell faster. Unpaid pension shares rose from 2.41% to 3.07% and from 2.41% to 3.08%, respectively. Smaller cohorts eventually support the same older generations.

## Additional checks chosen after seeing the grid

The [ten follow-ups](followup.py) use the same histories. Two turn on the birth response without the income shock. This separates the response to ordinary unmet needs from the change under stress. At 1.6 the additional population change attributable to the interaction in this model was −1.36 index points for fiat and −1.43 for Bitcoin. The interaction equals the change from enabling the response under stress less the change from enabling it without stress.

Eight checks revisit the extreme 0.8 condition. Bitcoin finished with higher output in all 32 histories with common starting beliefs, a fixed mortgage quote, no new mortgage, a larger retention target or the specified pay shock. It led in 31 histories without the investment covenant and 21 with positive net migration. With zero productivity trend, a Bitcoin bank and its conventional twin ended with negative equity in one history. No full comparison is available there. These checks reuse a selected extreme case. They are neither out-of-sample replications nor evidence of a general monetary advantage.

## Coverage and reproducibility

The original 40 settings produced 3,840 paths including the label twin. Of 1,280 fiat paths, 48 stopped before production could be funded, 24 had unsettled coupons and 15 ended with negative equity. Corresponding counts for Bitcoin were 45, 30 and 9. All fixed-base twin paths matched Bitcoin. Thirty settings support a complete century comparison. The 960 additional paths cover ten post hoc controls. The effective number of matched shock histories remains 32.

Use the repository's Python environment with the reference draw dependencies. Start from the repository root. A new output directory is required for each command that writes files.

```sh
python3 -B -m unittest discover -s studies/linked -t . -v
base=$(mktemp -d)
python3 -B -m studies.linked "$base/run"
python3 -B -m studies.linked.report "$base/run" "$base/tables"
python3 -B -m studies.linked.followup "$base/run" "$base/checks"
diff studies/linked/comparisons.csv "$base/tables/comparisons.csv"
```

The main run used Python 3.12.16 at `ee108f9`. The reducer checks the input digests, reconstructs the metrics from raw quarterly records and refuses missing paths or trace rows. The compact CSV uses F for fiat and B for Bitcoin. Blank endpoints reflect incomplete pairs. Interaction columns are defined only for 1.6 versus 2.1. The threshold columns count observed events, including before an early stop. The private run directory also contains the ordered design, world summaries and compressed traces. Annual means for each arm stop when its first unavailable year is reached. An unpaired line cannot supply a contrast. Small floating-point or line-ending differences across systems may require comparing parsed numbers and exact stop flags.
