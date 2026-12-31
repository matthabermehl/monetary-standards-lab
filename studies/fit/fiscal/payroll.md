# Check the payroll tax base against Canadian receipts

The model collects a reduced-form labour tax at 32% of private market payroll before its activity adjustment. The adjustment adds 0.25 percentage points to the rate per percentage point increase in the previous quarter's production relative to potential, with rates confined to 30–36%. The model also levies prior dividends and collects separately from public workers and on an approximation of spending. This diagnostic checks the scale of the payroll assumption without refitting it.

Use [Statistics Canada table 36-10-0477-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047701) for general-government household income taxes (vector 62425531) and social-insurance contributions (62425536). Federal and provincial/territorial household income taxes use vectors 62425575 and 62425708. Household income taxes exclude corporate and nonresident income tax lines. Multiply millions by one million, divide seasonally adjusted annual rates by four, then sum four quarters. The denominator is current-dollar annual all-industry compensation for all jobs from [table 36-10-0480-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610048001), inherited from [the public study's source archive](../public/sources.md). For scale, compare the business-sector compensation subtotal from the same table. Annual real GDP growth compares the four-quarter aggregates from [table 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401).

## Descriptive results

| 1997–2013 ratio | Annual mean | Annual range |
|---|---:|---:|
| Household income taxes / all-industry compensation | 22.79% | 20.47–25.24% |
| Social contributions / all-industry compensation | 8.69% | 8.39–9.14% |
| Both / all-industry compensation | 31.48% | 29.00–33.63% |
| Both / business-sector compensation, mismatched scope | 41.76% | 39.36–44.41% |
| Federal share of federal plus provincial household income tax | 60.90% | 59.56–63.25% |

The broad ratio fell from 31.28% in 2008 to 30.24% in 2009 as annual real GDP contracted 2.92%. It fell again to 29.00% in 2010 while GDP grew 3.09%. Over 16 annual changes the combined ratio increased by an estimated 0.10 percentage points per point of contemporaneous GDP growth in a simple regression (correlation 0.27). This association mixes changes in policy, income composition and the cycle. The model's response uses a lagged output gap, a different predictor.

The apparent closeness of 31.48% to the model's 32% has limited evidentiary value. The receipts include public and private households, tax on some income outside wages, and both employer and employee contributions. Compensation also differs from take-home cash wages. The 41.76% figure illustrates the mechanical inflation from assigning the same receipts to a business-only base. It is not an alternative estimate of the private payroll rate. Federal household income taxes were 60.21% of the two tiers' annual total in 1997. The allocation in the model differs by using the first quarter's broader income taxes, including taxes from corporations and nonresidents.

## Reproduce

Use a fresh cache outside the repository. The last argument names the existing public study's government archive. The first run uses official network access. The offline invocation checks the same series metadata, dated bounds, unit conversion, public status and recorded response hashes. Two independent captures produced identical observation bytes and all 17 annual ratios agreed with independently recaptured public-study inputs. These are revised values from training reference periods.

```sh
python3 -B -m studies.fit.fiscal.payroll "$scratch/payroll" "$public/government" --capture
python3 -B -m studies.fit.fiscal.payroll "$scratch/payroll" "$public/government"
python3 -B -m unittest studies.fit.fiscal.test_payroll -v
```

Adapted from Statistics Canada, tables 36-10-0477-01, 36-10-0480-01 and 36-10-0104-01, reference periods 1997–2013, accessed December 30, 2026. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
