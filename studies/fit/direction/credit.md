# Did tighter credit flag Canadian GDP declines early?

At the earliest monthly GDP bridge cutoff the survey warning caught two of six missed declines (2023Q2 and 2026Q1) and added six false alarms. The Brier score rose from 0.14500 to 0.14513, a slight deterioration. Keep the bridge unchanged. Only eight first estimates showed negative quarter-on-quarter growth in 39 quarters from 2017Q1 to 2026Q3. Consecutive declines count individually.

## Fixed comparison

Before joining survey values to outcomes, the private prereg.txt specified three adverse balances and a two-of-three warning. Each test separately doubles the bridge's decline odds once on a warning, changing p to 2p/(1+p), otherwise preserving p. This is an assumed effect size. The separate alert count treats a negative bridge point estimate as an existing warning. A hit means the first quarterly GDP release was negative. We check its sign and release date against the activity history. The three stages reuse the same outcomes.

| Signal | Earliest warnings | Hits | Extra hits / false alarms | Brier change, stage 0 | Stage 1 | Stage 2 |
|---|---:|---:|---:|---:|---:|---:|
| Lenders tightened | 20 | 5 | 4 / 12 | +0.00115 | −0.00173 | −0.00120 |
| Firms reported tighter financing | 17 | 3 | 2 / 11 | +0.00651 | +0.00252 | −0.00888 |
| Firms reported weaker sales indicators | 5 | 0 | 0 / 4 | +0.00832 | +0.00492 | −0.00198 |
| At least two adverse | 11 | 3 | 2 / 6 | +0.00013 | −0.00469 | −0.00970 |

Negative changes improve the score. Later-stage gains are exploratory. Since 2022 the joint stage 0 change was −0.00097 in 19 quarters. Restricting to dated lending releases leaves just one decline in 15 stage 0 observations. That one hit drives the −0.01268 change.

## Evidence and timing

The [Bank of Canada business survey](https://www.bankofcanada.ca/publications/bos/business-outlook-survey-data/) gives CREDIT (tightened less eased over the preceding three months) and FSI (improved less deteriorated year-over-year order books, bookings and inquiries). Positive CREDIT and negative FSI trigger. The [loan officer survey](https://www.bankofcanada.ca/publications/slos/) gives SLOS_BUS_LEND, positive for net tightening. All are percentage-point balances. The [business data](https://www.bankofcanada.ca/valet/observations/group/Business_Outlook_Survey/json) and [lending data](https://www.bankofcanada.ca/valet/observations/group/slos/json) are current histories retrieved January 2, 2027. The quarterly time stamp is a reference period.

* We use actual [business issue dates](https://www.bankofcanada.ca/publications/browse/?content_type%5B%5D=540&content_type%5B%5D=540) for all 40 surveys and [lending issue dates](https://www.bankofcanada.ca/search/?content_type%5B%5D=slos) through 2019Q3. After publication of the narrative ceased, the [events calendar](https://www.bankofcanada.ca/search/?esearch=Senior+Loan+Officer+Survey&content_type%5B%5D=upcoming-events) supplied four 2026 dates. From 2019Q4 through 2025Q3 we assume availability at the end of the following quarter. This can make lending signals stale. The dated-only check excludes the gap including carryover of 2019Q3 into 2020.
* These dates do not authenticate original numeric vintages. The [2019Q3 issue](https://www.bankofcanada.ca/2019/10/senior-loan-officer-survey-third-quarter-of-2019/) described overall business terms as unchanged while the current +1.94 triggers the mechanical rule. This could reflect materiality alone. The scores describe a reconstruction with first-release GDP. They cannot establish real-time survey performance.
* Each series.json row carries the latest available release of each survey, including source URLs, component periods, dates and a lending date proxy flag. Use the last row through the cutoff. At December 23, 2026 the [October 19 business release](https://www.bankofcanada.ca/2026/10/business-outlook-survey-third-quarter-of-2026/) had CREDIT 0 and FSI +42. The [November 20 lending release](https://www.bankofcanada.ca/2026/11/release-senior-loan-officer-survey-november-20-2026/) had −6.48 in the captured history. No warning fired.

## Offline replay

With the private direction environment loaded, run from the checkout root.

```sh
python -m unittest studies.fit.direction.test_credit
python -m studies.fit.direction.credit "$dest/credit" "$GDP_PULSE"
(cd "$dest/credit" && shasum -a 256 -c checksums.txt)
```

The replay reads the two Valet files, bos1–4, bank1–2 and events1 HTML snapshots plus conditional/report.json and regime/regime.json from the pulse run. It writes series.json and report.json only in the private credit directory.
