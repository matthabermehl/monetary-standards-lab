# Canadian expenditure shares in the November 2014 release

This cross-check puts model expenditure shares alongside the 1997 Q1–2014 Q3 history in one Canadian release. Each component and GDP at market prices are in millions of current Canadian dollars, seasonally adjusted at annual rates. The annualization cancels within each quarter's ratio. The opening and closing observations are 1997 Q1 and 2014 Q3. The period mean gives each of the 71 quarterly ratios equal weight.

Fixed investment is total gross fixed capital formation, including general government and non-profit investment. Government consumption is general governments' final consumption expenditure. The residual is GDP less household consumption, gross fixed capital formation and government consumption, divided by GDP. It includes net exports, inventory investment, final consumption of non-profit institutions serving households and the statistical discrepancy, with possible rounding differences. These are nominal expenditure shares for interpreting the model's composition. Model categories may cover a different set of expenditures.

## Reproduce

From the repository root, create a new private cache with the first command and reproduce the result offline with the second. The live command requests levels only for the four selected release members and 71 reference quarters. The historical vintage is identified by the release dimension in the metadata. The WDS timestamp dates later dissemination of the vintage table.

```sh
scratch=$(mktemp -d)
python3 -B -m studies.fit.shares.nominal "$scratch/shares" --live
python3 -B -m studies.fit.shares.nominal "$scratch/shares"
python3 -B -m unittest discover -s studies/fit/shares -v
```

For programmatic replay, pass the cache path to `studies.fit.shares.nominal.summary(Path(...))`. The returned fractions can be multiplied by 100 for percentage shares. The cache keeps the exact request identity, response hashes and UTC retrieval times. The archived release provides a contemporaneous check on the vintage date and the closing quarter's nominal GDP. [The Daily, November 28, 2014](https://www150.statcan.gc.ca/n1/daily-quotidien/141128/dq141128a-eng.htm) · [Release tables, p. 8](https://www150.statcan.gc.ca/n1/daily-quotidien/141128/dq141128a-eng.pdf#page=8)

Adapted from Statistics Canada, Vintages of releases of gross domestic product, expenditure-based, table 36-10-0431-01, November 28, 2014 vintage. This does not constitute an endorsement by Statistics Canada of this product. [Source table](https://doi.org/10.25318/3610043101-eng) · [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Web Data Service](https://www.statcan.gc.ca/en/developers/wds/user-guide)
