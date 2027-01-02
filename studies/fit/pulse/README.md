# Reading Canadian economic releases

**A new month of GDP data helped more than the previous quarter’s growth label.** In the historical replay, the first reported month cut quarterly growth error to 0.427 percentage points, against 0.877 for a fixed trend. The monthly estimate also helped distinguish contraction from low positive growth. Success on GDP did not translate reliably into better portfolio results.

These studies use the information available by a stated date wherever release archives permit. Dated first estimates, pages reconstructed later and corrected market histories carry different evidentiary weight. None of these results changes the issued annual forecast, its grading or the monetary comparison.

## Five questions

1. **How fast is Canada growing now?** Use [monthly industry levels](nowcast.md) to estimate the change in real expenditure GDP from one quarter to the next. Check the [advance estimate](advance.md) against the next monthly release and [its effect on quarterly forecasts](preview.md) separately. Without direct monthly observations, repeating the last level can produce a mechanical zero.
2. **What was expected before the release?** Separate [published survey medians](surprises.md), [overnight futures](pricing.md) and [investment plans](intentions.md). The publication date can make a surveyed answer unusable. A project budget measures intentions. No comparable broad analyst forecast for corporate spending was established.
3. **How could events abroad reach Canada?** [US demand, exchange rates and oil](external.md) missed all nine Canadian GDP contractions in the test. [Tariffs and exports](trade.md) show differences in sector exposure. A policy announcement may precede implementation, and export receipts can rise because prices rose.
4. **How likely is a change of state?** [GDP and CPI transitions](regime.md) lost to simple benchmarks. [Updating with monthly GDP](conditional.md) lowered the four-state probability error over 39 quarters with eight contractions. Only the initial comparison uses identical observation dates. Later updates have fresh information.
5. **Would acting on that information have helped?** The [quarterly portfolio rule](returns.md) trailed a constant mix with the same average equity allocation. The [monthly follow-up](timing.md) compares each release stage at matching trading dates. It is exploratory. No independent investment period has been tested.

## Running the studies

Use the repository’s Python environment from the project root. The linked studies describe their external inputs, release boundaries and commands. Keep downloaded pages, historical prices, daily data files and generated reports outside the checkout. Provider usage terms apply. The [indicator monitor](../execution/pulse.md) supplies dated updates. The historical studies include fixed endpoints. A later publication does not silently rewrite their samples.

```sh
python3 -B -m unittest discover -s studies/fit/pulse -t . -v
```

For the optional archive checks, set `GDP_PULSE` to the parent of the `advance` and `nowcast` directories, `TRADE_RUN` to the trade capture, `MPS_ARCHIVE` to the survey capture and `COA_SNAPSHOT` to the futures capture. Missing archives skip only the corresponding checks.

## What to test next

Retain the estimate, release date, vintage, observed months, historical range and both probability sets before each new outcome. Score the next monthly industry observation and first quarterly expenditure estimate separately. Check again after revisions. Keep the original annual call fixed. Any subsequent investment test needs a new forward period with rules fixed before the period begins.
