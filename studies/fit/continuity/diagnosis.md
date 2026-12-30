# Why does output rebound when plans shrink?

In the selected uniform fiat run, GDP growth starts at **−5.61%, −2.39%, +7.17%**. In Canada the same three quarters recorded +1.13%, +1.29%, +1.02%. The third simulated change is the largest. By then, firms plan to make fewer goods. A previously binding payroll constraint has eased.

## Who can fund the first payroll?

All four financing controls have the same opening plan of 1,001,125 production lots. The bank has to decide how much to lend before current orders have generated any receipts. It can now take last quarter's paying business customers into account. The credit limit excludes last quarter's unpaid invoices and buyers that have since failed. See the [cash and claims ledger](finance.md).

| Payment terms | Continuing line | Unfunded lots | First GDP change | Second | Third | Full GDP growth SD |
|---|---|---:|---:|---:|---:|---:|
| Immediate | No | 104,773 | −10.194% | +3.564% | +5.131% | 1.743 pp |
| Deferred | No | 104,773 | −10.194% | +4.174% | +5.339% | 1.748 pp |
| Immediate | Yes | 45,302 | −4.242% | −4.366% | +7.776% | 1.524 pp |
| Deferred | Yes | 58,935 | −5.606% | −2.393% | +7.172% | 1.449 pp |

Payment terms alone leave the first payroll unchanged. The opening invoices reverse part of a past payment and mature before new production. The line alone funds the most output at the first decision, because a larger share of past sales qualifies. With both changes, firms collect more cash at the next maturity and the second decline is smaller. Choosing on the first quarter alone would miss this tradeoff.

Across the whole economy, the plan falls from 992,555 lots in 1997 Q3 to 985,196 in Q4. Production rises from 917,869 to 981,830. The financing shortfall falls from 74,686 to 3,366. Construction and manufacturing account for the entire 71,320-lot improvement in funding. At these four firms, cash available for payroll rises by 57.61 billion nominal ticks.

| Cash at the four firms, billions of ticks | 1997 Q3 | 1997 Q4 | Change |
|---|---:|---:|---:|
| Carried deposits | 61.194 | 98.651 | +37.457 |
| Net invoice collections | 13.864 | 27.951 | +14.087 |
| Operating draws | 53.023 | 58.684 | +5.661 |
| Remaining term funding less service | −4.088 | −3.686 | +0.402 |
| Total before payroll | 123.993 | 181.600 | +57.607 |

For any three initial growth rates `x`, their sum of squared deviations is smallest around their own mean. The full sample includes those three deviations around the full mean and 64 more nonnegative terms. Hence the 67-change sample standard deviation must be at least `sqrt(sum((x − mean(x))²) / 66)`, where the sum uses just the first three changes. That lower bound is **1.157 points** in the uniform run and **1.152 points** in the downturn run. The highest acceptable SD is 0.839. At these settings no improvement confined to later quarters can make GDP volatility pass.

## Do sales and inventory amplify the same order?

The [isolated experiment](production.md) uses an extra 80 equipment lots filled from existing stock. The earlier plan added 20 lots by extrapolating the sale and 24 to replenish the inventory. Smoothing equipment orders and closing the inventory gap more slowly leaves a 12-lot addition. The historical controls below hold financing, learning, savings and drift fixed.

| Equipment forecast | Stock gap closed per quarter | GDP growth SD, all 67 | SD, last 63 | Last 63, downturn |
|---|---:|---:|---:|---:|
| Latest observation | 30% | 1.794 | 1.351 | 1.386 |
| Latest observation | 15% | 1.647 | 1.113 | 1.118 |
| Three-quarter median | 30% | 1.588 | 1.133 | 1.142 |
| Three-quarter median | 15% | 1.449 | 0.878 | 0.891 |
| Canada | | 0.639 | 0.640 | 0.640 |

Both changes reduce later volatility. The first four changes still contribute 65.45% and 64.60% of full squared deviations at the respective settings, compared with 5.39% in Canada. Restoring both earlier planning rules still gives a 7.30% rebound in 1997 Q4. The two problems need different remedies.

## Why did average GDP growth rise?

Compare the previous and current models at both settings on the same uniform tapes. The earlier model averages 0.422% quarterly GDP growth at its previous settings. Applying the new settings to that same model raises the average to 0.814%. The new mechanisms bring it down to 0.746%. Most of the increase therefore enters with the selected settings. In particular, the adjustment to quarterly efficiency growth moved from −0.002 to +0.001. The contribution of efficiency moves from −0.107 to +0.118 log points per quarter. The hours contribution is unchanged at +0.278.

The model's consumption growth advantage also shrinks. In the revised run, the conversion between physical lots and household purchases adds 0.312 log points per quarter to the gap. The GDP quantity index offsets 0.186. Falling purchases relative to production remove another 0.099, against a contribution of +0.003 in the earlier run. These additive log contributions differ slightly from the differences of simple percentage growth rates. See [the accounting identities](../adaptive/attribution.py) and the `Y_log` and `gap_log` rows of the [report](report.json).

## Which investments rise?

The uniform fiat run installs more capital in both years of Canada's contraction. The two extraction firms increase their combined installations by 28.41% from 2014 to 2016. The earlier Canadian [industry series](../investment/sectors.md) records a 49.10% decline in direct extraction investment. Both sector changes are totals before adjusting for employment. The asset coverage differs. The model applies its direct oil response to expansion proposals, project returns and collateral. Replacement needs still accumulate with wear.

| Calendar year | Replacement | Expansion | Installed | Physical wear | Cash-denied lots | Extraction installations |
|---|---:|---:|---:|---:|---:|---:|
| 2014 | 827,671 | 41,171 | 868,842 | 880,016 | 8,337 | 140,142 |
| 2015 | 870,161 | 54,794 | 924,955 | 881,112 | 28,082 | 166,234 |
| 2016 | 874,187 | 89,037 | 963,224 | 886,408 | 17,291 | 179,952 |

Expansion accounts for 34,243 of the 38,269 additional installations in 2016. Replacement stays close to wear. In Canada, business structures and equipment fell while residential investment rose. The [coverage check](assets.md) narrows the discrepancy but cannot change its direction. The model still gives firms a common kind of capital. A fixed split cannot explain divergent asset paths.

## Why can the Bitcoin outcome change so much?

The table averages the 19 scoring quarters at the uniform setting. The forecast is the annual equivalent used before transactions. The quoted rate enters the return calculation, and the hurdle is the minimum annual return for a project before its individual return adjustments. The nominal loan balances are in model ticks. Compare debt across price paths with care.

| System and rule | Expected CPI | Annual base rate | Project hurdle | Loans, billions | Waiting lots | Requested lots per quarter |
|---|---:|---:|---:|---:|---:|---:|
| Fiat, pressure change | +1.85% | 2.06% | 7.42% | 2,599 | 263,766 | 251,684 |
| Bitcoin, pressure change | −3.19% | 1.21% | 8.24% | 749 | 378,677 | 254,855 |
| Bitcoin, pressure level | −0.51% | 2.59% | 6.84% | 1,006 | 170,307 | 244,799 |
| Bitcoin, no direct pressure | −3.40% | 1.15% | 8.42% | 738 | 429,793 | 258,614 |
| Bitcoin, +2% anchor | +0.58% | 5.97% | 11.04% | 1,608 | 778,244 | 154,279 |
| Bitcoin, previous learning | −25.23% | 0.91% | 38.68% | 694 | 0 | 0 |

The project hurdle incorporates the real rate implied by the expected change in the **producer** price, the indicative loan spread and fixed offsets. Expected consumer inflation enters the price conversion. Removing direct pressure from beliefs still permits reserve conditions to affect borrowing rates. Raising the persistent anchor changes debt, rates and investment together. Reverting to previous learning leads to such steep expected deflation that no projects reach the bank during scoring. There are no requests waiting because firms cancel the projects. These are sensitivities to an assumed transfer of the [Canadian survey response](survey.md) to both systems.

## Reproduce the transaction trace

Use the nine positional arguments set in the [reproduction instructions](methods.md#reproduce). The selected amplitudes are zero, so the first development world reproduces each full-design path. The funding columns below use the four construction and manufacturing firms. The annual columns are installations, replacement, expansion, wear, cash denials and extraction installations.

```sh
python3 -B - "$@" <<'PY'
import sys
from pathlib import Path
import json
from statistics import fmean
from studies.fit.continuity import fit, replay
from studies.fit.canada import panel as national
from studies.fit.growing.model import innovations
paths = list(map(Path, sys.argv[1:]))
data, prices, industry, policy, basis, panel, foreign, _ = fit.inputs(*paths)
canada = national.training(national.acquire(paths[3])[0])["Y"][:67]
squares = [(x-fmean(canada))**2 for x in canada]
print(canada[:3], sum(squares[:4])/sum(squares))
extraction = industry["extraction"]
print(100*(extraction["2016"]/extraction["2014"]-1))
current = json.loads((replay.HERE / "calibration.json").read_text())["fits"]
old = json.loads(replay.RENEWAL_CALIBRATION.read_text())["fits"]
for law in ("uniform", "downturn"):
    selected = current[law]["continuity"]["parameters"]
    controls = replay.cases(data, prices, policy, basis, panel, foreign, selected,
                            old[law]["renewal"]["parameters"])
    for name in ("continuity", "pressure_level", "no_pressure", "common_prior", "prior_beliefs"):
        runs = controls[name].run(innovations(113001, 90, study=2, law=law))
        if name == "continuity":
            run = runs["F"]
            rates = [100*(b.output/a.output-1) for a, b in
                     zip(run.rows[:3], run.rows[1:4], strict=True)]
            print("Opening", rates, "floor", (sum((x-fmean(rates))**2 for x in rates)/66)**.5)
            for arm in ("F", "B"):
                balances = [s.low_savings.locked + s.high_savings.locked for s in runs[arm].states]
                print(arm, "last positive term index", max(i for i, n in enumerate(balances) if n))
            for t in (2, 3):
                row, state = run.rows[t], run.states[t]
                ix = range(2, 6)
                print(t, sum(state.planned), row.produced, row.short_production,
                      sum(run.rows[t-1].book.cash[i] for i in ix),
                      sum(sum(z[i] for z in state.trade_paid) - sum(state.trade_paid[i]) for i in ix),
                      sum(state.bridge[i] for i in ix),
                      sum(row.funding.book.cash[i] for i in ix))
            for first in (68, 72, 76):
                states = run.states[first:first+4]
                print("Annual", 1997+first//4,
                      *[sum(sum(getattr(s, key)) for s in states)
                        for key in ("investment", "replacement", "expansion", "wear", "denied")],
                      sum(sum(s.investment[:2]) for s in states))
        for arm in ("F", "B"):
            run = runs[arm]
            if run.failure:
                print(law, name, arm, run.failure)
                continue
            states = run.states[72:]
            series = [100*fmean(s.expected for s in states),
                      100*fmean(q.annual_rate for q in run.rows[72:]),
                      100*fmean(s.decisions[0].replacement.hurdle for s in states),
                      fmean(q.book.loan for q in run.rows[72:])/1e9,
                      fmean(sum(s.backlog) for s in states),
                      fmean(sum(d.requested for d in s.decisions) for s in states)]
            print(law, name, arm, *[round(x, 3) for x in series])
PY
```
