# When did hospital schedules help?

For listed British Columbia facilities, adding construction dates reduced the average absolute error in next fiscal year's reported cost increase from **C$28.70 million to C$18.23 million**. For the broader health capital account, the same adjustment increased error from **108.71 to 182.87**. The latest start estimates did slightly worse per facility than keeping the first ones.

This is an exploratory replay on previously studied projects. The fiscal target here begins **after** each budget. Both endpoints come from later reviews. No model was fitted on the outcome years. The sample and the rules were chosen with prior historical knowledge.

## What disappeared?

We sampled two snapshots a year, a budget with December balances and a summer review with March balances. Across the 18 editions from 2011 through 2019 we tracked 25 distinct facilities or separately listed phases. This sample excludes, for example, the [September 2017 update](https://www.bcbudget.gov.bc.ca/2017_sept_update/bfp/2017_sept_update_budget_and_fiscal_plan.pdf#page=40). Between adjacent sampled reports there were 17 entries, seven exits and 193 comparisons with both records. Completion years moved back 14 times, eleven by one year and three by two. Total estimated cost rose eight times and fell eleven times. Changes can include scope and phase revisions. Three departing projects still showed positive balances at their last appearance.

We also read the health investment highlights in each 2012–19 budget, covering 100 project listings. In 2012–18, 24 listings had a dated prospective procurement, construction, opening or completion milestone in that section. **Five lost all such dates in the next year's narrative while staying in the financial table.** For Surrey, Royal Inland clinical services, North Island and Segal, the previously highlighted deadline had already passed. Silence alone tells us little about delivery.

The exception deserves follow-up. The [2018 budget, p. 47 of the PDF](https://www.bcbudget.gov.bc.ca/2018/bfp/2018_Budget_and_Fiscal_Plan.pdf#page=47) projected completion of Children's and Women's phase 3 in late 2019. The [2019 highlights, pp. 47–48](https://www.bcbudget.gov.bc.ca/2019/pdf/2019_budget_and_fiscal_plan.pdf#page=47) omitted it. The [financial table, p. 53](https://www.bcbudget.gov.bc.ca/2019/pdf/2019_budget_and_fiscal_plan.pdf#page=53) moved project completion to 2020 with C$89 million left. An omission cannot establish cancellation, concealment or its cause.

A separate, selectively collected register of 68 dated notices supplied starts. Only 39 of 83 opening rows had a new item since the previous budget. Latest evidence comprised 27 reported starts including one year-only report, 20 ceremonies, eight reports of work already underway, 22 expected starts, three award proxies and three unknowns. An old start report can remain useful. No new item means none in this register.

## Identical cutoffs, different information

Freeze **all** 83 facility listings across the seven February 2012–18 budgets. For each, subtract cumulative March 31 cost in that year's review from cumulative March 31 cost in the next review. This measures April–March changes in reported cost, including revisions and equipment. Physical completion and contractor receipts are separate outcomes. Ten rows lack an endpoint. They retain predictions and blank observations. The 73 matched rows cover 18 of the 21 opening projects.

Mean absolute error in nominal C$ millions. Each portfolio score sums predictions and observations within a year before taking absolute errors. Both missing-cost scenarios use every opening prediction. Neither is a bound on revisions.

| Scope | Repeat | Capped | Finish only | Budget starts | First starts | Latest starts |
|---|---:|---:|---:|---:|---:|---:|
| Matched facility years | 31.04 | 28.70 | 24.96 | 22.98 | 18.16 | 18.23 |
| Matched annual total | 114.00 | 101.57 | 159.39 | 119.90 | 96.74 | 82.37 |
| All, missing changes set to zero | 118.57 | 90.14 | 174.82 | 135.33 | 93.52 | 79.16 |
| All, missing changes set to opening balance | 101.43 | 102.14 | 154.25 | 114.76 | 97.81 | 83.44 |
| Provincial health capital | 146.57 | 108.71 | 273.68 | 234.19 | 197.24 | 182.87 |

* **Financial only.** Repeat the change between the previous and current budget's December balances, zero on first listing. Capped limits that forecast to zero through the remaining estimate.
* **Schedules.** Spread the December balance left evenly from January through December of the latest component completion year, using the current calendar year for overdue balances. Count only the months in the April–March target. Finish only starts in January. Budget starts delay allocation until the start in that year's highlights, where available. First and latest use the earliest usable or latest notice available by budget day. Unknown timing leaves January unchanged. Use publication dates even for retrospective announcements. A later phase can replace an earlier start. Thus only the comparisons between schedule columns isolate changes in start information.
* **Broader account.** Add each whole-list forecast minus the repeat forecast to the budget's estimate for the fiscal year about to end. Compare with the next review's reported health capital total. This assumes one-for-one transfer and no changes elsewhere. The province's own plan missed by 112.57. The latest dates beat the capped rule here only once.

For example, the [2017 budget](https://www.bcbudget.gov.bc.ca/2017/bfp/2017_Budget_and_Fiscal_Plan.pdf#page=40) expected the Coquitlam centre to start in fall 2017. With [100 remaining through 2019](https://www.bcbudget.gov.bc.ca/2017/bfp/2017_Budget_and_Fiscal_Plan.pdf#page=45), six of 27 months predict 22.22, versus 1 capped. Reported cost rose from [2 in March 2017](https://www2.gov.bc.ca/assets/gov/british-columbians-our-governments/government-finances/financial-economic-review/financial-economic-review-2017.pdf#page=37) to [15 in March 2018](https://www2.gov.bc.ca/assets/gov/british-columbians-our-governments/government-finances/financial-economic-review/financial-economic-review-2018.pdf#page=38). The revised May 2018 start entered the next forecast only.

**Dependence matters.** Latest dates beat the cap on 48 of 73 rows but only four of seven matched annual totals. Start dates changed 23 matched forecasts relative to finish only. Updates changed just nine relative to first starts. North Island, Children's and Women's and Surrey critical care accounted for 90% of the net project error reduction versus the cap. Removing those three in a sensitivity check leaves 53 rows and errors of 15.91 capped and 14.53 dated. The final matched total was 289 versus 363 capped and 474.10 dated. Repeated facilities and shared budget years preclude treating rows as independent replications.

## Reproduction

Run `python3 -B -m studies.fit.disclosure.public INPUT OUTPUT` from the project root. [Tests](test_public.py) use invented examples. The [implementation](public.py) takes four UTF-8 CSVs. Source extracts are external to this repository. Rebuilding the same notice selection requires the original coding register. A new search is a different sample.

* `sources.csv` contains one row per book (`budget` or `review`) and `edition` year, 2011–19. Record publication `dated` (ISO day for budgets, month for reviews), balance date `asof`, table `url`, and printed health facility `cumulative` and `remaining` totals. Include current-year health capital estimate `base` and next plan `budget` in opening budgets and completed fiscal `actual` in reviews.
* `projects.csv` uses `book,edition,project,cost,remaining,due`. Keep stable facility IDs, combine partnership components, sum costs and use the latest completion year. Check totals before excluding clinical systems (`it`) and island information technology (`ihealth`). All monetary fields are nominal C$ millions.
* `highlights.csv` contains `edition,project,marker,start,url` for every eligible budget listing from 2012–19. Mark one future dated event in the health investment section or leave blank. Enter a prospective build start as YYYY-MM only where the current phase has yet to begin. Use PDF pages 44, 37, 38, 37, 38, 40–41, 47 and 47–48 respectively.
* `evidence.csv` uses `project,available,status,month,url` for dated budget passages, [health plans](https://www.bcbudget.gov.bc.ca/2014/sp/pdf/ministry/hlth.pdf#page=22), [public announcements](https://news.gov.bc.ca/releases/2014FIN0023-000901) and supplementary reporting. Use ISO availability day, month-end when only month is known, and YYYY-MM start proxies. Map early to February, spring to April, summer or year-only to July, fall to October and cross-year winter to January. Distinguish reported, reported_year, by, ceremony, expected, award_proxy and unknown (blank month).

Outputs retain adjacent lists, narrative changes, every forecast with evidence links and endpoint dates, annual scenarios and scores. A repeated event need not denote new work. This sample does not measure the effect of requiring more disclosure.
