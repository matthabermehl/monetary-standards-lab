# Did Canadian sectors respond differently after GDP releases?

**No sector showed a reliable advantage across the eight comparisons.** Energy had the largest point estimate and the widest uncertainty. Banks beat XIU on average in both groups, with little indication that GDP helped time the exposure. Listed real estate lost less ground after stronger releases but still lagged XIU in both groups.

The [first-release replay](../pulse/regime.md) classifies the quarter just reported. Strong combines expansion (at least 0.4% real quarterly growth) and recovery (first nonnegative reading following contraction). Weak combines contraction and other growth below 0.4%. These labels describe the published state. Neither the next quarter's outcome nor a market surprise enters the decision. The final November 30, 2026 release closes the last observation.

## Subsequent CAD returns

Across 44 consecutive intervals from December 2015 to December 2026, 27 began strong and 17 weak. Start at the first or third Toronto close strictly after each release and finish at the corresponding close after the next. All funds use the same dates. Entries are arithmetic mean sector total return minus [XIU](../pulse/returns.md) in percentage points per interval. The contrast subtracts the weak mean from the strong mean.

| Fund | Delay | Strong | Weak | Contrast | 95% block range | Across eight tests |
|---|---:|---:|---:|---:|---:|---:|
| [Energy XEG](https://www.blackrock.com/ca/investors/en/products/239839/) | 1 | 2.23 | −1.48 | 3.71 | −3.92 to 10.88 | −6.58 to 13.75 |
| XEG | 3 | 2.01 | −1.33 | 3.34 | −3.55 to 9.98 | −6.22 to 12.76 |
| [Banks ZEB](https://df.bmogam.com/assets/static/etf-profiles-pdfs/BMO%20Equal%20Weight%20Banks%20Index%20ETF_Factsheet_EN_ZEB.pdf) | 1 | 0.89 | 0.74 | 0.14 | −2.53 to 2.99 | −3.33 to 4.09 |
| ZEB | 3 | 0.70 | 0.99 | −0.29 | −3.19 to 2.78 | −3.98 to 3.80 |
| [Industrials ZIN](https://df.bmogam.com/assets/static/etf-profiles-pdfs/BMO%20Equal%20Weight%20Industrials%20Index%20ETF_Factsheet_EN_ZIN.pdf) | 1 | 1.10 | −0.72 | 1.82 | −1.03 to 4.53 | −2.36 to 5.41 |
| ZIN | 3 | 1.30 | −0.93 | 2.24 | −0.83 to 5.07 | −2.19 to 6.06 |
| [REITs XRE](https://www.blackrock.com/ca/investors/en/products/239843/ishares-sptsx-capped-reit-index-etf) | 1 | −0.42 | −3.14 | 2.72 | 0.16 to 5.00 | −0.93 to 5.71 |
| XRE | 3 | −0.30 | −3.34 | 3.05 | 0.19 to 5.50 | −1.20 to 6.37 |

Resample paired states and returns together in 5,000 draws of eleven circular four-quarter blocks, with identical indices across funds and delays. The final column widens the percentile ranges using Bonferroni tails of 0.3125% each, an additional check after examining the marginal ranges. The limited number of blocks and extreme percentiles make these ranges approximate. Omitting each entry year in turn kept positive contrasts for energy, industrials and REITs, while the bank contrast changed sign. Oil prices, interest rates, foreign sales and overlapping benchmark holdings could drive these associations. Retrospective comparisons of surviving funds cannot identify a causal effect or establish future performance.

## Would switching have helped?

Use each fund separately after strong releases and XIU otherwise. The constant mix resets to 27/44 sector and 17/44 XIU quarterly, matching average target exposure with hindsight. Charge 10 basis points per side on actual turnover including entry and liquidation, reinvest cash at ex-date closes and ignore taxes. Values are compounded annual growth in percent, first / third session.

| Fund | Switching | Constant mix | Always sector | Always XIU |
|---|---:|---:|---:|---:|
| XEG | 15.48 / 15.42 | 12.80 / 13.01 | 11.90 / 12.20 | 12.36 / 12.55 |
| ZEB | 13.85 / 13.58 | 14.16 / 14.38 | 15.17 / 15.42 | 12.36 / 12.55 |
| ZIN | 14.75 / 15.54 | 13.15 / 13.50 | 13.43 / 13.87 | 12.36 / 12.55 |
| XRE | 10.71 / 11.22 | 8.25 / 8.41 | 5.44 / 5.53 | 12.36 / 12.55 |

At 25 basis points each way, switching still beat the corresponding mixes except banks. At zero cost the first-session bank comparison barely turned positive (+0.14 points). ZIN had zero reported volume at 5 of 45 first-session and 7 of 45 third-session marks. Restricting its descriptive comparison to intervals with volume at both ends gave +1.12 points (34 intervals) and +3.48 (30). Quoted closes could be stale. These hypothetical returns assume fills and fractional units.

## Audit and replay

The private design fixed funds, groups, delays, controls and sensitivities before collecting sector returns. Use the [XIU calendar and corrected cash](../pulse/returns.md). Compound closing prices with cash distributions. Vendor adjusted closes as a separate check moved each contrast by less than 0.10 points. Data checks before computing sector contrasts found the following issues.

* For XRE, reversing Yahoo's December 30, 2021 factor of 988/1000 restores cent prices on all 1,546 earlier sessions versus three originally. Across the event issuer NAV moved from CAD 20.83959 to 20.886404. Restore the pre-event price scale only, retaining CAD 0.051 cash. For XRE and XEG use issuer amounts where matching to vendor rounding, keeping only vendor cash for mixed December payments. Reconstructed monthly NAV returns agree with 132 BlackRock monthly observations each through November 2026 within 0.27 bp. This checks distributions independently of exchange prices.
* BMO notices support adding [CAD 0.10 to ZIN](https://newsroom.bmo.com/2016-03-18-BMO-Asset-Management-Inc-Announces-Cash-Distributions-for-BMO-Exchange-Traded-Funds) on March 28, 2016, retaining [one CAD 0.072 for ZEB](https://newsroom.bmo.com/2016-05-18-BMO-Asset-Management-Inc-Announces-Cash-Distributions-for-BMO-Exchange-Traded-Funds) on May 26 of that year and restoring [CAD 0.14 to ZEB](https://newsroom.bmo.com/2023-09-20-BMO-Announces-Cash-and-Reinvested-Distributions-for-Certain-BMO-ETFs-and-ETF-Series-of-BMO-Mutual-Funds-for-September-2023) on September 27, 2023. Infer ex-dates from record dates and period settlement conventions. Market price returns over 1, 3, 5 and 10 years ended November 30, 2026 differ from issuer annualized figures by up to 17.41 bp for ZEB and 19.86 bp for ZIN. Remaining differences may include price versus NAV and vendor errors. BMO checks cover aggregate performance only.

Use the private January 2, 2027 snapshot. Save the four linked issuer factsheets or workbooks privately. The BMO PDFs use ticker filenames and the notices use announcement dates in YYYY-MM-DD.html format. For BlackRock use the linked product pages with full slugs ishares-sptsx-capped-energy-index-etf and ishares-sptsx-capped-reit-index-etf, appending `/1515395013957.ajax?fileType=xls&fileName=fund&dataType=fund` for xeg.xls and xre.xls. Yahoo's chart route is `https://query1.finance.yahoo.com/v8/finance/chart/SYMBOL.TO?period1=1446336000&period2=1798761600&interval=1d&events=div%2Csplits` saved as SYMBOL-full.json. Keep design.txt with these files. Rolling links may change. Compare hashes and revisit manual corrections before refreshing. GDP_PULSE contains the archived regime and returns folders.

```sh
SECTOR_ARCHIVE="$dest/sectors" python -B -m unittest studies.fit.direction.test_sectors
python -B -m studies.fit.direction.sectors "$dest/sectors" "$GDP_PULSE" > "$dest/sectors/report.json"
```
