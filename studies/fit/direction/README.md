# Can economic news guide a Canadian investment decision?

**The surprise strategy lagged a passive portfolio with similar stock exposure.** Earlier signals improved one measure of contraction risk without changing the alerts at that stage. These are research findings. The studies leave the issued outlook, grading, simulators and monetary comparison unchanged.

## 1. News and market returns

The [single account](portfolio.md) combines four signals without giving each the entire portfolio. Between March 13, 2023 and November 27, 2026 it earned 47.30% cumulatively after costs at the first delayed close. Buying and holding equal amounts of Canadian equities and short bonds earned 54.22%. A passive mix matched in hindsight to the surprise rule’s equity exposure earned 48.65%. Changes earned more than surprises, but also trailed their own exposure comparison.

- [Monthly and quarterly real GDP](growth.md) compare first releases with a published advance and a simple industry-based estimate. Neither is a market consensus.
- [Policy decisions](policy.md) use the last available public survey. Many archived pages have later modification dates.
- [Compounded overnight funding](priced.md) uses exchange settlements. Light trading limits the interpretation of the quoted price.

The separate studies distinguish the release reaction from returns obtainable with a delay. They have different allocation and cost conventions. Use the combined account for the comparison on common dates. These tests do not establish achievable fills or future performance.

## 2. Contraction warnings

The [combined test](warnings.md) compares the same first estimates at three different times. At one reported month the contraction probability score improved from 0.11975 to 0.11104. Both signals caught five of eight declines and generated two false alarms. Scores worsened at the other two stages. See [employment and hours](labour.md), [manufacturing orders and rail](industry.md), [credit and business surveys](credit.md) and [business insolvencies](warnings.md#insolvencies). Report missing observations, date proxies and revisions separately.

## 3. Sectors

[Energy, banks, industrials and real estate](sectors.md) responded differently around strong and weak GDP releases. Across eight comparisons, every interval adjusted for multiple comparisons included zero. Thin trading and uncertain distributions matter.

## 4. International policy

Follow [trade measures](events.md) from announcement to legal effect, exposed exports, alternative destinations and statistical publication. The November trade release is scheduled for [January 7, 2027](https://www150.statcan.gc.ca/n1/daily-quotidien/261208/dq261208a-eng.htm), superseding the January 6 date in the earlier study. The December 31 vehicle decision still requires implementation evidence. Price effects, pre-existing trends and sector overlap limit causal attribution.

## 5. Incoming observations and scoring

The [expectations and trade collectors](sources.md), [monthly activity watch](watch.md), [interest-rate register](settle.md) and [macroeconomic register](prospective.md) can run after an economic data check. A saved edition records the data actually observed. A missed edition cannot always be recovered from the latest series. The historical study samples stay fixed. Forward results begin only as outcomes arrive.

Run from the project root. Keep provider data and generated results outside version control. Each study describes its own public sources, limitations and reproduction commands.

```sh
python3 -B -m unittest discover -s studies/fit/direction -t . -v
```

Set `GDP_PULSE` to the prior release studies directory, `SECTOR_ARCHIVE` to the sector inputs, `TRADE_RUN` to the prior trade archive and `dest` to the current study directory to include the optional archive tests. Missing inputs skip only the corresponding checks.
