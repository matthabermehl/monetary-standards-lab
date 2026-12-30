# Observed housing markets

The opening rental vacancy inputs are the October 1996 shares for Toronto and Vancouver and the weighted average across covered Canadian census metropolitan areas. The model uses the aggregate including Toronto and Vancouver as a proxy for the remaining regions. Toronto and Oshawa have separate new home price indexes from December 2016. The opening measure describes vacancy in privately initiated rental row and apartment structures of three units and over. To the extent the simulation uses it for a broader dwelling stock, it is a proxy. Training contains quarterly observations from 1997Q1 through 2013Q4, plus the October 1996 opening observation. Development covers 2014Q1 through 2019Q3. The October rental survey ends in 2018 for development because October 2019 falls in 2019Q4. [Statistics Canada table 34-10-0130-01](https://doi.org/10.25318/3410013001-eng)

| Market | October 1996 vacancy | Median dwellings started per training quarter |
|---|---:|---:|
| Canada¹ | 4.3% | 41,199.5 |
| Toronto | 1.2% | 9,625 |
| Vancouver | 1.1% | 4,050 |

¹ Coverage for the Canadian vacancy rate is the metropolitan-area aggregate. The national starts series covers population centres with 10,000 people or more. The starts counts cover all dwelling types in the survey. They are flows at initiation and do not measure the number of completed dwellings or units available to rent. Census boundary changes affect historical comparability. [Statistics Canada table 34-10-0143-01](https://doi.org/10.25318/3410014301-eng)

## Development comparisons

| Market | New home prices, nominal | New home prices, real | Rent CPI, nominal | Rent CPI, real | Starts, trailing year | October vacancy, 2014 to 2018 |
|---|---:|---:|---:|---:|---:|---:|
| Canada | +7.93% | −1.08% | +6.11% | −2.74% | +15.96% | 2.8% to 2.2% |
| Toronto (Ontario rent CPI) | +14.98% | +3.72% | +8.70% | −0.82% | +20.91% | 1.6% to 1.1% |
| Vancouver (BC rent CPI) | +14.30% | +1.82% | +8.06% | −3.03% | +43.55% | 1.0% to 1.0% |

Price and rent growth compare July–September 2019 with October–December 2014. Each index is the arithmetic mean of the three published monthly values. Real growth divides the nominal growth factor by the all-items CPI growth factor at the geography of that index. The home price series includes the land and structure of new detached, semi-detached and row houses. The index excludes resales and condominiums, and the publisher links its pre-December-2016 values to the preceding index. The CPI observations are unadjusted, so seasonal differences can contribute to changes between the two endpoint quarters. Starts compare the four quarters ending 2014Q4 with the four ending 2019Q3, summing original monthly counts. [New housing price index](https://doi.org/10.25318/1810020501-eng) · [December 2014 NHPI release and coverage](https://www150.statcan.gc.ca/n1/daily-quotidien/150212/dq150212b-eng.htm) · [Consumer Price Index](https://doi.org/10.25318/1810000401-eng)

Ontario and BC are provincial proxies because the monthly table has no published rent vectors for Toronto or Vancouver. The rent CPI measures rent paid by tenants. Local asking rents for new leases may move differently. The development interval crosses Statistics Canada's January 2019 change to a hedonic rent methodology. These comparisons describe observed growth and do not enter training or parameter selection. [Statistics Canada rent index methodology](https://www150.statcan.gc.ca/n1/pub/62f0014m/62f0014m2019002-eng.htm)

## Reproduction and vintage

Capture and replay in private folders outside the checkout.

```sh
../.venv/bin/python -B -m studies.fit.housing.observed ../housing-inputs/observed
../.venv/bin/python -B -m studies.fit.housing.observed ../housing-inputs/observed --offline
../.venv/bin/python -B -m studies.fit.housing.observed ../housing-recapture/observed
../.venv/bin/python -B -m unittest studies.fit.housing.test_observed
```

`load(folder)` returns `training` and `development` with one entry per market under `markets`, along with series metadata and fingerprints for each response. Growth and vacancy are ratios, so 1.2% is represented by 0.012. The loader checks the product, labels, coordinate, vector, frequency, scalar factor, unit, reference dates, observation flags and stored request and response fingerprints. The annual API encodes the range key in January and the actual survey reference month in October. The loader validates both.

The WDS timestamps identify the current table releases and the date attached to each endpoint observation in that vintage. December 2013 CPI and NHPI originally appeared January 24 and February 13, 2014. September 2019 CPI and NHPI originally appeared October 16 and November 14, 2019. The current WDS responses attach later timestamps to these observations, including May 18, 2001 for the October 1996 vacancy. The starts table also reports corrections to the historical series in 2026. Use the inputs as retrospective observations with a reference-date cutoff. The loader does not establish what data were available to agents at a historical decision date. [December 2013 CPI](https://www150.statcan.gc.ca/n1/daily-quotidien/140124/dq140124a-eng.htm) · [December 2013 NHPI](https://www150.statcan.gc.ca/n1/daily-quotidien/140213/dq140213a-eng.htm) · [September 2019 CPI](https://www150.statcan.gc.ca/n1/daily-quotidien/191016/dq191016a-eng.htm) · [September 2019 NHPI](https://www150.statcan.gc.ca/n1/daily-quotidien/191114/dq191114b-eng.htm) · [Starts table corrections](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3410014301)
