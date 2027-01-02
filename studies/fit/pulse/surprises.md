# What did market participants anticipate?

The latest public survey median beat a flat policy rate on 7 of 31 decisions. It tied on 21 and did worse on 3. The survey offered little extra information for the very next meeting after publication. Its larger advantage came several meetings out. GDP expectations improved close to year-end but missed badly a year ahead. Only three years have settled, so these results cannot establish a reliable forecasting advantage.

The [Bank of Canada survey archive](https://www.bankofcanada.ca/publications/market-participants-survey/) provides 16 issues from 2022 Q4 to 2026 Q3. The figures are medians of participants’ forecasts. For contract prices and the realized overnight financing rate, see the [separate CORRA calculation](pricing.md). A quarterly questionnaire cannot identify what was priced immediately before an announcement or establish what caused a forecast error.

## When was the information useful?

The [2026 Q3 survey](https://www.bankofcanada.ca/2026/11/market-participants-survey-third-quarter-of-2026/) ran from September 23 to October 1 and appeared on November 9. Respondents expected 2.25% in October. The [October 28 decision](https://www.bankofcanada.ca/2026/10/fad-press-release-2026-10-28/) had already raised the rate to 2.50% before readers could use that survey. The published [Q2 survey](https://www.bankofcanada.ca/2026/07/market-participants-survey-second-quarter-of-2026/) also expected 2.25%, so the October outcome exceeded the latest public expectation by 25 basis points.

For December, the Q2 median was 2.25% and the Q3 median was 2.50%. The [December 9 announcement](https://www.bankofcanada.ca/2026/12/fad-press-release-2026-12-09/) set 2.75%. Relative to the Q3 median the miss was +25 basis points, identical to holding the rate flat at publication. The same survey put January 2027 at 2.50% and March through September decision months at 2.75%. Those figures predate the December hike. Its 2026 Q4 forecasts are 1.6% real GDP growth and 3.0% inflation. For 2027 Q4 they are 1.8% and 2.0%. All four annual outcomes remain open in this capture.

## Historical errors

Mean absolute errors use basis points for the overnight target and percentage points for annual growth. The rate control holds the last announced target at publication flat. Both annual controls are fixed at 2%, a simple comparison standard used in the earlier [forecast replay](../signals/README.md).

| Sample | Calls | Distinct outcomes | Survey | Control |
|---|---:|---:|---:|---:|
| Next decision after each publication | 16 | 16 | 10.94 | 12.50 |
| Seventh decision after publication | 13 | 13 | 45.15 | 86.54 |
| Latest public survey per decision | 31 | 31 | 14.52 | 17.74 |
| All eligible decision forecasts | 100 | 31 | 25.36 | 47.00 |
| GDP, Q3 survey for same year Q4 | 3 | 3 | 0.350 | 0.903 |
| GDP, Q4 survey for following Q4 | 3 | 3 | 1.321 | 0.903 |
| CPI, Q3 survey for same year Q4 | 3 | 3 | 0.275 | 0.515 |
| CPI, Q4 survey for following Q4 | 2 | 2 | 0.318 | 0.168 |

The first row includes one upcoming decision per survey. The third row also covers meetings farther out when no newer survey was available. The fourth row repeats targets across surveys. At field close its flat-rate comparator would have missed by 59 basis points on average, overstating the advantage available to a reader. We keep all 16 decisions between field close and publication out of the public scores. For each annual series, successive forecasts refer to the same small set of outcomes. Comparing the two CPI rows directly also changes the years covered.

| Target | Q3 median GDP | First GDP | Q3 median CPI | First CPI |
|---|---:|---:|---:|---:|
| 2023 Q4 | 1.0 | 0.927 | 3.5 | 3.211 |
| 2024 Q4 | 1.5 | 2.356 | 2.2 | 1.913 |
| 2025 Q4 | 0.6 | 0.721 | 2.0 | 2.248 |

Each surprise is the actual percentage minus the median. Use the [Bank’s dated announcements](https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/) for explicitly named decision months. Exclude longer quarterly rate summaries and five-year inflation. Match both annual questions to Q4 over the previous Q4. Omit the [2022 Q4 CPI entries](https://www.bankofcanada.ca/2023/02/market-participants-survey-fourth-quarter-of-2022/) because the note does not specify a four-quarter measure. The GDP ratio takes both volume levels from the first Q4 release in [Statistics Canada’s real-time table](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101). CPI uses the ratio of two three-month means of [national all-items unadjusted levels](../signals/prices.md), available with December’s release. The horizon counts survey quarters to target for annual series and public decisions ahead for rates. The issue label can precede publication by a quarter.

This is a reconstruction. Earlier survey pages show October 14, 2026 modification dates. Those dates do not establish whether the forecasts changed. Archived GDP editions can also be corrected. The hashes preserve the retrieved copies. No forecast is recalibrated or substituted for the issued Canadian forecast.

## Reproduce and extend

Use the project Python environment and curl. Choose a fresh directory outside the checkout. The optional input folder follows the [dated volumes](../signals/acquire.md) and [price archive](../signals/prices.md) layout. Missing historical files are fetched from the publishers.

```sh
python -m studies.fit.pulse.surprises "$snapshot" --refresh --signals "$inputs"
python -m studies.fit.pulse.surprises "$snapshot"
MPS_ARCHIVE="$snapshot" python -m unittest studies.fit.pulse.test_surprises -v
```

The second command checks the archive inventory and hashes without network access. The private `summary.json` contains each issue, field dates, publication, target, baseline, release, actual and signed error, all in percent or percentage points. It includes all horizons, latest available outcomes by series and the latest survey’s pending calls. The manifest records URLs and SHA-256 hashes. GDP request bodies and retrieval dates are inside each volume capture.

Refresh into a new directory. The Bank archive and recent decisions update during capture. For each additional completed CPI Q4 beginning in 2026, append one `--cpi-days` argument containing the three official six-digit publication dates in October through December reference-month order, separated by commas. For each additional GDP year, add the following Q1 volume-only capture under `$inputs/volumes` using the linked acquisition procedure once the quarter closes. Until those inputs arrive, pending means ungraded in this archive. Compare the reported release cutoffs with the publishers before treating any future refresh as current. Preserve earlier snapshots separately.
