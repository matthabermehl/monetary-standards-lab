# Could a forecast issued in 2014 see the 2015 investment decline?

Canadian business investment in structures and equipment fell year over year in all four quarters of 2015. The first 2015Q1 estimate showed a 3.30% fall. By 2015Q4 the decline was 13.84%. Real GDP and household consumption still grew in all four quarters. These are **observed changes**. Use this retrospective episode separately from the [main comparison](design.md). Exclude its scores from model selection, error corrections and interval calibration. The four annual windows overlap.

| Issue | Last observation | National accounts release | CPI archive publication | Target | First target release | Business change |
|---|---|---|---|---|---|---:|
| 2014Q1 | 2013Q4 | 2014-02-28 | [2014-02-21](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2014001) | 2015Q1 | 2015-05-29 | −3.30% |
| 2014Q2 | 2014Q1 | 2014-05-30 | [2014-04-17](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2014003) | 2015Q2 | 2015-09-01 | −7.28% |
| 2014Q3 | 2014Q2 | 2014-08-29 | [2014-07-18](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2014006) | 2015Q3 | 2015-12-01 | −8.93% |
| 2014Q4 | 2014Q3 | 2014-11-28 | [2014-10-17](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2014009) | 2015Q4 | 2016-03-01 | −13.84% |

Each information set starts in 1997Q1. The four histories contain 278 quarter rows in total. [Statistics Canada table 36-10-0431-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) supplies the eight [real series](accounts.md#measurement) in millions of chained 2007 Canadian dollars, seasonally adjusted at annual rates. The release member fixes the vintage for each entire history. Business investment here excludes residential structures and intellectual property.

The January, March, June and September 2014 issues of *The Consumer Price Index* provide independent histories of the unadjusted national all-items index from Table 5, vector 41690973, 2002 = 100. Each complete quarter averages three months. The first issue drops January 2014 because the quarter was incomplete. The [February 2015 snapshot](../cpi/README.md) came too late for any forecast here. It enters only the 2014 denominators for scoring, paired with the 2015 monthly releases.

For each issue *q*, forecast growth from *q* to *q* + 4 directly from levels through *q* − 1. For scoring, calculate `100 × (level[q+4] / level[q] − 1)`. Both real levels come from the first national accounts release covering the target. The gap is consumption growth minus GDP growth in percentage points. The histories contain only public levels. A method chosen using a subsequent release would still introduce hindsight.

## Reproduction

Use Python 3.12, curl and Poppler’s `pdftotext`. Set `scratch` to a folder outside the checkout. Prepare the [rolling accounts](../rolling/README.md#reproduce-the-comparison) and [CPI archive](../cpi/README.md#replay) once. From the checkout root, download the missing 2014 releases and then repeat offline.

```sh
python -B -m studies.fit.yearahead.early "$scratch/early" "$scratch/releases" "$CANADA_CPI" --capture
python -B -m studies.fit.yearahead.early "$scratch/early" "$scratch/releases" "$CANADA_CPI"
python -B -m unittest studies.fit.yearahead.test_early -v
```

`early.load(folder, releases, cpi)` takes three paths and returns the histories and separate outcomes keyed by issue. Two acquisitions and offline replay agreed on every level and rate. Independent ratios of the raw national accounts reproduced all 32 real growth rates. Altering a saved PDF or a volume response caused replay to fail.

Adapted from Statistics Canada’s national accounts and consumer price publications. Statistics Canada does not endorse the analysis. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
