# Trade and exchange rates

`trade.load` reads revised historical data. The release dates on these observations do not establish which values were available at the time.

| Key | Unit / definition | Coverage |
|---|---|---|
| `exports_real`, `gdp_real`, `equipment_real` | Millions of chained 2017 CAD, seasonally adjusted annual rates | 1996Q1–2019Q3, 95 quarters each |
| `exports_nominal`, `gdp_nominal`, `equipment_nominal` | Millions of current CAD, seasonally adjusted annual rates | Same |
| `export_share` | Nominal exports / nominal GDP, fraction | Same |
| `equipment_relative_price` | (Nominal equipment / real equipment) / (nominal GDP / real GDP), ratio | Same |
| `cad_per_usd` | CAD needed for one USD, arithmetic mean of the three published monthly average rates | 1995Q1–2019Q3, 99 quarters |


The machinery and equipment investment deflator includes domestic and imported equipment. It reflects composition and chained-index effects. We use nominal ratios and avoid adding chained-dollar components. Annual-rate levels need division by four for transactions within a quarter.

## Sources

- [Statistics Canada national accounts, 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401) supplies Canadian seasonally adjusted annual rates. The real and nominal vector pairs are 62305745/62305776 for exports, 62305752/62305783 for GDP and 62305737/62305768 for equipment. Unit code 81 means CAD and scalar 6 means millions.
- [Archived exchange rates, 10-10-0009-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1010000901) supplies vector 37426 from January 1995 through December 2016, with eight reported decimals.
- [Monthly exchange rates, 33-10-0163-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310016301) supplies vector 111666275 from January 2017 through September 2019, with four reported decimals. Both FX vectors use unit 81 and scalar 0.
- The [Bank of Canada methodology](https://www.bankofcanada.ca/rates/exchange/background-information-on-foreign-exchange-rates/) describes the change from noon rates to daily averages. We splice the published series without interpolation. The no-FX control removes the entire currency channel, including this measurement break.

See the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence) and [Bank of Canada terms](https://www.bankofcanada.ca/terms/). Keep original responses and capture receipts outside Git.

## Reproduction

```sh
../.venv/bin/python -B -m studies.fit.adaptive.trade ../adaptive-inputs/trade
../.venv/bin/python -B -m studies.fit.adaptive.trade ../adaptive-inputs/trade --offline
../.venv/bin/python -B -m unittest studies.fit.adaptive.test_trade -v
```


A new capture checks metadata before requesting bounded data. Offline replay verifies the original URL, request body, retrieval time, checksum, units, status, precision, frequency and exact coverage. Changing a real observation’s scalar from millions to units and updating its checksum still failed the semantic validation. Perturbing later values left the earlier signals and training basis unchanged.

| Response | SHA-256 |
|---|---|
| cubes | `d48850513025020d40b31e00782e6cc9de098b498af514b80eb1f417c7174b72` |
| vectors | `62a9b3eb92f783f88196f2a6555823c673c6c56beee4027339b9be254644debf` |
| levels | `8d49256fd0f9535d97c8382b546d4a4a0d1edec62cd8725384053666840a75fb` |
| fx_old | `b32bbcfd095702653da5edf55df3d976b304ddc06502e6aba2ff8178f8a82ebb` |
| fx_new | `1ea6811df66ab82e0485ae6006e97608b5032b0d1cdbd361804ac60c284770c4` |
