# Population, migration and international enrolment

The Canadian national panel covers 91 quarters from 1997 Q1 through 2019 Q3. Each row has an opening-quarter population stock, three flows dated to the quarter and two indicators from the last completed academic year. The model can use the stock for same-quarter per-capita reporting and lag the flows and enrolment proxy one quarter for behavior. The training slice ends in 2013 Q4.

| Field | Definition | Statistics Canada series |
|---|---|---|
| `total` | Persons resident on the first day of the quarter. | [Population estimates, quarterly (17-10-0009)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710000901), vector 1 |
| `immigrants` | Gross persons obtaining permanent resident status during the quarter. | [Components of international migration (17-10-0040)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710004001), vector 29850342 |
| `temporary_change` | Signed net change in non-permanent residents during the quarter. The group includes people with a work or study permit, asylum claimants and eligible accompanying family. | [Components of international migration (17-10-0040)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710004001), vector 29850346 |
| `natural` | Births less deaths during the quarter, in persons. | [Components of natural increase (17-10-0059)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1710005901), vectors 62 and 77 |
| `students` | International postsecondary program enrolments in universities and colleges, across all countries of citizenship and genders. The fall snapshot is a proxy for the number of international students. A person registered in multiple programs can contribute multiple enrolments. | [Postsecondary Student Information System (37-10-0086)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3710008601), vector 79603155 |
| `tuition` | Weighted average annual tuition fees for full-time international undergraduates in nominal Canadian dollars. | [Archived tuition series (37-10-0160)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3710016001), vector 1138038830, and [replacement series (37-10-0045)](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3710004501), vector 96320854 |

Population estimates for the first day of each quarter incorporate changes during the preceding quarter. Permanent admissions can include status changes for people already residing in Canada. The enrolment proxy can overlap people counted among non-permanent residents. The inputs describe different quantities and should never be added together as distinct population additions. Reconciliation of population change would also require net emigration and any intercensal adjustments.

## Academic-year timing and coverage

The annual inputs first become eligible in Q3 of the year in which the academic year ends, using June 30 as the completion convention. For example, 1997 Q1 and Q2 carry 1995/96, and 1997 Q3 first carries 1996/97. The value is carried forward through Q2 of the next calendar year. There is no interpolation or backfill. All 24 eligible school years are present for both series. An incomplete capture fails replay. The tuition splice uses the archive through 2005/06 and the replacement from 2006/07. Both sources cover 2006/07, with $13,205 in the archive and $13,378 in the replacement.

These are revised reference-period data with an academic-year completion rule. The historical values do not recreate the data available to a forecaster at the time. For instance, the 2018/19 enrolment snapshot enters the panel in 2019 Q3 under that rule. Statistics Canada released its 2018/19 enrolment report in November 2020. Quarterly source revisions and tuition reweighting also affect the captured values. [2018/19 enrolment release](https://www150.statcan.gc.ca/n1/daily-quotidien/201125/dq201125e-eng.htm)

Enrolments rise from 43,263 in 1999/00 to 62,223 in 2000/01. The source history documents institutional coverage changes beginning in 2000/01 and changes in included program types as of 2009. The jump is retained and its composition cannot be inferred from the national series alone. [Enrolment coverage history](https://www150.statcan.gc.ca/n1/pub/81-582-g/2020001/ch/chd-eng.htm) · [Table definitions and revisions](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3710008601)

## Capture and replay

Run from the repository root. Use new directories outside Git for independent live captures.

```sh
../.venv/bin/python -B -m studies.fit.housing.demography ../housing-inputs/demography
../.venv/bin/python -B -m studies.fit.housing.demography ../housing-recapture/demography
../.venv/bin/python -B -m studies.fit.housing.demography ../housing-inputs/demography --replay
../.venv/bin/python -B -m unittest studies.fit.housing.test_demography studies.fit.labour.test_wds -v
```

The WDS requests limit value retrieval to the stated reference windows. Offline replay checks request identities, saved SHA-256 fingerprints, retrieval timestamps, publisher table and vector identities, units, statuses, numeric precision and full date coverage. The two live captures returned byte-identical responses for each of the four requests and replayed to identical observations. An independent mapping of the live vector records reproduced all 91 rows. One extra byte in a copy of the school-year response caused replay to reject the altered file.

| Quarter | Opening population | Immigrants | Net non-permanent residents | Births less deaths | Enrolments | School year | Tuition |
|---|---:|---:|---:|---:|---:|---|---:|
| 1997 Q1 | 29,751,536 | 52,844 | 2,006 | 25,859 | 40,431 | 1995/96 | $7,778 |
| 2013 Q4 | 35,209,597 | 59,772 | −30,082 | 28,935 | 174,270 | 2012/13 | $18,267 |
| 2019 Q3 | 37,618,495 | 103,713 | 80,029 | 32,922 | 341,985 | 2018/19 | $27,613 |

The Ontario college series also changes coverage in 2015/16, with revisions to earlier imputations. No behavioural decision uses the 2018/19 enrolment count because the one-quarter lag extends beyond the last simulated quarter.

The raw response fingerprints and retrieval times are in each capture's `capture.json`. Use the same primary capture when reproducing results, since a later live request can incorporate publisher revisions.
