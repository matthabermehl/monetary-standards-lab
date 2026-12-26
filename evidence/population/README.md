# C03 · Weighted opening households

The public fixture uses invented household profiles and household weights. Age
is the reference person's completed years. Employment earnings are a
nonnegative quarterly flow. Secured debt, unsecured debt and accessible liquid
assets are separate nonnegative opening stocks. A liquid buffer here is the
gross accessible liquid balance. Debt service and protected cash belong to the
later servicing model. Monetary values are nominal CAD cents, with 100 ticks per
CAD. Survey population definitions and vintages must be kept with any local use.

| Profile | Age | Secured debt | Unsecured debt | Quarterly earnings |
| --- | ---: | ---: | ---: | ---: |
| Owner | 55 | 150,000 CAD | 4,000 CAD | 15,000 CAD |
| Renter | 35 | 0 CAD | 250 CAD | 0 CAD |

Both structures put weight six on each profile. A zero liquid buffer has weight
five and a 6,000 CAD buffer has weight seven. The concentrated structure places
all five zero buffers with owners. The dispersed structure places all five with
renters. The weighted share that has both secured debt and zero liquidity is
therefore 5/12 or 0. Independence would imply 5/24, giving joint residuals of
+5/24 and −5/24. These are the attainable endpoints for this one joint event
given the fixture margins. Other profile attributes are deliberately tied to
tenure in this example. The comparison gives no estimates for Canadian
households or earnings transitions.

```python
from evidence.population import joint_residual, margins, sample_households, synthetic_population

population = synthetic_population("concentrated")
margins(population)
joint_residual(population, {"secured_debt_ticks": 15_000_000, "liquid_buffer_ticks": 0})
households = sample_households(population, seed=17, size=8)
```

Margins give exact weighted probability mass. Kish effective weighted size is
the square of total weight divided by the sum of squared input weights. It
describes the input cells for the fixture and input rows for the survey.
Aggregated cells cannot recover the original respondent sample size.

For sampling, the distribution is ordered by household values and weighted
addresses are drawn independently with replacement using seed and household ID.
Reuse the seed and IDs across paired arms. Each sampled household has
representation weight one and carries the selected profile's original tick
amounts. Survey weights determine selection probabilities. Finite samples can
differ from the input margins.

## Optional local survey adapter

Use `evidence.population.survey.load_training_wave` from a locally authorized
process. Keep input and result files in the approved local restricted-data
environment. The adapter reads one caller-prepared UTF-8 CSV into memory. It
performs no retrieval or writes. The caller records local-use authority, the
source and the statistical population, and verifies normalization against the
source documentation. The adapter relies on the caller's declaration of
licence terms and upstream imputation. Family variables should be mapped only
when they meet the study's household definitions.

Build a `SurveyWave` with `source_id`, `population`, `rights_reference`,
`reference_year`, `first_released_on`, `vintage_available_on` and an affirmative
`local_use_authorized` attestation. Pass the relevant historical `as_of` date.
Both the reference year and vintage must qualify under the registered training
split. The vintage must also be available by `as_of`. The adapter checks the
wave manifest before opening the file and matches each row to that wave and
vintage.

Include these columns. Reference and vintage recur per row, with the vintage
as `YYYY-MM-DD`.

```csv
reference_year,vintage_available_on,tenure,age_years,secured_debt_ticks,unsecured_debt_ticks,quarterly_earnings_ticks,liquid_buffer_ticks,weight,imputed_fields
```

Use tenure values `owner`, `renter` or `other`, nonnegative integer values for age
and monetary ticks, and exact nonnegative decimal survey weights. Preserve
published zeroes and resolve missing values explicitly during authorized
normalization. Leave `imputed_fields` empty for a fully observed row. Otherwise
list the affected normalized fields separated by `|` and pass
`imputation_methods` with a documented method for each affected field. The
adapter preserves methods and the affected weight by field. A blank monetary
cell or an imputation flag without a documented method fails the load.

Keep the returned restricted population and its derived samples local pending
a separate disclosure decision. Survey calibration, replicate-weight variance,
regional or person-weighted estimates, temporal pooling and release review
remain separate work. No survey was accessed to exercise this adapter.

## Offline check

Run from the repository root.

```sh
python3.12 -B tools/plan.py verify C03
```

The sampler check uses 2,400 draws. The adapter tests use temporary synthetic
files and also exercise wave rejection against a path with no file. The checks
establish arithmetic and policy enforcement for supplied metadata.
