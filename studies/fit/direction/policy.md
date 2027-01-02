# Did survey surprises help time Canadian stocks versus short bonds?

**Keep the survey out of the allocation rule.** Starting at the first trading close after a Bank of Canada announcement, the survey rule picked the better asset on 4 of its 12 active calls. It lost 10.20 basis points per decision against an equal split after estimated trading costs. A simple rate-change rule did better, but most of its gain came from holding more equities.

## Which decisions changed the trade?

Take the latest [Market Participants Survey](https://www.bankofcanada.ca/publications/market-participants-survey/) published strictly before each announcement. Subtract its median target for that meeting from the announced overnight target. For example, the [February 6, 2023 survey](https://www.bankofcanada.ca/2023/02/market-participants-survey-fourth-quarter-of-2022/) projected 4.50% for March. The [March 8 decision](https://www.bankofcanada.ca/2023/03/fad-press-release-2023-03-08/) held at 4.50%, so both surprise and change were zero. The survey could be weeks old. The gap includes intervening news and cannot isolate what traders learned at the announcement.

The hypothesis was that tighter policy would favour short bonds (XSB) over equities (XIU). A positive gap selects XSB, a negative gap selects XIU and zero leaves a 50/50 split. Compare with the same rule using the change from the immediately preceding decision and the target minus a fixed 2% nominal reference. That reference is a simple level check with no claim to measure the neutral rate. Every target exceeded it, so the level rule always held XSB. Continuous correlations below retain variation in the rate.

Only six allocations differed from the change rule. The survey selected bonds on holds on April 10, 2024, June 4 and July 30, 2025. Equities won all three first-close windows. It stayed balanced on expected cuts on June 5 and July 24, 2024 and September 17, 2025. The 12 nonzero gaps split evenly by sign and came from just eight issues.

## Timing and returns

The reaction spans the previous close to the decision close. It includes unrelated news and starts before the signal exists. The two executable comparisons enter at the first or third common Toronto close strictly after the announcement and exit 20 trading sessions later. The [CAD total return reconstruction](../pulse/returns.md) uses closing prices and reinvested cash distributions. December 9, 2026 has a reaction but lacks a full holding period by December 31. Greedily dropping overlapping holding periods removed none at either delay.

Mean excess returns in basis points per decision include inactive events. Each active tilt sells half the portfolio and buys the other asset, then reverses the same nominal trade at exit. At 10 bp per side this costs 20 bp per active event. This approximation ignores drift, tax and slippage beyond the allowance. Each window starts balanced. These are separate event comparisons with no annualization or assumption about funds between events.

| Window | Decisions | XIU / XSB gross | Balanced gross | Surprise vs balanced | Change vs balanced | Level vs balanced |
|---|---:|---:|---:|---:|---:|---:|
| Reaction, gross only | 31 | −7.67 / −2.64 | −5.16 | +0.44 | −1.86 | +2.51 |
| First close, after costs | 30 | +167.89 / +31.85 | +99.87 | −10.20 | +6.80 | −88.02 |
| Third close, after costs | 30 | +181.51 / +23.12 | +102.32 | −9.04 | +4.84 | −99.20 |

The reaction favoured the survey call 6/13 times. Delayed hits were 4/12 and 5/12 versus 6/12 at both delays for changes. With half credit for abstaining, first-close accuracy was 43.3% versus 50.0%. Before costs the first-close survey tilt lost 2.20 bp. At 25 bp per side it lost 22.20 bp and changes lost 5.20 bp. Against a retrospective constant 60% equity weight, the change rule earned only +1.20 and −3.00 bp gross at the two delays. The survey averaged 50% equity. Dropping each announcement year in turn moved first-close survey results after costs from −23.78 to +12.89 bp. Excluding 2025 flipped the sign.

Pearson correlations with XIU minus XSB were −0.044 for the surprise during the reaction and +0.093 and +0.063 after entry. The hypothesis predicts negative values. First-close correlations with XIU and XSB separately were +0.109 and +0.138 for surprises, +0.023 and +0.116 for changes and −0.075 and +0.048 for levels. Small descriptive differences across related windows give little reason to prefer a predictor.

## Evidence and replay

This is an exploratory reconstruction using [publication dates](../pulse/surprises.md). Older survey pages carry an October 14, 2026 modification date. Requiring the recorded modification date to precede the meeting leaves only October 28, 2026 with a completed return. Earlier values could have changed. A prospective test needs contemporaneously saved expectations and more distinct unexpected decisions.

From the repository root, point GDP_PULSE to the private archive containing surprises and returns. The program checks the summary against the archived pages and manifest, reuses the issuer checks, and records input hashes, event dates, returns, exclusions and sensitivities. Only gross reaction results have descriptive meaning.

```sh
python -m unittest studies.fit.direction.test_policy
python -m studies.fit.direction.policy "$GDP_PULSE" > /tmp/policy-report.json
```
