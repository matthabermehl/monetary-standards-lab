# What was likely to get built?

BC's [February 2016 capital budget](https://www.bcbudget.gov.bc.ca/2016/bfp/2016_Budget_and_Fiscal_Plan.pdf#page=36)
put transport spending at C$1,018 million. The provisional closing level was
C$945 million. Earlier February estimates suggested C$914.10 million after
correction. Six months of bookings plus the preceding year's second half
suggested C$887 million. Starting at their mean and applying the
[listed projects' change](https://www.bcbudget.gov.bc.ca/2016/bfp/2016_Budget_and_Fiscal_Plan.pdf#page=42)
of −C$50.21 million gave **C$850.34 million**. The
[following fiscal review](https://www2.gov.bc.ca/assets/gov/british-columbians-our-governments/government-finances/financial-economic-review/financial-economic-review-2017.pdf#page=34)
reported C$864 million.

This experiment asks whether the discrepancy between local plans and likely
delivery helps forecast Canadian government fixed investment and GDP. The
local estimates concern nominal spending in different accounts and calendar
windows. They provide no national spending total or direct forecast of annual
real growth.

## The information at each quarter-end

[The adapter](delivery.py) accepts one account and reporting stage at a time.
Use nominal C$ millions throughout. Record each annual projection as a
`Report` with its public availability date and year-end. Keep actuals separately,
keyed by year-end with a release date and amount. Require a strictly pre-close
report for the current forecast and every historical pair. Only closes released
by the report's date can train a correction. Project and program coverage must
be determined from the opening edition, including projects that disappear later.

* **BC, February.** For the fiscal year beginning in April, first estimate the
  March closing level. Multiply the budget's provisional close by the mean
  realization ratio on earlier February estimates starting with 2012. Average it
  with the latest first-half bookings plus the previous year's final six months.
  Add the full change in listed project costs once. The February list measures
  calendar-year changes, an approximation to the fiscal period.
* **BC, November.** Replace February's estimate with the average of three
  views. Correct the current annual projection with prior November ratios
  starting with 2011. Carry the previous second half forward from the first
  six months already booked. Add the updated project change to the last
  closed level for the third view. Use September 30 as the conservative
  availability bound for annual fiscal reviews. An example is the
  [November 2018 report, p. 28](https://www2.gov.bc.ca/assets/gov/british-columbians-our-governments/government-finances/quarterly-reports/2018-19-q2-report.pdf#page=28).
* **Toronto.** Multiply the citywide annual projection in the September
  report by the mean of earlier actual-to-projection ratios. Use committee
  or council availability bounds. Exclude the 2011–13 projections first
  documented after year-end, even from later histories. For example the
  [2016 projection](https://www.toronto.ca/legdocs/mmis/2016/ex/bgrd/backgroundfile-98505.pdf#page=2)
  used 2010, 2014 and 2015. Use the total alone.
* **Halifax.** Use only the reported capital portfolio with annual projections.
  For June and December separately, add to bookings the outstanding orders
  times the earlier mean of (annual spend − bookings) / outstanding orders,
  limiting the mean to [0, 1]. The [February 2019 statement, p. 156](https://www.halifax.ca/media/64643#page=156)
  showed C$119.64 million booked and C$88.90 million committed. The prior
  fraction of 49.0% gave C$163.17 million. New orders, cancellations and
  changing membership also enter this ratio. The first eligible observations
  have only one historical pair.

For BC, take scheduled accumulation less the preceding increase on the same
opening list, holding unlisted activity constant. Hospitals use remaining cost
spread across scheduled months, adjusted by earlier realized progress relative
to schedule separately for ongoing and final years. A project awaiting its
start gets earlier mean preparatory spending. Bound the result by zero and the
remaining balance. Transport averages scheduled work with prior progress
bounded by the same limits. Drop transport from the fiscal year starting in
April 2018 because [the authority's coverage changed](https://www.bcbudget.gov.bc.ca/2018/bfp/2018_Budget_and_Fiscal_Plan.pdf#page=44).
The [February 2019 budget, pp. 44, 47–48 and 53](https://www.bcbudget.gov.bc.ca/2019/pdf/2019_budget_and_fiscal_plan.pdf#page=47)
places main work on St. Paul's and Royal Columbian Phase 2 in 2020. Treat
them as preparatory in 2019. Cost accumulation can include revisions.

Convert each result to a `Call` with issuer, account, release date, year-end,
published plan and corrected level. Pass those records to `replay`. The latest
issuer release replaces its previous set. Retain each release through its
target close or 230 days from publication, whichever comes first. This lets
a February budget reach September. Toronto's fourth-quarter figure is a
closing estimate, even when sampled on December 31. No following-year
expenditure is inferred from it.

`public_delivery` is 100 × (corrected / published − 1), averaged first across
the issuer's accounts and then across current issuers. A negative value
signals a shortfall. `public_delivery_n` counts issuers. A missing issue is
an empty mapping. All 19 issues have one to three issuers. Composition changes
can move the index. No municipal subcategories, provincial survey dollars or
other overlapping amounts are added.

## Local checks

These errors are sums of absolute misses divided by summed actuals on identical
calls issued from 2015 and resolved by September 30, 2019. Each release is
scored once, regardless of how many quarter-ends use it.

| Account and statement | Calls | Published | Corrected |
|---|---:|---:|---:|
| BC health, February | 4 | 12.87% | 7.94% |
| BC health, November | 4 | 29.37% | 4.05% |
| BC transport, February | 3 | 37.07% | 1.63% |
| BC transport, November | 3 | 20.31% | 5.38% |
| Toronto, September | 4 | 12.89% | 3.04% |
| Halifax, June | 2 | 25.14% | 3.51% |
| Halifax, December | 2 | 16.91% | 6.84% |

The 2019 BC health opening remains ungraded. Some corrections hurt.
In February 2015 the health estimate moved from C$983 million to C$1,041.53
million against C$923 million spent. The same fiscal years recur at different
stages, and earlier investigations informed the methods. Only the separate
year-ahead comparison tests incremental forecasting value.

## Verify the published input

[The summary](delivery-summary.json) contains one derived percentage per
dated account, primary report links, and each quarter's contributing keys.
Run these checks from the repository root.

```sh
python3 -B -m unittest studies.fit.yearahead.test_delivery
python3 -B -c 'from studies.fit.yearahead.delivery import load; print(load())'
```

The loader rebuilds all 19 quarter-ends from the dated calls and checks them
against the recorded contributors, percentages and issuer counts. For example,
2015 Q1 takes the mean of +5.954603% for health and −10.979830% for
transport, giving −2.512613% for BC, the sole issuer. Each later issue includes
only the latest active report per issuer. The two BC accounts together receive
the same weight as Toronto when both issuers are present.

To audit individual percentages, open the linked report pages, record the
annual projection in the same unit as the account, and reconstruct its
corrected value using the rules above. For historical ratios, pair reports
from the same stage with the first documented closing expenditure available
by the current issue. Keep BC health facilities separate from technology
projects. Combine the financing authority with BC Transit for transport.
Count all cost increases on the current list with a comparable prior entry,
taking the prior increase as zero for a new entry. Subtract that total from
the sum of scheduled amounts on the same list. Never filter that list by
subsequent survival.

For scheduled hospital work use months from the later of the balance date's
next month and the announced construction start through December of the last
component's completion year. Allocate remaining cost in proportion to the
months inside the next year, assigning overdue balances to that year. Use July
for a year-only start and February, April, July, October and November for
early, spring, summer, fall and late. For an unknown start, assume activity
from the first month if cost has accrued, otherwise July. Use the ratio of
summed earlier observed progress to summed scheduled amounts in the same
stage and book, pooling active stages if the denominator vanishes and using
one if still unavailable. Without a prior preparatory case use zero for that
stage. For transport use the stated completion month when available and
average the dated allocation with the capped previous increase. Finally
divide the corrected account by its published projection, subtract one and
multiply by 100. Keep unrounded inputs through the issuer averages.

The repository excludes raw archives, transcriptions, notice histories and
project matching files. The links identify the main statements. Independent
reconstruction of all underlying account corrections and local errors requires
recollecting the supporting reports and project histories. The offline check
starts from the supplied percentages.
