# Did changes in company outlooks improve sales forecasts?

**Whether any warning was new depends on how we read one Aecon report.** Aecon needed fresh mine installation orders for the second half of 2017. It expected full-year revenue to be flat or modestly lower and adjusted EBITDA to improve. In the main comparison, treating that warning as new helped. Most of the gain across companies came from assuming a rebound when an earlier warning disappeared.

## What changed in the reports?

* **A specific hole in the schedule.** [Aecon, March 2016, sheet 44](https://www.aecon.com/docs/default-source/investor-briefcase/financial-reports/2015/annual-report.pdf#page=44) expected existing work to sustain mining and reported a new nuclear award. [March 2017, sheet 48](https://www.aecon.com/docs/default-source/investor-briefcase/financial-reports/2016/annual-report.pdf#page=48) identified the installation gap. Cutting last July–December sales by 10% took the forecast from C$1,683.2m to C$1,514.9m. [Actual sales were C$1,444.7m](https://www.aecon.com/docs/default-source/investor-briefcase/financial-reports/2017/annual-report.pdf#page=19). This does not attribute the whole decline to mining.
* **Cancelled procurement with growing sales.** Calian went from [potential defence orders](https://www.annualreports.com/HostedData/AnnualReportArchive/c/TSX_CGY_2013.pdf#page=24) alongside service cuts to [delays and cancellations](https://www.annualreports.com/HostedData/AnnualReportArchive/c/TSX_CGY_2014.pdf#page=29). Its warning [persisted](https://www.annualreports.com/HostedData/AnnualReportArchive/c/TSX_CGY_2015.pdf#page=30) amid diversification. [April–September sales](https://www.annualreports.com/HostedData/AnnualReportArchive/c/TSX_CGY_2016.pdf#page=22) grew 15.7% in 2015 and 13.4% in 2016. New details can leave a binary flag unchanged.
* **Different signals from resource customers.** [AKITA](https://www.annualreports.com/HostedData/AnnualReportArchive/a/TSX_AKT_2014.pdf#page=29) reported winter program cancellations. [Shawcor](https://www.annualreports.com/HostedData/AnnualReportArchive/s/TSX_SCL_2015.pdf#page=25) described fewer new commitments and expected a material revenue decline. [North American](https://www.annualreports.com/HostedData/AnnualReportArchive/n/TSX_NOA_2015.pdf#page=22) expected deferrals through 2016. [A year later](https://www.annualreports.com/HostedData/AnnualReportArchive/n/TSX_NOA_2016.pdf#page=23) it described more secured work and unusually early summer tenders. Bids alone imply no sale.

## Same issuer, same cutoff, same future six months

The [source table and replay](company.py) cover 23 annual reports and every adjacent forecast pair in these five selected runs, fiscal targets 2014–18. The source table gives original links, PDF sheets, document dates, observations and quarterly amounts in nominal C$ millions. Fiscal H2 starts July 1 except at Calian, where it starts April 1. Freeze both forecasts the day before H2 using only the preceding annual reports. Ignore intervening quarterly updates. Each outlook predates cutoff by 111–137 days. The report dates are proxies for availability. Filing timestamps remain unverified. For Calian use December's dated discussion, after November's results. Take both outcome quarters from the next annual report, preserving earlier figures as originally used even if later comparatives differ.

Carry the last H2 sales level forward. Code a warning when management identifies a customer spending cut, cancelled or delayed work, expected activity decline or explicit need for replacement orders in a business line. Include cuts alongside offsets. Exclude general uncertainty, low margins and a falling backlog alone. These retrospective judgments on the cited outlook passages lack blinded coding and independent validation. The **warning** rule cuts the forecast 10% whenever flagged. The **change** rule cuts 10% on onset and adds 10% on disappearance. Otherwise it carries sales forward. A missing prior report excludes that change comparison. Disappearance means the criterion ceased to apply in the sampled passage. It cannot establish a formal withdrawal or a recovery.

Mean absolute error in year-over-year sales growth, percentage points. Each call has equal weight. Wins, losses and ties compare absolute error on the same calls.

| Additional information | Calls | Financial only | With commentary | Wins / losses / ties |
|---|---:|---:|---:|---:|
| Current warning | 18 | 29.69 | 28.09 | 8 / 5 / 5 |
| Current warning, prior text available | 13 | 32.04 | 31.58 | 4 / 4 / 5 |
| Change in warning | 13 | 32.04 | 29.73 | 4 / 1 / 8 |
| Onset only, no assumed rebound | 13 | 32.04 | 31.27 | 1 / 0 / 12 |
| Change through 2016 | 8 | 20.73 | 21.98 | 0 / 1 / 7 |
| Change from 2017 | 5 | 50.14 | 42.14 | 4 / 0 / 1 |
| Change, at least 120 days for publication | 5 | 27.44 | 27.44 | 1 / 1 / 3 |

**What survives the controls?** Cutting all 18 forecasts by 10% raises error to 30.45. Extrapolating the last H2 growth rate gives 33.17, falling to 31.19 with warnings. Dropping any one issuer leaves a small warning gain, but dropping AKITA and North American together reverses it, 14.46 to 15.48. With five firms concentrated around one resource cycle, this composition matters. Reassigning the exact same adjustments among firms sharing a cutoff leaves 1 of 12 arrangements as good for current warnings and 8 of 24 for changes, including the observed allocations. These are descriptive checks. The firms need not be interchangeable.

**Does text add to the order schedule?** Eight calls at Aecon, Calian and Shawcor have consecutive schedules. Multiply last H2 sales by the latest amount due in 12 months divided by the amount due in 12 months one report earlier. This proxy covers more months than the target. Error rises from 16.96 flat to 19.30 using the schedule and to 20.25 adding changes in warnings. All three adjustments are at Aecon, with one win and two losses. For 2017 the [scheduled amount](https://www.aecon.com/docs/default-source/investor-briefcase/financial-reports/2016/annual-report.pdf#page=28) already fell from C$1,975m to C$1,304m. The extra cut made an already excessive forecast decline larger. Aecon includes some joint venture work outside consolidated revenue. The schedules proxy workloads, with no guarantee of payment.

**One judgment reverses the schedule result.** [Aecon’s 2015 report, sheet 44](https://www.aecon.com/docs/default-source/investor-briefcase/financial-reports/2015/annual-report.pdf#page=44) described reduced spending and an oil slowdown. The main reading treats this as uncertainty because management expected enough mining work and offsets in energy. Count the cuts as a warning instead and both 2016 and 2017 become repeats. No new warning remains anywhere. The change rule still scores 29.73 points across 13 calls because a loss and a win cancel out. Against the schedule, adding commentary now lowers error from 19.30 to 17.86. Only the Aecon 2018 forecast moves. Neither reading establishes a reliable advantage.

The 10% step illustrates a rule, with 5% and 20% alternatives in the output. Neither the step nor the coding was fixed before reviewing the history. These listed issuers serve public and private customers across markets. Acquisitions, currency changes and project mix enter their results. No national investment, GDP or private-company population estimate follows.

From the project root, choose an output folder outside the checkout.

```sh
python3 -B -m studies.fit.disclosure.company "$OUTPUT"
python3 -B -m unittest studies.fit.disclosure.test_company
```

The command writes `reports.csv`, `forecasts.csv`, `scores.csv` and `reassign.csv`. The tables contain derived facts and short paraphrases. Original reports remain with their publishers.
