# Could descriptions of investment plans improve a one-year forecast?

**No.** Across 31 matched first releases, adding the survey reading increased average absolute error by 0.164 percentage points for real business structures and equipment and by 0.115 for GDP. It also lost outside the pandemic. The operational growth forecast stays unchanged.

## What was observable?

The [reading ledger](intentions.csv) links 48 original Bank of Canada publications in 2015–26 to short judgments about the breadth and strength of investment plans. Use the most recent publication at each quarter end, even if two reports arrived in one quarter. The June 30, 2017 publication, for example, was still the latest at September 30. Four scored observations reused the prior publication. The reports cover planned spending on machinery and equipment. Our real aggregate also includes structures, and spending plans need not turn into volume growth. The survey month, interview quarter and eventual target quarter differ.

The [design](design.md) and original readings were committed at `ecdcd07` before fitting the corrections. We already knew much of this economic history. This is a retrospective test. A human coded the reports and an independent reviewer checked all publication dates. Archived text can receive corrections. There is no claim that these are all the original response files.

The [national replay](national.py) loads each historical edition through q−1. It estimates a correction to the existing annual mean forecast using errors whose first estimates had been released. Both versions include an intercept and two-quarter momentum. Only one includes the extra survey reading. Both ends of the q to q+4 target use the first edition covering q+4. With 48 origins per series, 12 needed more earlier outcomes, 31 qualified for comparison from 2018 Q1 through 2025 Q3, and five targets were still unavailable by November 30, 2026. No internal data gaps.

## First-release mean absolute error in percentage points

| Series | Calls | Operational mean | Financial history | Plus survey |
|---|---:|---:|---:|---:|
| Business investment | 31 | **5.756** | 6.183 | 6.347 |
| GDP | 31 | **2.308** | 2.779 | 2.895 |
| Business investment, new publications only | 27 | **5.537** | 6.378 | 6.586 |
| GDP, new publications only | 27 | **2.194** | 2.800 | 2.943 |
| Business investment, outside 2020–21 | 19 | 3.478 | **3.071** | 3.209 |
| GDP, outside 2020–21 | 19 | 1.005 | **0.630** | 0.722 |

The survey adjustment helped in 14 of 31 investment cases and in 15 GDP cases. Only one of four investment target quarters improved and none of the four GDP quarters improved. The financial model called a decline on **every** business investment observation, identifying all 15 declines alongside 16 false alarms. Survey language reduced that to 14 false alarms. Neither model caught any of the five annual GDP declines. Outside 2020–21 excludes any forecast span touching either year.

Omitting each publication year in turn from scoring left the survey worse on each target. These exclusions preserve the original training sequence. A near-zero average GDP error with the survey concealed substantial individual misses.

## What if we interpreted the wording differently?

Review identified two readings where the aggregate level deserved more weight. The [July 2015 report](https://www.bankofcanada.ca/wp-content/uploads/2015/07/bos-summer2015.pdf) described a moderate increase but a low balance. In [January 2023](https://www.bankofcanada.ca/2023/01/business-outlook-survey-fourth-quarter-of-2022/) plans were weakening toward ordinary levels. The initial reading emphasized direction. Reclassifying July as weak and January as neutral gave 6.378 points for investment and 2.933 for GDP. Also treating January 2025 as strong because increases were widespread despite ordinary size gave 6.415 and 2.918. The original and reviewed readings both failed.

## Reproduce

Use the same three external archives as [the vintage comparison](vintages.md). Supply a new output folder. Review the dated sources in the ledger to audit or challenge the readings.

```sh
python3 -B -m studies.fit.disclosure.national "$scratch/releases" "$scratch/volumes" "$scratch/early" "$scratch/survey-run"
python3 -B -m unittest studies.fit.disclosure.test_national
```

Sources include the [Business Outlook Survey](https://www.bankofcanada.ca/publications/bos/), [Bank of Canada terms](https://www.bankofcanada.ca/terms/) and [Statistics Canada national accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101). Interpretations and calculations are our own.
