# Federal and provincial historical input panel

The panel uses official Statistics Canada Web Data Service (WDS) series, with a
separate request for each study window. `sources.py` declares all 50 exact vector
identities, coordinates, labels, frequencies and units. `load_inputs(directory,
split="training")` returns nominal Canadian dollars as `Decimal`, indexed by
series name and reference quarter. The table below gives selected converted values. Raw responses and the full
observation panel stay outside the repository.

The inclusive training window is 1997Q1–2013Q4 (68 quarters, 3,400 observations).
The separately requested retrospective window is 2014Q1–2019Q3 (23 quarters,
1,150 observations). No quarterly observation after 2019Q3 is requested. These
are **revised historical observations**. Publisher release dates can postdate the reference window. They cannot
establish the information available to a historical agent.

## Sources and units

- [36-10-0477-01, Revenue, expenditure and budgetary balance — General governments](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047701):
  Seasonally adjusted Canadian annual rates cover federal general government (level
  2) or provincial and territorial general governments (level 3). Capture revenue,
  taxes on incomes, taxes on production/imports, expenditure, final expenditure,
  household current transfers, current transfers to governments, capital transfers,
  debt interest, fiscal balance, consumption of fixed capital, nonfinancial capital
  acquisition, fixed capital and net lending. Capture federal current grants to
  provinces and territories, and the matching provincial receipts from federal
  government. Published CAD millions at annual rates become quarterly CAD by
  multiplication by 1,000,000 and division by four. These are adjusted quarterly
  equivalents, not unadjusted cash disbursements.
- [36-10-0580-01, National Balance Sheet Accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610058001):
  Canada, federal general government sector 29 or provincial and territorial
  general governments sector 31. Separate market and book values cover
  total financial liabilities (category 50), debt securities (55), short-term
  paper (57 federal / 58 provincial), government bonds (62 federal / 63
  provincial), and fixed assets (107). Published CAD millions become CAD by
  multiplication by 1,000,000. **Stocks are not divided by four.** Bond categories
  are on the liability side, unlike the asset-side categories 26/27. Government
  business enterprises are separate sectors and are not included as issuers.

The provincial aggregate includes territories and is a general-government sector,
not simply ten provincial treasury accounts. Federal plus provincial accounts do
not exhaust general government: local and Indigenous governments and social
security funds remain separate. Bilateral grants must be removed when adding
these two tiers' revenue and spending. They cancel exactly in every captured
quarter. Issuer bond liabilities are not consolidated across holders. The panel
therefore does not claim that the sum of bond stocks equals consolidated Canadian
general-government debt. It does not supply creditor ownership, maturity buckets,
or a principal repayment calendar.

## Opening anchors and interpretation

Selected training observations below are in CAD billions. A reference quarter's
balance-sheet stock is its **quarter-end stock**. Thus 1997Q1 can anchor a model
initialized at that quarter's close. It is not an observed 1997Q1 opening stock.
No 1996Q4 data was fetched. A simulation starting at the beginning of 1997Q1 must
state that timing approximation or separately authorize a preceding-quarter anchor.

| Series | 1997Q1 | 2013Q4 |
|---|---:|---:|
| Federal book government bonds | 333.676 | 500.621 |
| Provincial/territorial book government bonds | 266.832 | 591.582 |
| Federal market government bonds | 367.139 | 532.764 |
| Provincial/territorial market government bonds | 300.460 | 643.506 |
| Federal book debt securities | 477.512 | 674.406 |
| Provincial/territorial book debt securities | 279.291 | 653.076 |
| Federal book total financial liabilities | 655.577 | 941.630 |
| Provincial/territorial book total financial liabilities | 425.949 | 961.228 |
| Federal quarterly debt interest | 10.963 | 6.341 |
| Provincial/territorial quarterly debt interest | 6.670 | 8.272 |
| Federal quarterly revenue | 40.453 | 67.298 |
| Provincial/territorial quarterly revenue | 46.361 | 100.021 |
| Federal grants paid = provincial receipts, quarterly | 6.869 | 18.147 |

The 1997Q1 book bond split is 55.566% federal / 44.434% provincial and territorial
(rounding to three decimals). This split applies only to the selected instrument. The government bond categories can include savings bonds.
This panel does not label them all marketable bonds. Book values cannot identify contractual face values. Debt interest covers debt
beyond this particular bond category, so interest divided by these bonds is not
an identified coupon or marginal financing rate. Use the debt-security denominator
only with the same explicit coverage caveat.

In 1997Q1 provincial book debt securities exceed provincial government bonds plus
short-term paper by CAD 0.823 billion (CAD 3.794 billion in 2013Q4). Other debt
security categories are therefore material. No balancing residual is silently
added to government bonds. Federal book debt securities equal the selected bonds
plus short-term paper throughout training. This observed equality is not imposed
on provincial accounts.

## Negative federal capital observations

The federal fixed capital series has two negative quarterly values in the retrospective window. They are −$3.166 billion in 2014 Q2 and −$7 million in 2019 Q2 after removing annualization. Both remain in the data. The first affects the annual bridge comparison, the second affects the 19-quarter comparison. Simulated project deliveries have a lower bound of zero. The source alone cannot identify the cause or establish that the difference represents missed construction.

## Reproduction and verification

Run the following from the repository root with Python 3.11 or later.

```sh
python3.12 -B -m unittest studies.fit.fiscal.test_sources -v
python3.12 -B -m studies.fit.fiscal.sources ../fiscal-inputs/government --capture --split training --split retrospective
python3.12 -B -m studies.fit.fiscal.sources ../fiscal-recapture/government --capture --split training --split retrospective
python3.12 -B -m studies.fit.fiscal.sources ../fiscal-inputs/government --split training --split retrospective
```

Capture requires a fresh directory outside the repository. Each request receipt
records its complete URL, POST body when applicable, response SHA-256 and UTC
retrieval time. Loading rechecks those receipts, source metadata, full reference
coverage, unique observations, valid release chronology, public security level,
finite numeric values and unit conversions. It then checks every quarter's
revenue minus expenditure equals fiscal balance, fiscal balance plus depreciation
minus nonfinancial capital acquisition equals net lending, and bilateral grants
cancel. These identities matched exactly for both windows in both captures.

Two fresh official captures were completed on 2026-12-30. They contain identical
parsed values across all 4,550 observations. The offline tests passed (five tests),
including deliberate unit, duplicate-quarter, future-quarter, nonfinite-value,
fiscal-balance, net-lending and grant-cancellation violations. Before implementation
the test entrypoint failed because `sources.py` was absent. This establishes source
capture and accounting consistency. It does not pass historical model fit G01.

[Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

> Adapted from Statistics Canada, tables 36-10-0477-01 and 36-10-0580-01, reference periods 1997Q1 to 2019Q3, accessed December 30, 2026. This does not constitute an endorsement by Statistics Canada of this product.
