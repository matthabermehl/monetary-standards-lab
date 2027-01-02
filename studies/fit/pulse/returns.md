# Did a Canadian growth signal help time the market?

**The rule held bonds for six intervals across four spells. Equities beat bonds in all six intervals.** From December 4, 2015 through December 3, 2026 it earned 9.75% a year against 11.09% for a mix with the same average target equity weight. It experienced the full equity drawdown. The test gives no evidence of useful timing here. It says little about other signals or asset classes.

## What the rule knew

The [GDP replay](regime.md) uses quarterly first estimates available by the end of each release day. The economic hypothesis was that a likely expansion or recovery would favour Canadian equities over short bonds. After 12 observed transitions, use the sum of the two forecast probabilities. Above one half selects the [iShares S&P/TSX 60 equity ETF, XIU](https://www.blackrock.com/ca/investors/en/products/239832/ishares-sptsx-60-index-etf). Otherwise select the [iShares Core Canadian Short Term Bond Index ETF, XSB](https://www.blackrock.com/ca/investors/en/products/239491/ishares-canadian-short-term-bond-index-etf). XSB carries interest-rate and credit risk.

Take the third common Toronto trading close **strictly after** each release and hold to that same offset after the next release. The first release was December 1, 2015. The November 30, 2026 release supplies the last exit only. No next release by December 31 means no further score. The return horizon runs between decisions, distinct from the GDP reference quarter. We fixed the rule before matching returns. This is an exploratory historical reconstruction on familiar dates, with no independent prospective sample.

## Results in Canadian dollars

| Portfolio | Annual compound return | Worst daily close drawdown | Final CAD per CAD 100 | Gross turnover |
|---|---:|---:|---:|---:|
| Forecast rule | 9.75% | −35.45% | 278.29 | 17.98× |
| Constant 86.36% equity | 11.09% | −31.21% | 317.91 | 2.41× |
| XIU only | 12.55% | −35.45% | 367.09 | 2.00× |
| XSB only | 1.90% | −8.65% | 122.99 | 2.00× |
| Equal split | 7.20% | −20.18% | 214.90 | 2.88× |
| Latest observed expansion or recovery | 8.78% | −16.37% | 252.21 | 45.96× |

The constant mix uses the **retrospective** mean of 38 equity decisions in 44 non-overlapping intervals. It measures how much simple exposure explains and was unknowable in advance. Both mixes let weights drift between decisions. The observed-state control follows the most recent first estimate with identical execution timing. All portfolios begin and end in cash. Turnover sums purchases and sales relative to wealth immediately before each transaction. Eight complete switches plus entry and exit account for the rule's turnover.

The rule picked the better gross return in 27 intervals versus 33 for always choosing equities. From March 4 to June 3, 2020 it held XIU through a 5.06% interval loss while XSB gained 1.11%. It then held XSB for a 1.17% gain through September 2 while XIU rose 7.27%. Shifting the sequence cyclically by each of 43 other offsets gave 39 better results. Removing the gross returns of each entry year in turn, retaining decisions and charging for trades, never reversed the loss against the constant mix. Neither check supplies a significance test. Four defensive spells provide little independent evidence.

## Frictions and data checks

Assume 10 basis points per side of traded value, including commission, spread and slippage. Both legs of a switch cost money. The [XIU](https://www.blackrock.com/ca/investors/en/literature/etf-summary/xiu-facts-en-ca.pdf) and [XSB](https://www.blackrock.com/gls-download/literature/etf-summary/xsb-facts-en-ca.pdf) June 2026 ETF Facts report average full spreads of 2 and 4 basis points. Historical fills and commissions are unknown. These costs are scenarios. Assume fractional units and frictionless reinvestment at ex-date close, ignoring payment delay and taxes. Fund expenses are embedded. Bond distributions include carry. Both funds trade in CAD and need no currency conversion. No borrowing or separate yield return is added.

| Delay | Cost each side | Rule | Same average weight |
|---|---:|---:|---:|
| 3 sessions | 0 bp | 9.93% | 11.11% |
| 3 sessions | 5 bp | 9.84% | 11.10% |
| 3 sessions | 10 bp | 9.75% | 11.09% |
| 3 sessions | 25 bp | 9.48% | 11.05% |
| 10 sessions | 10 bp | 9.24% | 11.12% |

The frozen adjusted-close comparison gave **9.68% versus 11.03%**. A pre-score cross-check found Yahoo's XIU dividend feed missing CAD 0.14672 on March 16, 2016. Without it, reconstructed March NAV performance missed BlackRock's monthly return by 76.53 basis points. The main table therefore compounds (close + ex-date cash) divided by prior close, using BlackRock's more precise amounts for matched distributions and restoring that payment. Keep only Yahoo's cash portion of the mixed XIU December 2015 distribution. Exclude additional noncash December XIU distributions that would double count capital gains. Yahoo reports no split for either fund in this span.

As a separate check, compound issuer NAV changes and cash reinvested at NAV. Across 132 months per fund through November 2026, maximum absolute discrepancies from BlackRock's reinvested performance were 0.45 bp for XIU and 0.05 bp for XSB. The XIU workbook omitted August 2026. Use its growth chart at July and August month ends for that check. The NAV comparison checks cash treatment, leaving exchange closing prices and the first few days of December 2026 subject to vendor error. Downloaded histories can change. No historical broker statements or original trading-day archives were available.

## Reproduce

Use the [regime report](regime.md) and a private directory for the January 2, 2027 snapshot. These rolling issuer links may change. Keep the downloaded files and the report's SHA-256 hashes together. The script checks the archived period and assumptions. Review changed corporate actions or missing months before reusing it.

```sh
mkdir -p "$dest/returns"
for s in XIU XSB; do
  curl -fsSL -A 'Mozilla/5.0' "https://query1.finance.yahoo.com/v8/finance/chart/$s.TO?period1=1446336000&period2=1798761600&interval=1d&events=div%2Csplits" -o "$dest/returns/$s-full.json"
done
base=https://www.blackrock.com/ca/investors/en/products
xiu=$base/239832/ishares-sptsx-60-index-etf
xsb=$base/239491/ishares-canadian-short-term-bond-index-etf
curl -fsSL "$xiu" -o "$dest/returns/xiu.html"
curl -fsSL "$xiu/1515395013957.ajax?fileType=xls&fileName=iShares-SPTSX-60-Index-ETF_fund&dataType=fund" -o "$dest/returns/xiu.xls"
curl -fsSL "$xsb/1515395013957.ajax?fileType=xls&fileName=iShares-Core-Canadian-Short-Term-Bond-Index-ETF_fund&dataType=fund" -o "$dest/returns/xsb.xls"
python3 -B -m unittest studies.fit.pulse.test_returns
python3 -B -m studies.fit.pulse.returns "$dest/returns" "$dest/regime/regime.json" > "$dest/returns/report.json"
```
