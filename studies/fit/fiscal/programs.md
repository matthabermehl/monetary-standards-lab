# Independent EI and payroll-tax responses

`programs.plan` wraps `public.services.plan` with immutable replacements of only the EI transfer and the market payroll tax. `ei_response=False` retains wage- and population-indexed opening EI but removes its activity response. `tax_response=False` assesses the realized business payroll at the activity-neutral effective rate. Neither switch removes the tax base. Public withholding, pension and child transfers, nonlabour taxes, staffing, procurement, capital and the caller's appropriation/sharing mechanism retain the earlier rules.

The default `ei_mode="labour"` requires an independently estimated `EIResponse` and a dated `ei_deterioration_bps`. `ei_mode="slack"` reproduces the earlier capacity-slack EI rule, including its 50% floor and 300% ceiling, for diagnosis. The market payroll-tax response remains the earlier effective-rate assumption (32% baseline, activity adjustment, 30–36% bounds). It has its own switch. The two responses can be removed individually or together. No statutory Canadian tax schedule or individual EI eligibility is claimed.

## Labour proxy and training boundary

For simulation quarter t the signed deterioration is

    x[t] = log((employment[t-5]/population[t-5]) /
               (employment[t-1]/population[t-1])).

`deterioration_bps` rounds 10,000 times this log change. A positive value means employment per person fell over the preceding year. The caller must supply observations already available in the model's dated information set. The helper cannot infer dates from scalar values. For the initial four quarters, which lack a full annual history in the training panel, the model uses a neutral zero signal. This is an explicit initialization assumption. Later replay quarters may use the common conditional Canadian labour path, including 2014–2019 observations, only as lagged inputs. They never reestimate this rule. Revised reference-date data do not establish real-time release availability.

`estimate` fits an intercept and slope by ordinary least squares.

    log(government_ei[t] / nominal_gdp[t]) = intercept + beta*x[t] + residual[t].

It explicitly selects 63 quarters, 1998Q2–2013Q4, and preceding labour observations from 1997Q1. Later appended observations have no effect. Missing, nonpositive or nonfinite observations fail. The labour predictor must vary. A negative fitted sensitivity fails for economic review. Government cache dates `YYYY-Qn` and labour dates `YYYYQn` are both accepted.

At runtime the EI multiplier is `exp(beta*x)`, with x restricted to the observed training range including zero. The intercept is not a policy effect. Zero deterioration therefore leaves the opening benefit multiplier at one. The opening EI amount still indexes to population and the business wage quote, using the public planner's integer rounding. The response is a reduced-form sensitivity of aggregate EI's GDP share, translated into a wage-indexed benefit response. That translation is an imposed approximation. It does not identify causal effects. GDP denominators can move independently of eligibility, and EI contains components beyond unemployment benefits.

## Standalone archived-data evidence

See the [EI and GDP sources](../public/sources.md), [workforce series](../labour/workforce.md) and [population series](../housing/demography.md).

On prerequisite b2547ee, using `public.fit.prepare` with the existing 13 archived input directories, `public.sources.load_inputs(public-inputs/government)` and `housing.fit.inputs`, with `data['employment']` and total population from `case.policy.census`, the regression gives the following estimates.

| Quantity | Result |
|---|---:|
| Training observations | 63 |
| Sensitivity beta | 3.57269 |
| Intercept | -4.642452692923758 |
| R squared | 0.07731 |
| Signal support, log change | -0.024315526237974217 to 0.028456370967150042 |
| Maximum EI multiplier | 1.1070 |
| 2009Q4 dated deterioration | 285 basis points |
| 2009Q4 EI multiplier | 1.1070 |

The fit explains little of quarterly EI-share variation. It supplies a bounded independently anchored sensitivity for diagnosis, not validated predictive adequacy. Preserve that limitation when comparing macroeconomic moments. No later observed outcomes were used to select its coefficient or bounds.

The normalized fit-row fingerprint is `a9dc2ecd5407b4cc2d62f11ef1c0d5490163ae78b101de4c52183321de9aec97`. This identifies the normalized regression rows. The government loader separately verifies the existing acquisition receipts.

A standalone prior-engine run with uniform innovations, world 152001 and the existing selected public calibration completed 68 rows with no failure. Its actual opening public capital stock was 1,331,297 lots. Replanning that opening with 25-basis-point population growth, unchanged opening prices/wages, 520 billion payroll ticks, -1,000 activity basis points and 285 labour-deterioration basis points produced the payments below.

| EI rule | EI response | Tax response | EI ticks | Payroll tax ticks |
|---|---|---|---:|---:|
| Labour | on | on | 14,325,801,452 | 156,000,000,000 |
| Labour | off | on | 12,941,103,389 | 156,000,000,000 |
| Labour | on | off | 14,325,801,452 | 166,400,000,000 |
| Labour | off | off | 12,941,103,389 | 166,400,000,000 |
| Slack diagnostic | on | on | 19,411,655,084 | 156,000,000,000 |

Every row retained pension transfers of 52,842,838,840 ticks and child transfers of 6,362,709,166 ticks. The opening state, sector plans, goods limit and nonlabour taxes are also preserved by construction and unit checks. This is a planner demonstration using actual inherited assets. It does not verify fiscal financing or release acceptance of the integrated fiscal engine.

## Reproduce the fit from archived inputs

```python
from pathlib import Path
from studies.fit.public import fit, sources
from studies.fit.housing import fit as housing
from studies.fit.fiscal import programs
from studies.fit.labour.supply import quarter
names = ('labour-retry-check invest-inputs network-inputs ca-history-1 cpi-growth '
         'adaptive-inputs growth-shares renewal-inputs continuity-inputs formation-inputs '
         'transition-inputs housing-inputs public-inputs').split()
paths = tuple(Path('..') / name for name in names)
case, observed, signature = fit.prepare(paths)
data, *_ = housing.inputs(*paths[:12])
g = sources.load_inputs(paths[-1] / 'government')
population = {quarter(t): row.total for t, row in enumerate(case.policy.census)}
response = programs.estimate(g['government_ei'], g['gdp_nominal'],
                             data['employment'], population)
print(response)
```

## Offline test

```sh
python3 -B -m unittest studies.fit.fiscal.test_programs -v
```

Tests independently recover a known synthetic coefficient, poison appended post-2013 observations, reject deliberately reversed EI sensitivity and missing/invalid training data, exercise zero payroll and response support limits, reproduce the old slack plan exactly, and verify both independent switches and unrelated-plan preservation.
