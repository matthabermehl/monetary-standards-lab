# Did election timing help predict capital spending?

**No reliable improvement.** On 13 annual outcomes across six governments, adding days to fiscal close, scheduled elections and recent leadership changes raised mean absolute percentage error from **8.14% to 8.33%**. The small municipal gain did not extend to the provinces. Removing Ontario or Vancouver individually from scoring reverses the overall ranking. These are retrospective development results.

| Later reports | Reports / annual outcomes | Published | Financial | + days to close | + days and both political indicators |
|---|---:|---:|---:|---:|---:|
| All | 23 / 13 | 17.97% | 8.14% | 8.28% | 8.33% |
| Provinces | 14 / 8 | 14.87% | 5.64% | 5.92% | 6.01% |
| Cities | 9 / 5 | 22.93% | 12.13% | 12.06% | 12.04% |
| At least 90 days before close | 13 / 8 | 29.18% | 12.82% | 13.11% | 13.11% |

Starting with the days-to-close model, adding just the election indicator gave 8.35%, just turnover gave 8.26%, and moving the election window one year earlier gave 8.41%. Four reports covered three annual outcomes under new leadership, all in BC and Vancouver. Only Toronto's 2015 midyear report supplied a leadership change that could be compared with earlier reports at the same stage. Alberta's closing update and Toronto's September projection each had a single training observation. No provincial turnover contrast informed the fitted slope.

## Year-end concentration

On average, the final quarter accounted for **47.14%** of Toronto City Operations capital spending and **30.61%** of Vancouver's annual capital spending in 2013–18. Both exceeded 25% every year. These are annual totals less September bookings, including late entries and revisions. For [BC taxpayer-supported capital](https://www2.gov.bc.ca/assets/gov/british-columbians-our-governments/government-finances/quarterly-reports/2018-19-q2-report.pdf#page=28), the second half averaged 57.31% of realized spending against 54.28% of the budget scheduled for those months, higher in five of six years ending March 2014–19. Construction seasons, invoicing and accounting can all produce concentration. These comparisons cannot identify pressure to spend expiring funds.

**Could we have used the pattern before October?** Toronto's 2013–15 accounts available by December 2016 put the average final-quarter share at 47.03%. Allocating that fraction of the same financial annual forecast cut the two later fourth-quarter errors from C$222.35m on average under equal quarters to C$12.58m. Only two future quarters qualify. September bookings enter the outcome alone.

| Toronto issue | Equal quarters | Historical share | Actual, C$ m |
|---|---:|---:|---:|
| [5 Sep 2017](https://www.toronto.ca/legdocs/mmis/2017/ex/bgrd/backgroundfile-106556.pdf) | 220.28 | 414.44 | [823.72](https://www.toronto.ca/legdocs/mmis/2018/ex/bgrd/backgroundfile-116721.pdf) less [421.73](https://www.toronto.ca/legdocs/mmis/2017/ex/bgrd/backgroundfile-109281.pdf) ≈ 402.00 |
| [31 Jul 2018](https://www.toronto.ca/legdocs/mmis/2018/ex/bgrd/backgroundfile-118666.pdf) | 283.95 | 534.21 | [1,188.79](https://www.toronto.ca/legdocs/mmis/2019/ex/bgrd/backgroundfile-134851.pdf) less [641.86](https://www.toronto.ca/legdocs/mmis/2019/cc/bgrd/backgroundfile-122406.pdf) ≈ 546.93 |

## What the replay uses

- The archive covers Ontario gross infrastructure, Alberta's capital plan, BC taxpayer-supported capital, Toronto City Operations, Calgary all capital programs and Vancouver annual capital expenditures. Provincial years end in March, city years in December. Each target is the spender's own nominal account. The amounts overlap across governments and cannot be added.
- Of 76 annual forecasts and updates, 36 reports for 20 issuer-years had results available by 31 December 2016. Freeze all coefficients then. Exclude three reports dated at or after close, twelve outstanding at the freeze and two later Alberta budgets without comparable closed training reports. Compare the remaining forecasts at the same publication dates, all before close, against subsequent published results through September 2019. A report can already contain most of a year's activity. Dates are public availability bounds. Toronto's middle report covers May or June. Two Vancouver outcomes use rounded charts.
- Predict actual divided by plan using a separate intercept per spender and reporting stage. Pooled financial predictors are three times log plan and ten times booked share where reported. Missing bookings are constant within a stage. Add days remaining divided by 90, a regular election month within 0–12 calendar months, and a change in provincial governing party or mayor within the prior year. The placebo uses months 13–24 instead of both political terms. Use ridge regression with unit penalty on slopes only, fixed scales and no tuning. Weight each annual outcome equally across its reports in both fitting and scoring. Compare absolute errors divided by actual, averaged first within issuer-year then across them.
- Use the calendar known on each report date. Ontario's [May 2014 dissolution](https://www.ontario.ca/document/ontario-gazette-volume-147-issue-20-may-17-2014/proclamations) is absent from the May 1 forecast. The [switch to June](https://www.ola.org/en/legislative-business/bills/parliament-41/session-2/bill-45), [BC's regular date](https://www.leg.bc.ca/learn/discover-your-legislature/2001-introduction-of-fixed-election-dates-in-bc) and [2017 amendment](https://www.bclaws.gov.bc.ca/civix/document/id/hstats/hstats/307419174), and [Alberta's March–May window](https://www.elections.ab.ca/wp-content/uploads/Guide-for-Candidate-on-Election-Act.pdf) supply the provincial rules. Use March for Alberta. Municipal calendars follow [Ontario](https://www.ontario.ca/laws/statute/96m32), [BC](https://news.gov.bc.ca/releases/2014CSCD0008-000215) and [Alberta](https://education.alberta.ca/media/159538/elections-info-package-with-forms.pdf). Turnover starts upon taking office, including [BC in July 2017](https://news.gov.bc.ca/releases/2017PREM0061-001322) and [Vancouver in November 2018](https://council.vancouver.ca/20181105/documents/inau20181105min.pdf). The calendar covers only these archived observations.

## Offline replay

From the repository root with NumPy available, supply a local capital register and a fresh external output directory.

```sh
python3 -B -m unittest studies.fit.disclosure.test_politics
python3 -B -m studies.fit.disclosure.politics "$CAPITAL_CSV" "$OUTPUT"
```

The source register stays outside the repository. CSV columns are `issuer,stage,issue,end,plan,booked,released,actual,months,authority,scheduled` in any order, with ISO dates and nominal C$ millions. Use one row per issuer, stage and fiscal end. `issue` is the forecast availability date and `released` the result availability date. `months` counts elapsed reporting months, `authority` is the annual budget and `scheduled` its year-to-date allocation. Unreported fields stay blank. Use issuer codes ON, AB, BC, Toronto, Calgary and Vancouver. Keep Toronto stages `March`, `May-June`, `September` separate. Output files contain all paired calls, grouped errors, closing shares and Toronto quarter forecasts. Synthetic tests alone do not reproduce the empirical tables.
