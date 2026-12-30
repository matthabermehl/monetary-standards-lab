# Canadian government study inputs

These national Statistics Canada series support measurement of government and business labour, public capital spending, transfers, debt and government value added. They use revised publisher series captured on December 30, 2026. The bounds apply to reference periods. The series cannot support a historical real-time or first-release claim.

| Source | Input series | Normalized units |
| --- | --- | --- |
| [Statistics Canada table 36-10-0480-01](https://doi.org/10.25318/3610048001-eng) | Each of `economy`, `business`, `nonbusiness`, `government`, `education`, `health`, `federal`, `provincial`, and `local` has `jobs`, `hours`, `compensation`, `nominal_value_added`, and `real_value_added` keys, such as `government_hours`. | Annual average jobs, annual hours, annual current CAD, and annual chained 2017 CAD for real value added. |
| [Statistics Canada table 36-10-0489-01](https://doi.org/10.25318/3610048901-eng) | `government_admin_wages`, `government_admin_paid_compensation` | Annual current CAD. |
| [Statistics Canada table 36-10-0104-01](https://doi.org/10.25318/3610010401-eng) | `government_consumption_nominal`, `government_consumption_real`, `government_investment_nominal`, `government_investment_real`, `gdp_nominal`, `gdp_real` | Seasonally adjusted quarterly flows in current or chained 2017 CAD. |
| [Statistics Canada table 36-10-0477-01](https://doi.org/10.25318/3610047701-eng) | General government revenue, expenditure, current household transfers, interest on debt, balance, depreciation and net lending. Federal EI, OAS, family allowances and child benefits, local social assistance, and CPP and QPP transfers to households. Fiscal keys use the `government_` prefix. | Seasonally adjusted quarterly flows in current CAD. |
| [Statistics Canada table 36-10-0467-01](https://doi.org/10.25318/3610046701-eng) | `government_gross_debt` | Quarterly stock in current CAD. |
| [Statistics Canada table 38-10-0237-01](https://doi.org/10.25318/3810023701-eng) | `government_gross_debt_percent_gdp`, `government_net_liabilities_percent_gdp` | Published percent of GDP, in percentage points. |

The WDS cube and vector metadata identify exact country, classification, denominator, adjustment and price-basis labels. The vector IDs and expected unit codes are in [sources.py](sources.py). Annual hours and monetary figures use an embedded thousands unit in WDS even when the separate scalar code is zero. Quarterly flow series are received as millions of CAD at a seasonally adjusted annual rate and divided by four after rescaling to CAD. The debt stock and debt ratios retain their published quarterly bases.

Training covers 1997–2013 annual and 1997Q1–2013Q4 quarterly. Retrospective comparison covers 2014–2018 annual and 2014Q1–2019Q3 quarterly. Full-year 2019 labour observations include Q4, so annual inputs end in 2018. Data are fetched and stored separately by split and frequency. Training is the default for the Python loader and command line. Canada Child Benefit observations before 2016Q3 carry the publisher's unavailable status and are represented by `None`. The loader requires usable published values in all other required cells.

## Interpretation

- Statistics Canada marks the titles of both annual labour tables, 36-10-0480-01 and 36-10-0489-01, as inactive. Their historical series cover the study windows. The opening shares use the full 1997 year and are retrospective calibration inputs.
- Non-business activity includes both government and non-profit institutions serving households. In 1997, subtracting government from non-business activity leaves 2.37% of economy-wide hours and 2.60% of jobs. The share outside government therefore includes this nonmarket residual alongside the business sector. A person can hold several jobs. The investment comparison uses employed people from the Labour Force Survey, averaged across the same four quarters as investment.
- Government and business are institutional categories in the labour accounts. The government service breakdown uses government education, government health, federal services, provincial and territorial services, and local, municipal and Indigenous services. Statistics Canada identifies a 2013 classification break for some health services formerly included in provincial and territorial government services. Changes in these two components around 2013 therefore need care. Industry 91 public administration wages and compensation provide a wage-share benchmark for that industry. Applying its ratio to the full government sector, including government health and education, is a modelling assumption. [Labour productivity measurement at Statistics Canada](https://www150.statcan.gc.ca/n1/pub/13-605-x/2024001/article/00003-eng.htm)
- Government real value added measures output in the national accounts. Government final consumption measures expenditure and can contain goods and services purchased from market producers and supplied to households. A residual formed by subtracting aggregate labour compensation and consumption of fixed capital from final consumption is an accounting proxy for operating inputs. Its use as a procurement estimate requires an assumption about the correspondence between the labour and expenditure accounts. Treat real chained aggregates as separate series and use independently computed growth or price-adjustment measures as required. [GDP expenditure table](https://doi.org/10.25318/3610010401-eng)
- Transfers to households already include component programs. `government_cpp` and `government_qpp` identify the two plan sectors' current transfers to households and `government_oas` identifies federal Old Age Security. EI is federal and local social assistance covers the local government series only. Published family and child measures reflect programs active at different dates. Use the separately identified federal family allowance, Child Tax Benefit, Universal Childcare Benefit, Child Tax Credit and Canada Child Benefit with attention to program dates and overlap. The remaining aggregate transfers include other programs and jurisdictions. [General government fiscal table](https://doi.org/10.25318/3610047701-eng)

## Acquire and verify

Run from the repository root with Python 3.11 or later. Capture requires `curl` and network access to the [Statistics Canada Web Data Service](https://www.statcan.gc.ca/en/developers/wds/user-guide). Pass a fresh cache directory outside the repository for each new capture.

```sh
python3 -B -m studies.fit.public.sources ../public-inputs/government --capture --split training --split retrospective
python3 -B -m studies.fit.public.sources ../public-inputs/government --split training --split retrospective
python3 -B -m unittest studies.fit.public.test_sources -v
```

`load_inputs(directory, split="training")` returns a dictionary keyed by series name, then by period. Annual keys are `YYYY` and quarterly keys are `YYYY-Qn`. Values are `Decimal` in the units above, with the explicit missing-value exception. The capture manifest records URLs, POST bodies, hashes of exact publisher bytes and UTC retrieval timestamps. Offline verification checks the recorded request, raw hash, expected cube and vector metadata, exact period coverage, scaling, observation statuses and duplicate references. It rejects a release date earlier than the final calendar day of the reference quarter or year.

The first capture and independent recapture provided identical normalized observations for 73 series. Training provided 799 annual and 1,768 quarterly rows. Retrospective provided 235 annual and 598 quarterly rows. All four raw observation responses were byte-identical on recapture. WDS returned the same series metadata records in a different order. SHA-256 hashes are per response and accompany each external cache.

Source archives and manifests travel with the private input cache under the repository's source-archive rules. Attribution for derived artifacts follows the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).

> Adapted from Statistics Canada, tables 36-10-0480-01, 36-10-0489-01, 36-10-0104-01, 36-10-0477-01, 36-10-0467-01 and 38-10-0237-01, reference periods 1997 to 2019Q3, accessed December 30, 2026. This does not constitute an endorsement by Statistics Canada of this product.
