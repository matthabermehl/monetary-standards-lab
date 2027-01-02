# Did a gap from futures pricing predict the next month’s ETF winner?

**The gap picked the better fund in 17 of 45 windows.** On the 13 dates when it disagreed with the direction of the actual rate change, it won four times at the first close and five at the third. The [earlier pricing study](../pulse/pricing.md) found useful information about future overnight borrowing costs. This test found little reason to trade stocks against bonds once those costs became known.

## What investors could know

Take one [Montréal Exchange COA](https://www.m-x.ca/en/markets/interest-rate-derivatives/coa) settlement on the last CORRA business day before each reference month. Subtract the implied rate (100 minus price) from the annualized compounded CORRA actually realized. Calculate that rate from the ratio of [Bank of Canada compounded index](https://www.bankofcanada.ca/rates/interest-rates/corra/methodology-calculating-corra/) levels on the first business days of consecutive months, subtract one and multiply by 365 divided by elapsed calendar days. The closing index is public on its own date. The test uses the historical archive and scheduled publication dates, without timestamped first copies.

For example, January 31, 2023’s settlement of 95.50 implied 4.50% for February. On March 1 the index gave 4.51257%, a +1.26 bp gap. From March 2 to March 30, XIU lost 1.81% and XSB gained 1.42%. The mark had zero reported volume. Even an actively traded futures price can reflect risk premia and repo conditions. Most daily fixings emerge during the month. This gap measures a cumulative forecast error, **not a surprise at a policy meeting**.

## Same dates, different signals

Use the [survey study’s allocation rule](policy.md) for each signal. Positive selects short bonds (XSB), negative selects Canadian equities (XIU) and zero splits equally. Change compares the realized compounded rate with the preceding month’s realization. Level subtracts a fixed 2% reference, always selecting bonds here. Enter at Toronto close one or three strictly after publication and exit 20 sessions later. Both use February 2023 through October 2026. November’s realization lacks a full delayed window by December 31.

Mean excess [CAD total returns](../pulse/returns.md) in basis points per window follow. Net subtracts 10 bp per side on half the portfolio sold and bought at entry and again on return to equal weights, a 20 bp approximation ignoring drift, taxes and payment delays. Matched compares gross returns with a fixed split using the rule’s average equity weight over the same sample.

| Signal | First hits | First gross vs equal | First net vs equal | First gross vs matched | Third hits | Third net vs equal |
|---|---:|---:|---:|---:|---:|---:|
| Pricing gap | 17 | −10.54 | −30.54 | +2.28 | 18 | −38.17 |
| Actual change | 22 | +16.81 | −3.19 | +13.31 | 21 | −12.40 |
| Level | 12 | −52.43 | −72.43 | 0.00 | 13 | −84.77 |

XIU averaged +132.80 bp and XSB +27.93 bp at the first entry. The gap chose equities only 17 times. Its small gross advantage after matching that exposure reversed at the third close (−2.33 bp). First-entry correlations with XIU minus XSB were −0.048 for the gap, −0.194 for change and −0.081 for level.

Keeping only positive origin volume left nine gaps and net results of −73.14 and −110.24 bp at the two delays. Keeping the earliest window and skipping entries before the last kept exit left 41 and gave −34.09 and −41.72 bp. Omitting each publication year in turn left first-entry net results between −49.93 and −11.97 bp. At 25 bp per side the full first-entry gap result fell to −60.54 bp. Small samples, shared market shocks and overlapping positions limit inference. These are retrospective event averages, with no claim of independent trials or a compounded portfolio return.

## Reproduce

Point GDP_PULSE to the private parent of the [pricing](../pulse/pricing.md) and [returns](../pulse/returns.md) captures. The replay verifies the saved report against raw exchange and Bank records, then rebuilds ETF wealth with issuer distribution and monthly NAV checks.

```sh
python -m studies.fit.direction.priced "$GDP_PULSE" > report.json
python -m unittest studies.fit.direction.test_priced
```
