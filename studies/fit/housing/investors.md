# If money holds its value, do foreign investors still want homes?

**In this experiment, sharing a deflationary outlook reduces the share of overseas savings held in property. Almost eliminating property demand requires another assumption.** When the model also removes a separate preference for holding real estate, the remaining rents and expected appreciation seldom justify buying. The magnitude is governed by the assumed preference, trend extrapolation and available funds. These inputs are uncalibrated.

A Canadian property can supply rent or appreciate even if the investor expects money to gain purchasing power. The [decision rule](portfolio.md) weighs all three incentives. The outside case fixes foreign expected annual inflation at +2%. The shared case lets investors adopt the local, evolving forecast. Both cases use the same unit of account and the same credit and housing rules. This is a model of a Canadian economy with an outside investor. It cannot reproduce global production, currency conversion, the sources of capital, or any particular motive for moving wealth.

## Portfolios and housing supply

Each column below gives a mean across 128 matched Bitcoin histories. Portfolio shares average the fraction of overseas investor wealth held in property over 19 quarters. Ownership columns give the investor's fraction of actual completed lots at the 2019 Q3 close. The last two columns measure cumulative national changes in consumption-basket units since 2014 Q4. Values rounded to zero can include trades during the interval.

| Uniform shocks | Portfolio in property | Canadian homes owned | Vancouver homes owned | Real home price growth | Real rent growth |
|---|---:|---:|---:|---:|---:|
| Immediate trades, outside outlook | 22.05% | 0.352% | 1.84% | +2.17% | +3.02% |
| Immediate, shared | 16.90% | 0.271% | 1.64% | +2.13% | +3.03% |
| Immediate, shared without preference | 0.016% | 0% | 0% | +2.36% | +3.51% |
| Gradual trades, outside outlook | 19.08% | 0.491% | 2.50% | +2.22% | +3.20% |
| Gradual, shared | 13.64% | 0.359% | 1.84% | +2.28% | +3.26% |
| Gradual, shared without preference | 0.014% | 0.0004% | 0.002% | +2.34% | +3.51% |

Under downturn shocks, immediate adjustment gives portfolio shares of 22.53%, 17.26% and 0.022%. Gradual adjustment gives 19.64%, 14.16% and 0.018%. The preference is seven percentage points in a return score, not seven percentage points of holdings. The no-preference case leaves investors free to buy. In uniform Bitcoin with immediate adjustment they buy and sell a mean 216 lots each way even though they end with none.

The effect on housing costs is less clear. Lower investor bids reduce direct pressure on land but can also reduce starts. When the preference disappears under shared expectations and immediate adjustment, uniform Bitcoin histories complete 8,869 fewer lots on average and end with a shortage larger by 3,160. Real rent growth rises in 115 of 128 histories by an average of 0.48 points across the full sample. Real house price growth falls in 66 of 128, yet the average change is **+0.24 points**. The slower response also raises mean rent growth by 0.25 points. In this model occupancy and supply drive rents. The output cannot establish that foreign purchases reduce actual rents.

A growth rate also depends on where the series started. Vancouver's real home price growth under immediate adjustment falls from +2.55% to +1.32% when removing the preference. The closing index actually rises from 136.66 to 136.87 on the common 1997 base. The scenarios had already diverged by 2014.

## Trading speed changes the result

The first rule tries to reach the target allocation in a single quarter. Quarterly price changes inform the next target and earlier net transactions move the land quote with a lag. That feedback can generate alternating purchases and sales. In uniform Bitcoin with an outside outlook, overseas investors buy 98,212 lots and sell 98,133 on average over 19 quarters. Under shared expectations they buy 98,885 and sell 98,935. Gross purchases alone would give a misleading account of the lower ending holdings.

A [supplemental comparison](trading.py) requests a quarter of each target gap per period for both investor groups. This closes roughly 68% of a fixed gap over a year before rounding and other constraints. It was added after seeing the first trading paths. It uses the original fiat selection and identical 128 worlds per law and arm, with no refitting. With the outside outlook, gross Bitcoin foreign purchases fall to 7,410 lots and sales to 1,607. The direction of the portfolio response to expectations survives, while turnover and endpoint ownership change substantially.

An independent probe of uniform reference worlds 143001, 143056 and 143128 found that Vancouver foreign trades reversed sign on all 18 adjacent pairs in each immediate path. With gradual adjustment the reversal counts were 11, 11 and 10 in fiat and 9, 7 and 7 in Bitcoin. The standard deviation of quarterly real Vancouver home price growth fell from 8.66–8.99 points to 0.28–0.41 points in those three Bitcoin paths. The full reports contain aggregate trade legs, so these reversal counts apply only to the inspected histories.

## What happens under much larger external funding?

Raise the share of the remaining higher-group purchase budget spent on investor-supplied imports from 0.25% to 2.5%. The investor receives the proceeds and can hold deposits or buy title. This changes domestic orders and the location of purchasing power at the same time. The foreign account can accumulate money without spending it back into the domestic economy. There is no modeled rest-of-world demand for Canadian goods beyond the separate education account.

| Bank failures out of 128 | Fiat, uniform | Bitcoin, uniform | Fiat, downturn | Bitcoin, downturn |
|---|---:|---:|---:|---:|
| Immediate, outside | 2 | 0 | 2 | 0 |
| Immediate, shared | 3 | 0 | 3 | 0 |
| Gradual, outside | 0 | 13 | 0 | 2 |
| Gradual, shared | 0 | 91 | 0 | 93 |

The fixed-base twin follows Bitcoin exactly. The report withholds estimates for each incomplete arm and comparisons requiring it. The counts are conditional stress outcomes. Neither trading speed is estimated from transactions. The reversal precludes a credible ranking of bank safety.

**Fiat, uniform world 143073.** At the original trading speed, in 2015 Q1 under the outside outlook, resident purchases of titles from investors absorb 159.00 billion of 165.63 billion available monetary ticks. Remaining cash buys 3,750 imported lots and no locally produced goods for the higher group. Corporate cash falls to 4.77 billion ticks. Nine firms miss service the next quarter. Unrecovered business principal of 1,803.66 billion exceeds bank equity of 268.74 billion. Mortgage losses are zero. The rule gives property transactions priority over household purchases.

**Bitcoin, uniform world 143001.** With shared beliefs and immediate adjustment, repeated purchases at high quotes and sales at low quotes return cash to domestic sellers. Through 2018 Q4 overseas net payments for title total 535.42 billion ticks. With gradual adjustment the total falls to 113.18 billion. The foreign account holds 92.21% of deposits against 43.11% under immediate adjustment. In the gradual path, five businesses default in 2019 Q1. Their principal losses of 327.39 billion exceed the same 268.74 billion of bank equity. This is a failure of credit after a domestic spending contraction, even though the initiating scenario concerns money and property.

The next useful test would introduce external purchases of multiple Canadian exports and compare the investor buyback rule with a consumption reserve and measured turnover costs. Without those checks a bank failure can reflect how the outside account traps deposits, or how rapid trading releases them. The results do not identify actual Canadian foreign ownership, illegal activity or the consequences of global Bitcoin adoption.

[Main experiments](report.json) · [Gradual adjustment](trading.json) · [Housing market](market.md) · [Reproduction](methods.md#reproduction)
