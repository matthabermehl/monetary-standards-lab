# Score what was recorded before the release

The dated studies are retrospective. The forward register begins on January 2, 2027. Seven macroeconomic estimates were recorded at the first successful check. No result had matured. Keep these records separate from the year-ahead forecast and the [policy and overnight funding register](settle.md).

| Kind | Input | Outcome |
|---|---|---|
| Quarter GDP | Industry estimate and optional probability of contraction, once per target and monthly stage | First real expenditure growth from the same quarterly edition, without annualization |
| Monthly advance | Numeric indication published with the preceding monthly bulletin | Change computed from the latest two monthly levels in the first observed release covering that month |
| Inflation risk | Probability in percent of monthly CPI inflation above 3% year over year | 100 for a reading above 3%, otherwise 0 |
| Survey CPI | Published market participant median by survey and target | Q4 average all-items index divided by the preceding Q4 average, in percent change |
| Survey GDP | Published median by survey and target | Both Q4 levels from the first real expenditure GDP edition for the target, in percent change |

Each stored error is outcome minus estimate in percentage points. For the binary event, divide the error by 100 before squaring. The quarterly forecast also receives a separate binary score if its matching probability was available. A revised source never replaces an existing estimate or score. Multiple stages and surveys for a given target share an outcome.

## Dated observations

Read the [economic feed](../execution/pulse.md), [monthly history](../pulse/nowcast.md), [state transitions](../pulse/regime.md) and [survey editions](sources.md) from the same successful collection. The quarterly volume folder is the one used by the transition monitor. It retains dated real GDP observations. The CPI series is unadjusted. The collector requires the same economy check time for the estimate and the probability model. It rejects stale economic inputs, clock regression, and survey records with a failed, old or future check. Freshness uses elapsed time in UTC. Release eligibility uses calendar days in Toronto.

A new call must have been saved before the day of the observation. A late record stays excluded even if the outcome timestamp subsequently changes. If the monthly view has already advanced to a later month, exclude the missed observation. A release that was corrected before the first local check can still enter with the corrected value. Preserve source copies to audit this. Never describe a missed publication as a zero error.

## Local integration

The following shows how to compose the public modules with decoded feed data. Use a fresh external archive for a demonstration. Keep the same root over time for forward scoring. Pass the actual time after collection. An earlier timestamp cannot create a verified historical forecast.

```python
from datetime import datetime, timezone
from studies.fit.pulse import conditional, nowcast, regime
from studies.fit.direction import prospective, sources

feeds = sources.refresh(root / "sources")
states = regime.build(base, feed, volumes, fetch=True)
estimate = nowcast.live(feed, history, feed.get("advance"))
stamp = feed["groups"]["economy"]["checked"]
signals = dict(regime=states, nowcast=estimate,
               conditional=conditional.build(history, estimate, states),
               nowcast_checked=stamp, regime_checked=stamp, errors={})
result = prospective.refresh(root / "forward", feed, signals, feeds, volumes,
                             datetime.now(timezone.utc).isoformat())
```

The ledger is stored in `forward/report.json`. Run `python3 -B -m unittest studies.fit.direction.test_prospective` for the settlement, revision, late registration, stale survey, clock change and repeat checks.
