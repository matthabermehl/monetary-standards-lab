# Money and secondary housing titles

The portfolio distinguishes domestic and overseas investors. Each opens with a funded share of the high-household deposit book and no titles. Cash and all sales settle in the economy’s common currency. The two investor accounts earmark existing deposits. The high-household seller can spend only the remaining unlocked cash. Each quarter overseas investors also receive the proceeds of the separate imported goods they sell to residents. This reallocates existing deposits. It creates no new currency.

Inputs and regional vectors follow Vancouver, Toronto and the rest of Canada. Prices are pre-clearing quote ticks per completed lot. Rents are quoted ticks per lot per quarter. Stock and inventory are integer lots. Both inflation expectations and the nominal rate are annual fractions.

## Portfolio choice

Each investor marks its existing titles at the current pre-clearing quote. For region `r`, the annual trend is four times the change in the pre-clearing quote since the last observation, bounded to ±20%. The first observation has zero trend. The responsive target property share for each region is three times the score below, bounded to 0–80% and multiplied by a geographic weight. The shares apply to the investor’s full marked wealth. Targets round to basis points and then to whole lots.

```text
score = 0.40 × annual quote trend
      + 2.40 × quarterly rent / price
      + 0.35 × expected annual inflation
      − max(0, annual nominal rate)
      + holding preference
```

The rent term applies an expected 60% realization to four quarters of rent. Higher expected inflation increases the relative attraction of property as a partial hedge against cash purchasing-power loss. Domestic investors use the local expectation. Overseas investors use their own reference expectation in the same currency. The nominal rate represents the opportunity cost of keeping wealth in property. The module records only the cash it settles and explicit realized receipts. The holding preference is four percentage points for domestic and seven for overseas investors, allowing some property demand even without expected financial gains. The domestic geographic weights are 28%, 32% and 40%. The overseas weights are 42%, 43% and 15%. These sensitivity parameters are synthetic and uncalibrated.

| Mode | Domestic target shares | Overseas target shares |
|---|---|---|
| `unchanged` | Responsive | 35% of marked wealth allocated across the fixed geographic weights |
| `responsive` | Responsive | Full response to the return and preference terms |
| `no_premium` | Responsive | Full response, with the overseas holding preference set to zero |
| `partial` | Responsive | Half of each responsive target share |
| `zero` | Responsive | Zero property target |
| `off` | Zero property target | Zero property target |

Unspent deposits stay in money. A zero target enables a funded sellback when a prior holding exists. Over a run starting from cash, `off` eliminates all speculative transactions. The formulas depend on prices, rents and monetary expectations. The direction can vary with relative appreciation, inflation, rates and the size of the holding preference.

## Speed of rebalancing

The main rule requests the full distance from opening title to desired ownership each quarter. This can induce repeated reversals because the investor extrapolates the last price change and earlier funded bids are still moving quotes. A supplementary experiment moves one quarter of each regional title gap toward the same target. Round the magnitude down to whole lots before checking funding, the resident seller's ability to buy back and available title. Gaps below four lots can persist. The change applies to purchases and sales by both classes of investor in all monetary arms. It changes neither the return assumptions nor how much cash exists. It is an illustrative friction introduced after observing the first results.

## Settlement

1. `attrition` apportions a net stock decline across domestic investors, overseas investors and other holders according to opening shares in the affected region. It apportions indivisible lots by largest remainder. A retired lot yields no cash. This approximation only sees net stock changes, so simultaneous construction and physical retirement can offset within a quarter.
2. `step` accepts an already apportioned state or applies attrition to its supplied stock. Sellbacks settle at the quoted price within the high household’s opening unlocked cash. Investors can apply their own sale proceeds to purchases. Buy requests get funded before they compete for regional inventory and the high household’s aggregate offered lots. Regional supply excludes opening investor holdings, which prevents immediate recycling of an investor’s sellback. Rationing starts with proportional fills and assigns whole-lot remainders in deterministic order, with domestic before overseas and the vector’s regional order breaking exact ties.
3. Positive `domestic_flow` and `foreign_flow` release the corresponding ticks from investor cash to the high household. Negative values move cash the other way. `domestic_lots` and `foreign_lots` give signed net lots by region. `bids` gives net executed lots divided by completed stock in each region. Those transfers can enter the housing price update. GDP and construction have separate accounts.
4. `receive_rent` allocates only the previously collected investor part of rent. It splits the paid ticks in proportion to each class’s regional titles valued at quoted rents, capped by the total quoted rent on investor titles. The caller selects the eligible portion and ownership date. Both the rent and sale proceeds remain within the existing deposit book.

```sh
python -B -m unittest studies.fit.housing.test_portfolio -v
```
