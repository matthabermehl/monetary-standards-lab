# Canadian metadata and as-of ingestion

C01 resolves publisher series metadata and exercises release-aware ingestion using a fictional development cache. This directory carries publisher metadata and original synthetic observations. It does not carry historical observation values, restricted inputs or an empirical calibration.

From the repository root:

```sh
python3 -B tools/plan.py verify C01
python3 -B evidence/ingest/metadata.py --snapshot
python3 -B evidence/ingest/metadata.py --live
python3 -B evidence/ingest/quarterly.py --as-of 2016-10-01T00:00:00Z --include-observations
```

The offline commands require Python 3.11 or later and no external packages. Live metadata retrieval also requires curl and network access. It sends two fixed metadata POST requests to Statistics Canada and one metadata GET request to the Bank of Canada. It validates WDS member names, coordinates, frequency and scale independently of the returned vector labels. If a required match becomes ambiguous or changes, it stops. The snapshot logs publisher endpoints, hashes of the original response bytes and retrieval timestamps. The repositories hold the selected metadata and digests. No raw publisher response files are retained.

| Measure | Publisher reference | Unit and selection |
| --- | --- | --- |
| CPI | Statistics Canada table 18-10-0004-01, vector `41690973` | Canada all-items index, 2002=100, monthly unadjusted |
| Nominal GDP | Statistics Canada table 36-10-0104-01, vector `62305783` | Millions of CAD at current prices, seasonally adjusted annual rate |
| Real GDP | Statistics Canada table 36-10-0104-01, vector `62305752` | Millions of chained 2017 CAD, seasonally adjusted annual rate. Metadata identified for future work |
| Unemployment | Statistics Canada table 14-10-0287-01, vector `2062815` | Canada age 15 and over, all genders, seasonally adjusted monthly percentage |
| Policy rate | Bank of Canada Valet series `V39079` | Target for the overnight rate, business-daily percent |

Adapted from Statistics Canada, *Consumer Price Index, monthly, not seasonally adjusted* (December 14, 2026 release), *Gross domestic product, expenditure-based, Canada, quarterly* (November 30, 2026 release), and *Labour force characteristics, monthly, seasonally adjusted and trend-cycle* (December 4, 2026 release). This does not constitute an endorsement by Statistics Canada of this product. [Web Data Service User Guide](https://www.statcan.gc.ca/en/developers/wds/user-guide) · [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

Source for the overnight target metadata is the Bank of Canada, series V39079. The snapshot selects and renames fields from the response. The Bank does not endorse this work. See the catalog for attribution and reuse requirements. [Valet series metadata](https://www.bankofcanada.ca/valet/series/V39079/json) · [Bank of Canada terms](https://www.bankofcanada.ca/terms/) · [Canadian evidence source inventory](../catalog/README.md)

## Synthetic replay

The replay command requires a cache labeled synthetic and limits reference periods to the development years in the study protocol. There is no route to download observations. It uses each observation's timestamp with its explicit offset and keeps the newest vintage released by the cutoff. Exact duplicate vintages fail. Monthly CPI and unemployment means require all three months, and CPI inflation compares quarterly means with the same quarter a year earlier. GDP divides the annual rate by four and applies the recorded million-to-dollar scaling. The synthetic policy mean uses a declared two-business-day sample per quarter, weighted equally. An empirical implementation needs the complete business-day calendar and coverage checks.

WDS code handling distinguishes ordinary numeric zero from rounded-to-zero, suppressed, not applicable and other unavailable values. The long-form view includes the source ID, reference period, first-known release, selected vintage, unit, scale and status. A suppressed row carries a null value even if the source used zero as a placeholder. Historical release archives, their revisions and their publication timestamps are still needed to make an as-of claim about actual data.

At the October 1 synthetic cutoff, the two quarters can be checked by hand.

| Quarter | CPI mean and year-over-year inflation | GDP | Unemployment | Policy sample |
| --- | --- | --- | --- | --- |
| 2016 Q1 | (108 + 110 + 112) / 3 = 110. Prior mean 100 gives 10% | CAD 400 million annual rate / 4 = CAD 100 million | Three true zeros give 0% | (0% + 2%) / 2 = 1% |
| 2016 Q2 | (130 + 132 + 134) / 3 = 132. Prior mean 120 gives 10% | CAD 480 million annual rate / 4 = CAD 120 million | May is suppressed. No quarterly mean | (1% + 3%) / 2 = 2% |

At July 31, Q2 CPI lacked the June release and Q2 GDP had yet to arrive. Both were released on August 15 in this example. A December 15 revision raised the Q1 GDP annual rate to CAD 440 million. It changes the January 2017 view to CAD 110 million per quarter. The July and October views remain at CAD 100 million. These are all synthetic scenarios designed to exercise the chronology and unit checks.
