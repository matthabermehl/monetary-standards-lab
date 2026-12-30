# Funded trade and floating CAD

The fiat backtest combines one import basket and three foreign export orders. Energy includes crude oil and bitumen, refined petroleum products, and other energy products. Other exports aggregate the remaining goods and services. Education and student living services have a distinct order and are included in the non-energy export total. All exports settle at the domestic producer quote after domestic suppliers ration their available lots.

## Training scales and external inputs

The calibration uses simple means of quarterly nominal ratios from 1997Q1 through 2013Q4. National-account amounts are annualized. Convert them to quarterly values before comparing them with the quarterly sum of monthly merchandise values. Revised Canadian outcomes enter only the training ratios.

| Quantity | Training mean | Source |
|---|---:|---|
| Goods and services exports / GDP | 35.90% | National accounts |
| Goods and services imports / GDP | 33.88% | National accounts |
| Goods and services imports / household consumption | 62.40% | National accounts |
| Energy merchandise exports / goods and services exports | 14.28% | Merchandise trade and national accounts |
| Crude and refined petroleum / goods and services exports | 8.56% | Merchandise trade and national accounts |
| Crude and refined petroleum / energy exports | 56.80% | Merchandise trade |
| CAD per USD | 1.25517 | Three-month mean of monthly quotes |

The model settles all imports through resident goods budgets at the aggregate M/C scale. The numerator includes capital and intermediate imports. The ratio is a modelling proxy for pooled domestic import settlement. Domestic household purchases therefore retain about 38% of their nominal budget at the reference relative price. Capital and intermediate uses of imports, household-specific import propensities, imported public procurement and Canadian import price composition would require dedicated flows and data.

- [Statistics Canada Table 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401) supplies household spending, exports, positive imports and GDP. Vectors 62305755, 62305776, 62305779 and 62305783 are in millions of current CAD, seasonally adjusted at annual rates.
- [Statistics Canada Table 12-10-0163-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210016301) supplies energy, crude oil and crude bitumen, and refined petroleum energy exports in vectors 1566911351, 1566911352 and 1566911363. They are in millions of current CAD, monthly, seasonally adjusted, on a balance-of-payments basis. The energy training share compares national accounts with a related merchandise measure. It approximates the composition of the national accounts export total.
- [Statistics Canada Table 10-10-0009-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1010000901) supplies CAD per USD vector 37426 through December 2016. [Statistics Canada Table 33-10-0163-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310016301) supplies vector 111666275 from January 2017. The splice crosses the change from noon quotes to daily averages. [Bank of Canada FX methodology](https://www.bankofcanada.ca/rates/exchange/background-information-on-foreign-exchange-rates/)
- U.S. Bureau of Economic Analysis supplies quarterly U.S. real GDP in chained 2017 dollars at seasonally adjusted annual rates and the U.S. implicit GDP deflator with 2017 equal to 100. Both series are listed as public domain with citation requested. U.S. GDP proxies foreign demand. The GDP deflator proxies broad USD costs. [GDPC1 via FRED](https://fred.stlouisfed.org/series/GDPC1) · [GDPDEF via FRED](https://fred.stlouisfed.org/series/GDPDEF)
- The existing WTI capture supplies Cushing spot prices in USD per barrel. See [investment prices](../investment/README.md).

## Orders, exchange rate and settlement

The model reads foreign GDP growth, oil prices, the USD deflator and observed CAD/USD through the previous reference quarter. 1997Q1 supplies the first transition to 1997Q2. The US demand index applies a coefficient of two to the difference between the latest four-quarter US real GDP log growth and its training mean. The oil index divides the geometric mean of the latest four available WTI quarters by the geometric mean from training. The imported USD price scales its opening reference with the US deflator relative to 1997Q1. Observations are from revised releases. Dates establish a reference-period lag and do not establish real-time availability.

The floating log CAD/USD quote combines 65% of its previous value and 35% of the lagged observed benchmark. It subtracts 0.10 times previous realized nominal net exports divided by domestic quote times potential lots and 0.02 times the log oil index. The constant parameters are scenario assumptions. Fixing FX holds CAD/USD at the training mean while retaining the USD import price path. Fixing the commodity response sets the model oil index to one in the energy order and exchange rate equations. Observed foreign activity and the exchange benchmark remain scenario inputs, including any commodity effects reflected in those data.

The standalone quote converts the USD import basket to CAD ticks. The integrated reference uses 25% of that quote and 75% of the local producer quote, rounded to a positive whole tick. This partial pass-through is assumed. A sensitivity uses the full foreign quote. A substitution elasticity of 1.5 shifts spending between imports and resident production as their relative prices change. Each household group buys only whole import lots with its allocated ticks, then orders domestic whole lots from its remaining budget. Firms receive resident orders and sell fulfilled exports at the domestic quote.

Baseline export demand scales with the economy's simulated lot potential. For energy, the petroleum mixture responds to the oil index to the power 0.5 and the other energy mixture to the power 0.2. An increase in foreign demand raises energy orders with power 0.75 and other goods and services with power one. CAD depreciation raises energy, other and student orders with powers 0.35, 0.7 and 0.35 respectively. The student service order reduces the residual non-energy order since it is already within the broad reference scale. The export elasticities describe conditional behaviour and have not been estimated from historical trade flows.

The outside buyer holds a finite deposit in CAD. Government bond settlement first credits maturing principal and interest and debits new purchases. Current import receipts then enter the account. If the balance cannot support all desired exports at the domestic quote, it funds whole export lots proportionally with largest remainders. Domestic capacity limits actual sales independently. Unfilled foreign orders leave their funds in the deposit. The foreign property portfolio remains a separate deposit. A sensitivity holds back 10% of current import receipts until the next quarter. That leaves eligible cash for the next auction, funded by fewer same-quarter exports when the spending constraint binds. The following identity starts with the previous quarter's closing balance.

```text
net foreign bond receipts = maturing principal + interest − new foreign purchases of government bonds
closing foreign trade cash = opening foreign trade cash + net foreign bond receipts
                             + import spending − export receipts
```

Resident consumption includes imported lots at the actual import quote, and the same quantity and price enter the import subtraction in expenditure GDP. A larger import purchase alone therefore changes measured consumption and the foreign deposit. It does not add to domestic GDP. Export receipts enter GDP once when Canadian suppliers make delivery.

This is a conditional floating exchange-rate rule without a separate USD ledger, a market for foreign claims or general international banking. The model can accumulate substantial foreign balances when imports exceed the actual export fills. It can also ration exports when local-currency deposits run dry. Foreign GDP, FX, ancillary oil and US prices are external to the Canadian economy in the replay. Neither the settlement checks nor the training ratios establish a forecast of trade flows.

## Reproduction

Keep captures outside the repository under the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence) and cite BEA and FRED for the US benchmark. Fetch the two BEA series in separate bounded requests, then verify their date sets strictly. The Canadian loader rejects releases dated before the last day of the reference month or quarter. The FRED files provide observation dates alone.

```sh
python3 -B -m studies.fit.public.trade_data ../public-inputs/trade
python3 -B -m studies.fit.public.trade_data ../public-recapture/trade
python3 -B -m studies.fit.public.trade_data ../public-inputs/trade --offline
python3 -B -m unittest studies.fit.public.test_trade studies.fit.public.test_trade_data studies.fit.adaptive.test_trade -v
```

Both publisher captures had identical observation content and response fingerprints. Canadian outcomes and energy composition had 68 quarters each. CAD/USD, GDP and the USD deflator had 99 quarters each from 1995Q1 to 2019Q3. The development transition to 2019Q3 uses external prices and demand through 2019Q2.

| Response | SHA-256 |
|---|---|
| Canadian metadata | `c13702921c22b2f8e44203d1db65d3810d5a9f392d613201873d8b48e86cad9c` |
| Canadian vectors | `e565f5c7c13d1a94b32c56cad89908ede3a5235630ea2df681f83db95ac671c4` |
| National accounts | `4bd0f5d10435b131caa8a940900df079728d5690cd60bcb2773917c50fde2dc5` |
| Energy products | `0967d3564ad1d62a0c854af07d12f7c8726d9c21f1effd0075c049a18b97283b` |
| Earlier FX | `b32bbcfd095702653da5edf55df3d976b304ddc06502e6aba2ff8178f8a82ebb` |
| Later FX | `1ea6811df66ab82e0485ae6006e97608b5032b0d1cdbd361804ac60c284770c4` |
| US real GDP | `8548f8051a1b403dd72a56343df08d4a25abe922c1be511e059d094561008c1a` |
| US GDP deflator | `f88da99125a7490363e93662e95943b01d2eda5df24d4cb0c971e7145804096f` |

In a component replay with the observed foreign path and fixed hypothetical resident orders of 580,000 budget lots per quarter, export fills used all funded orders. The backtest’s supplier and public-debt paths are outside this component check. The foreign trade deposit approached zero in at least one quarter and remained nonnegative through all 90 transitions. From 2014Q4 to 2015Q4 simulated energy orders fell from 65,194 to 54,377 lots as the lagged WTI indicator fell. The simulated CAD per USD quote rose from 1.043 to 1.198 and imported lots fell from 458,133 to 393,894 over the same two dates. Nominal settlement reconciled to the tick each quarter.
