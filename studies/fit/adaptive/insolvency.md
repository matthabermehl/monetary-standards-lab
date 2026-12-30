# Canadian business insolvency rates

The Office of the Superintendent of Bankruptcy publishes [annual business rates](https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/statistics-and-research/annual-business-insolvency-rates-province-and-economic-region) and [definitions](https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/statistics-and-research/annual-insolvency-rates). Each annual rate counts formal bankruptcies, proposals or both per thousand businesses. The business population includes individuals with at least half their liabilities attributable to business. A modeled borrower missing a loan payment is a different event. The simulation has no legal filing process.

The source begins in 1998. Counting changes in 2015 added about one million businesses to the denominator and mechanically reduced the rate. The table lacks exact denominator counts. Do not infer them from rounded rates. Use the series as a separate reference for distress. The annual total was 1.6 per thousand in 2014, followed by 1.1, 1.0, 0.9 and 0.9 through 2018. The break limits comparisons across those years.

## Acquisition and replay

```sh
../.venv/bin/python -B -m studies.fit.adaptive.insolvency ../adaptive-inputs/insolvency
../.venv/bin/python -B -m studies.fit.adaptive.insolvency ../adaptive-inputs/insolvency --offline
../.venv/bin/python -B -m unittest studies.fit.adaptive.test_insolvency -v
```


The publisher bundles later years on the same page. Discovery previews exposed later rows. Acquisition reads the page in memory and retains only 63 Canadian cells covering 1998–2018. The loader reports 16 years through 2013 and five comparison years. No later observation enters the retained data, calibration or scoring. These are retrospective data. First-release dates are unavailable.

The capture records the full-response fingerprint and exact text of the selected slice. The offline check verifies the slice and source identity. Reconstructing the entire original HTML from that slice is impossible. The [tests](test_insolvency.py) cover missing years, duplicate tables, consumer/business relabeling, independently rounded components and altered bytes.

The retained slice SHA-256 is `20df9bb0abdb7fd6f3f3d672c481e2ce3791e64086d8955f42fb3b40e78083ae`.
