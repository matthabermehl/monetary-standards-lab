# Did a year-ahead GDP forecast warn of Canada’s 2008–09 contraction?

**All three simple rules missed all five annual declines.** The first estimate of real GDP was below its year-earlier level from 2008Q4 through 2009Q4. By the time a negative annual rate appeared in [March 2009](https://www150.statcan.gc.ca/n1/daily-quotidien/090302/dq090302-eng.pdf), the year-ahead forecast already targeted 2010Q1. Carrying that negative rate forward gave a false alarm in each of the four recovery quarters.

## What the scores mean

Errors are percentage points of annual growth. Bias is forecast minus first estimate. The final two columns count correct calls for the direction of growth **relative to the last published annual rate** and for the direction of change **between consecutive forecasts** compared with consecutive first estimates. A tie gets no directional credit.

| Forecast | Mean absolute error | Root mean squared error | Bias | Declines caught | False alarms | Faster or slower | Adjacent changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Expanding mean | 2.66 | 3.21 | +1.90 | 0/5 | 0 | 7/12 | 3/11 |
| Last annual rate | 3.71 | 4.19 | +0.13 | 0/5 | 4 | 0/12 (all tied) | 3/11 |
| Fixed 2% | 2.32 | 2.87 | +1.61 | 0/5 | 0 | 8/12 | 0/11 (all tied) |

A fixed 2% call correctly signalled slower growth four times and faster growth four times because the reference rate moved. Its own forecast never changed. This is why a high faster-or-slower count alone provides weak evidence of advance warning. The small average bias of the last-rate forecast also hides large errors of opposite signs.

## Reconstructing the calls

Each quarter-end *q* uses national accounts through *q*−1 to forecast real GDP growth from *q* to *q*+4. The intervening quarter matters. At 2008Q2, for example, the [May 30 release](https://www150.statcan.gc.ca/n1/daily-quotidien/080530/dq080530-eng.pdf) showed annual growth of 1.65% through 2008Q1. The mean of 21 published rates was 2.49%. The [August 31, 2009 release](https://www150.statcan.gc.ca/n1/daily-quotidien/090831/dq090831-eng.pdf) put 2009Q2 growth at −3.23%. The mean overshot by 5.71 points, calculated before rounding.

| Issue | Latest release | Target | Mean (%) | Last (%) | First estimate (%) | First release |
|---|---|---|---:|---:|---:|---|
| 2007Q1 | 2007-03-02 | 2008Q1 | 2.52 | 2.30 | 1.65 | 2008-05-30 |
| 2007Q2 | 2007-05-31 | 2008Q2 | 2.49 | 1.96 | 0.67 | 2008-08-29 |
| 2007Q3 | 2007-08-31 | 2008Q3 | 2.49 | 2.51 | 0.53 | 2008-12-01 |
| 2007Q4 | 2007-11-30 | 2008Q4 | 2.51 | 2.90 | −0.71 | 2009-03-02 |
| 2008Q1 | 2008-03-03 | 2009Q1 | 2.53 | 2.88 | −2.13 | 2009-06-01 |
| 2008Q2 | 2008-05-30 | 2009Q2 | 2.49 | 1.65 | −3.23 | 2009-08-31 |
| 2008Q3 | 2008-08-29 | 2009Q3 | 2.41 | 0.67 | −3.19 | 2009-11-30 |
| 2008Q4 | 2008-12-01 | 2009Q4 | 2.32 | 0.53 | −1.21 | 2010-03-01 |
| 2009Q1 | 2009-03-02 | 2010Q1 | 2.20 | −0.71 | 2.21 | 2010-05-31 |
| 2009Q2 | 2009-06-01 | 2010Q2 | 2.02 | −2.13 | 3.40 | 2010-08-31 |
| 2009Q3 | 2009-08-31 | 2010Q3 | 1.82 | −3.23 | 3.44 | 2010-11-30 |
| 2009Q4 | 2009-11-30 | 2010Q4 | 1.64 | −3.19 | 3.21 | 2011-02-28 |

The archived *Canadian economic accounts key indicators* tables in [The Daily](../vintages/README.md) print six quarterly GDP levels per issue beginning in [2003Q1](https://www150.statcan.gc.ca/n1/daily-quotidien/030530/dq030530-eng.pdf). Use seasonally adjusted chained-dollar national GDP at market prices, reported at annual rates. For each headline quarter *t*, compute `100 × (GDP[t] / GDP[t−4] − 1)` from that publication’s sixth and second quarterly columns. Both levels use the same price basis. In 2009Q2 the ratio is 1,281,390 / 1,324,093. Using an earlier denominator would mix vintages.

The expanding mean keeps each annual rate at its first publication, starting with 16 rates in 2007Q1 and ending with 27 in 2009Q4. The [later study](../yearahead/design.md) can instead recompute an entire history in each issue’s vintage. Here the short printed histories support a sequence of first estimates. Results cover a deliberately chosen episode with overlapping targets. These reconstructed rules use no later model selection. They cannot independently validate a simulation or a correction designed after the crisis.

## Reproduce

Use the [source inventory](../vintages/releases.json), Python 3.12 with NumPy and Poppler’s `pdftotext`. Set `scratch` to a directory outside the checkout. The first command fetches only the 32 quarterly PDFs through [2010Q4](https://www150.statcan.gc.ca/n1/daily-quotidien/110228/dq110228-eng.pdf). Omit it for a populated cache.

```sh
python -B -m studies.fit.signals.crisis "$scratch/crisis" --fetch
python -B -m studies.fit.signals.crisis "$scratch/crisis"
python -B -m unittest studies.fit.signals.test_crisis -v
```

The replay checks PDF hashes and the publication calendar. It writes full-precision calls and estimates to `rows.json` and scores to `scores.json` in the cache. Independently reading columns two and six from the GDP lines of all 32 PDFs reproduced the annual rates and all 12 forecasts.

Adapted from Statistics Canada, *The Daily*, May 2003 to February 2011. Statistics Canada does not endorse this analysis. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
