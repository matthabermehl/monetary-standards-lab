# Can industry investment decisions reproduce Canada’s downturn?

**The five-industry model misses the downturn.** Canadian real non-residential investment per worker fell 18.58% from 2014 to 2016. The new fiat simulations average a 3.56% increase with uniform shocks and a 3.38% increase with occasional downturns. The model captures part of the extraction cut. Every other industry group expands on average, while all four shrank over the two years in Canada. Inflation gets closer, but consumption and GDP grow much too quickly.

All four calibration searches failed the historical criteria. The results below diagnose the failures. They cannot establish a preferred monetary system.

## Locating the error

| Change in real investment, 2014–16 | Canada | Fiat, uniform | Fiat, downturn |
|---|---:|---:|---:|
| Direct oil and gas extraction | −49.10% | −20.53% | −21.16% |
| Construction | −20.26% | +5.25% | +5.24% |
| Manufacturing | −17.02% | +8.13% | +8.21% |
| Transportation and warehousing | −6.15% | +22.39% | +21.72% |
| All other industries combined | −6.89% | +10.13% | +10.10% |

These rows compare **industry totals** in real terms. The [Canadian series](history.md) use 2017 constant dollars. Construction here means investment undertaken by construction businesses. An oil or gas producer purchasing a building counts as a buyer in extraction.

The next table splits **national growth per worker** into contributions. For each group divide its annual investment by the national annual mean workforce, take the change, then divide by the national 2014 investment per worker. This assigns employment changes to the two groups in proportion to their own investment. The previous study showed the denominator separately.

| Contribution to growth per worker | Canada | Fiat, uniform | Fiat, downturn |
|---|---:|---:|---:|
| Extraction, percentage points | −11.30 | −4.02 | −4.15 |
| Remaining industries, percentage points | −7.28 | +7.58 | +7.52 |
| **Total change** | **−18.58%** | **+3.56%** | **+3.38%** |

Figures are rounded independently. In the uniform model, extraction accounts for 18.40% of 2014 investment against 22.69% in Canada. It underestimates both exposure and the severity of cuts. The larger error comes from the rest of the economy, which contributes almost 15 points more growth than observed.

To reconstruct the first contribution per world multiply `extraction_share_2014` in percent by `(1 + extraction_2014_16 / 100) × workers_2014 / workers_2016 − 1`. Use each world's figures before averaging. The employment ratio is 0.9865158912 for Canada and 0.9875402168 in the lagged runs. Subtract from `I_2014_16` for the remainder. Canada's total change using the model's one-quarter employment lag is −18.49%. Timing has little effect on the discrepancy.

## What the model gets right and wrong

The aggregate comparison reruns the [earlier investment model](../investment/README.md) with the same shorter training window and new draws as the industry model. This is a fresh calibration, so the numbers differ from the earlier report. All entries in the next table are percentage changes in annual investment per worker. The two-year change compares levels in each path before averaging.

| Investment per worker | 2015 | 2016 | 2014 to 2016 | 2017 | 2018 |
|---|---:|---:|---:|---:|---:|
| Canada | −9.65 | −9.88 | −18.58 | +1.64 | +2.16 |
| Aggregate fiat, uniform | −2.00 | +0.52 | −1.49 | +2.23 | +4.74 |
| Industry fiat, uniform | +1.48 | +2.05 | +3.56 | +2.46 | +4.23 |
| Aggregate fiat, downturn | −2.00 | +0.52 | −1.49 | +2.22 | +4.74 |
| Industry fiat, downturn | +1.50 | +1.85 | +3.38 | +2.30 | +4.23 |

With the industry model’s macro parameters held fixed, the aggregate model gives −1.22% under both laws. Both comparisons therefore point in the same direction. No primary industry fiat history showed declines in both years, out of 128 under each law. These are simulations of a known episode. Their dispersion cannot measure the probability of a Canadian recession.

The next table uses 19 quarterly changes from 2015 Q1 to 2019 Q3. Household consumption and real GDP growth are quarterly percentages without annualization. The gap is consumption growth less GDP growth, in percentage points. Inflation compares quarterly CPI with a year earlier. The last two columns show root mean square errors of the mean simulated path at the actual dates, in points.

| Mean | Consumption | GDP | Gap | Inflation | GDP error | Inflation error |
|---|---:|---:|---:|---:|---:|---:|
| Canada | 0.540 | 0.422 | 0.118 | 1.652 | — | — |
| Aggregate fiat, uniform | 0.911 | 0.837 | 0.074 | 1.749 | 0.854 | 0.450 |
| Industry fiat, uniform | 1.154 | 1.112 | 0.042 | 1.691 | 0.989 | 0.363 |
| Aggregate fiat, downturn | 0.909 | 0.837 | 0.073 | 1.749 | 0.854 | 0.450 |
| Industry fiat, downturn | 1.151 | 1.107 | 0.044 | 1.694 | 0.988 | 0.363 |

## Matched experiments

Each comparison holds the shock history fixed within a world. The final column is the mean within-world difference in two-year growth, in points, with its Monte Carlo standard error. Positive differences mean that the full model grew faster. The rows interact and cannot be added.

| Uniform fiat control | Control growth | Full model minus control |
|---|---:|---:|
| Aggregate model, separately refitted | −1.49% | +5.053 ± 0.185 |
| Aggregate model, industry fit parameters | −1.22% | +4.782 ± 0.184 |
| Replace supplier-specific signals with aggregate final sales | +6.14% | −2.583 ± 0.218 |
| Never postpone projects | +0.46% | +3.102 ± 0.185 |
| Remove project ceilings and the extraction lien discount | +3.83% | −0.274 ± 0.111 |
| Remove the oil response and lien discount | +12.07% | −8.513 ± 0.072 |
| Hold WTI fixed after 2014 Q2 | +11.62% | −8.064 ± 0.042 |
| Smooth hours and workers over four lagged quarters | +3.52% | +0.037 ± 0.084 |

The primary run transmits some of the price shock. Even with flat WTI it produces unusually strong growth. In the 2015–16 uniform fiat episode, firms resubmit 13,104 previously delayed lots and postpone only 308 new lots on average. Deliveries of returning projects can lift future plans because the planning rule places 95% weight on the previous investment share.

**Three follow-up experiments** were added after inspecting those queues. Each reproduces the full industry history through 2014 Q4. No parameters were refitted.

| Temporary change for projects in 2015–16 | Uniform fiat growth | Downturn fiat growth |
|---|---:|---:|
| Original industry model | +3.56% | +3.38% |
| Keep deferred projects waiting | +1.42% | +1.37% |
| Exclude resubmitted deliveries from the next plan | +1.78% | +1.67% |
| Suspend the project credit ceiling and lien discount | +4.47% | +4.27% |

The second intervention gives resubmissions priority within each buyer's deliveries. The last affected delivery occurs in 2016 Q4 and alters the 2017 Q1 plan. These interventions also change later credit demand, supplier sales and capacity. None recovers the contraction. Useful next evidence would distinguish projects cancelled permanently from those delayed, and identify domestic supplier exposure using observed transactions.

## How investment propagates

- **Plans.** The [industry engine](model.py) allocates the opening stock and investment by mean real investment shares over 1997–2013. Each buyer carries its own installed capital and previous investment. Its plan retains the common replacement, effective labour growth, capital gap and producer rate terms from the aggregate model, distributed using opening shares. Extraction alone receives the [lagged oil response](../investment/response.py). The estimated slope of 0.5574 uses 16 annual changes through 2013. The field `exposure` in the calibration is this full slope for extraction and the share-weighted 0.10185 for the aggregate rule. Neither rule counts oil twice in the investment plan.
- **Suppliers.** The [asset mapping](suppliers.md) assigns buildings and engineering to construction, equipment to manufacturing and remaining investment to other activity. We assign non-investment final sales by opening investment weights. The assumptions imply that 87% of opening construction sales come from investment orders. Transportation and extraction receive no direct capital orders under this mapping. The Canadian asset table identifies neither contractor identity nor import content. The 12 missing non-conventional building values receive a zero allocation consistent with rounding. The [integer allocation](allocation.py) preserves every delivered lot. Supplier receipts are internal production flows within one consolidated producer. They never create additional GDP or deposits.
- **Confidence.** After settlement each group observes its realized sales relative to potential. Update confidence with 65% of the prior signal and 35% of the change in the log sales ratio. For negative confidence, postpone a fraction `1 − exp(sensitivity × confidence)` of next quarter's planned lots. Sensitivity is the ratio of industry to national standard deviations of annual log investment changes through 2013. Its use as a quarterly response is an assumption. On nonnegative news, resubmit a quarter of the backlog, rounded up. Rejected or undelivered applications leave the queue. The supplier control feeds aggregate household and public sales into confidence and underwriting, while retaining physical deliveries.
- **Credit.** A bank reviews each application before the producer sets output. The ceiling in real lots is 1.5 times the opening national investment share times the smaller of two scale estimates. One uses the buyer's previous real sales relative to its opening sales share, weighted by its opening investment weight. The other divides its installed stock by the capital-to-output ratio. For extraction the latter also receives a haircut when the preceding four quarters' geometric mean WTI falls below the preceding year's. The same discounted collateral enters the consolidated loan decision. The factor 1.5 is a scenario choice. Project authorization carries no cash. Only [bank settlement](../growing/credit.py) creates or retires deposits.
- **Funding and delivery.** The [shared transition](../labour/model.py) produces, pays wages and allocates available output. Deliver approved investment up to funded production, and apportion any shortage by approved quantities. In the two-year uniform fiat episode, 122 of 128 histories had some project credit denied. The average denied share of requested lots was only 0.131%. All denials involved extraction collateral. The aggregate bank met every funding request in the main episode and no production shortage prevented delivery. Frequency of a binding project limit does not establish a system-wide credit crunch. A period with no applications has an undefined denial rate. A fall to zero investment is a 100% decline. Growth from a zero base is undefined. The report excludes undefined ratios from the affected statistic and shows its contributing count.

The [Bank of Canada’s discussion](https://www.bankofcanada.ca/2017/03/getting-down-business-investment-economic-outlook/) motivates testing demand expectations, project timing and replacement. The data do not identify these behavioural coefficients. The simulation has industry-specific investment decisions under a common production technology and balance sheet. It lacks independent corporate defaults, regional labour markets and supplier invoices between separately financed firms.

## Calibration and monetary parity

[Calibration](fit.py) uses 67 quarterly changes and 64 four-quarter inflation changes ending in 2013 Q4. We apply the narrower cutoff by reference period to revised inputs and dated outcome series. It cannot turn later releases into information available in 2013. The original through-2014-Q3 window is reported as a secondary check. Both the [measured labour path](../labour/README.md) and WTI signals are lagged. All of 2014 connects the fit to development. No observations from 2019 Q4 or later enter scoring.

The four searches share [bounds](../investment/fit.py) and the earlier [search design](../growing/fit.py). Each uses three starts, two weightings, profiles, 32 search and 32 recheck worlds. Only fiat is fitted. None of 1,419 candidate records passed both batches. The [calibration summary](calibration.json) retains the minimum equal-domain search loss in each failed search for diagnostics. The selected residual technology scale is zero at the boundary in every case. The aggregate and industry cases select quarterly efficiency drifts of 0.002 and 0.0025 respectively.

All four diagnostics pass five of eight tolerances on fresh training draws under both calendar definitions. Each misses the standard deviation of consumption growth, the standard deviation of output growth and mean inflation. For example, the uniform industry run gives 0.934, 1.124 and 2.291 against 0.463, 0.639 and 1.940 in the shorter window. The tolerances remain 0.20 points for absolute error and 0.10 points for Monte Carlo standard error. These calibration failures keep G01 open.

Every arm uses identical industry detail, suppliers, plans, labour, expectations feedback, credit review and shock paths. Monetary funding rules differ. The main fiat prior is +2% and the two fixed-base priors are −2% annually. The common-prior control gives all three +2% and leaves fiat unchanged. Bitcoin and its name-only twin matched throughout. Bitcoin investment per worker grew 0.98% in the uniform case and 0.75% under downturns. Canada supplies a historical fiat benchmark only. Its observed labour path may itself reflect the monetary regime.

## Reproduction

Use the reference Python environment. Follow the [earlier study](../investment/README.md#reproduce) to prepare `$scratch/data`, `$scratch/external`, `CANADA_WDS` and `CANADA_CPI`. Choose new destinations outside the checkout. The first loop retrieves only the specified slices. All later steps run offline.

```sh
for provider in history suppliers
do
  python3 -B -m "studies.fit.network.$provider" "$scratch/industry/$provider"
  python3 -B -m "studies.fit.network.$provider" "$scratch/industry/$provider" --offline
done
python3 -B -m unittest discover -s studies/fit/network -t . -v
python3 -B -m studies.fit.network.fit "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/candidates" --jobs 4 > "$scratch/calibration.json"
python3 -B -m studies.fit.network "$scratch/data" "$scratch/external" "$scratch/industry" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/paths.jsonl" --jobs 2 \
  --calibration "$scratch/calibration.json" > "$scratch/report.json"
```

Skip the fit and omit `--calibration` to replay the committed settings. Preserve the private captures and checksums. New revisions or serializations can change the fingerprints. The [report](report.json) contains matched differences, dated errors and summary statistics. `paired` subtracts the named control from the full industry run. The training checks use the first 67 transitions and the full 70 from the same tape. Study 1 uses worlds 71001–71032 and 71033–71064 for calibration, then 72001–72128 for fresh checks. Study 2 runs worlds 73001–73128 from 1997 Q1 to 2019 Q3. Failures suppress the affected comparison. All 11,520 arm histories completed across 30 cells. Repetition of the same worlds across conditions gives paired comparisons of one episode. See the [internal reviews](../../../docs/REVIEWS.md).

Adapted from Statistics Canada [Table 36-10-0096-01](https://doi.org/10.25318/3610009601-eng), retrieved December 30, 2026 UTC, and the Canadian labour, price and oil sources from the preceding studies. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
