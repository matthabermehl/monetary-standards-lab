# Did new work replace what factories delivered?

At March 31, 2015, Canadian factories had reported C$162.331 billion of new orders against C$155.340 billion of sales over three months. The order book appeared to be growing briskly. **January alone accounted for C$6.537 billion of the C$6.991 billion difference.** [Statistics Canada attributed some of that increase](https://www150.statcan.gc.ca/n1/daily-quotidien/150317/dq150317a-eng.htm) to the rising Canadian-dollar value of US-dollar aerospace orders. A larger book could coexist with fewer projects starting in Canada.

| Information available at quarter-end | Real factory sales | Orders less sales, share of sales | Energy exports | Machinery imports |
|---|---:|---:|---:|---:|
| March 2015 | +3.92% | +4.50% | −15.80% | +11.59% |
| June 2015 | +0.76% | −2.21% | −34.00% | +8.69% |
| September 2015 | −2.55% | −0.30% | −33.17% | +0.58% |

These are inputs to the [year-ahead comparison](design.md). They measure recent activity in Canada. None tells us directly what firms will spend between the issue quarter and the same quarter next year.

## What would have been available?

Use the **three reference months ending two months before quarter-end**. For March 2015 these were [November](https://www150.statcan.gc.ca/n1/daily-quotidien/150120/t150120a001-eng.htm), [December](https://www150.statcan.gc.ca/n1/daily-quotidien/150213/t150213a001-eng.htm) and [January](https://www150.statcan.gc.ca/n1/daily-quotidien/150317/t150317a001-eng.htm). The [January trade report](https://www150.statcan.gc.ca/n1/daily-quotidien/150306/t150306a002-eng.htm) arrived on March 6 and manufacturing followed on March 17. Use the actual publication day. In 2019 the December and January trade releases [both arrived in March](https://www150.statcan.gc.ca/n1/daily-quotidien/190327/dq190327a-eng.htm).

Each source covers all 57 months from November 2014 through July 2019, providing 19 complete issues. Each month uses its own dated table. Comparisons to the prior year use that table's denominator, including revisions already available. The growth indicators average the three monthly year-over-year percentage changes with equal weight. The order balance divides the sum of nominal net additions by the sum of nominal sales. The signal calculation leaves a source out if a month is missing or late. Replicating the full historical archive requires all of the original tables.

| Input | Seasonally adjusted Canadian measure | Interpretation |
|---|---|---|
| `factory_sales` | Factory sales in constant dollars | Recent production and shipments. Aerospace and shipbuilding use production values. |
| `order_balance` | 100 × (new orders − sales) / sales in current dollars | Net replenishment relative to activity. The survey derives new orders from sales and the monthly change in unfilled orders. |
| `energy_exports` | Current-dollar energy products in merchandise exports | Exposure to export receipts. Prices, quantities and exchange rates all move it. |
| `machinery_imports` | Current-dollar industrial machinery, equipment and parts in merchandise imports | Purchases entering Canada. Parts include intermediate inputs. The buyer and installation date are unknown. |

The [May 2018 release](https://www150.statcan.gc.ca/n1/daily-quotidien/180516/dq180516a-eng.htm) changed the manufacturing price base from 2007 to 2012. The [December 2018 release](https://www150.statcan.gc.ca/n1/daily-quotidien/181206/dq181206a-eng.htm) changed merchandise classifications from NAPCS 2007 to 2017. Same-edition growth avoids dividing across definitions. A three-month average spanning the change still mixes growth rates for different baskets. Neither trade series measures volume. For example, [in July 2019](https://www150.statcan.gc.ca/n1/daily-quotidien/190904/dq190904a-eng.htm) crude export prices fell 7.4% and volumes slipped 0.3% from June.

## Which commitments remain unobserved?

* **Delivery date.** At Hydrogenics the total book rose from [US$66.9 million](https://www.sec.gov/Archives/edgar/data/1119985/000117184314005380/exh_991.htm) to [US$98.9 million](https://www.sec.gov/Archives/edgar/data/1119985/000117184315006188/exh_991.htm) between September 2014 and September 2015. The amount expected as revenue within twelve months fell from US$38.9 million to US$26.6 million. The national book lacks that timing split.
* **Completion and replacement.** [Inter Pipeline's 2016 report](https://static.interpipeline.com/20210323113105/Inter-Pipeline-Annual-Report-2016.pdf#page=41) scheduled C$113.4 million of oil sands transportation work for 2017 and another C$322.6 million later. Counting the full amount in 2017 would overwhelm the scheduled C$165.1 million of natural gas liquids processing work. Whether work on one project replaces another requires both spending paths. Project totals alone cannot establish the annual change, its timing or reuse of equipment.

These issuer examples explain the exclusions. Neither company supplies a national weight or coefficient. The order balance can include cancellations, currency translation and revisions. A renewal can maintain a steady book, as can entirely new orders shipped immediately. The [forecast comparison](model.py) keeps recent factory sales separate so that dropping the balance tests what the order book adds beyond activity.

## Reproduce the inputs

From the repository root with Python 3.11 or later and curl available, use a new working directory outside the checkout.

```sh
WORK="$(mktemp -d)"
python -B -m studies.fit.yearahead.industry "$WORK/industry" "$WORK/industry.json" --capture
python -B -m studies.fit.yearahead.industry "$WORK/industry" "$WORK/industry.json"
python -B -m unittest studies.fit.yearahead.test_industry
```

The [release list and parser](industry.py) request only 114 dated tables. The second command reads cached copies and checks the ledger. The ledger in `industry/observations.json` records each issue, cutoff, reference month, publication day, URL, file hash, basis or classification and levels in C$ millions. Use a fresh directory for an independent capture. Raw web page hashes can vary because of scripts outside the tables. Two captures returned identical table contents and identical indicator files.

In all 57 manufacturing reports, orders less sales matched the change in unfilled orders within C$1 million using the previous month printed in that release. The [September 2019 table](https://www150.statcan.gc.ca/n1/daily-quotidien/190917/t001a-eng.htm) has an October footer. The input amounts also appear in the [September 17 PDF](https://www150.statcan.gc.ca/n1/daily-quotidien/190917/dq190917a-eng.pdf). This is a retrospective reconstruction from archived releases. A surviving web page cannot certify every byte originally displayed on publication day.
