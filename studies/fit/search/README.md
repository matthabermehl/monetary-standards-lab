# Training fit and identification diagnostics

Use this search with dated training moments and a simulator that measures the same populations, units, denominators and time periods. The engine fits expected simulated moments. Each world contributes one value per observed cell, so repeated households or quarters within a world do not increase the Monte Carlo sample size. Keep vintages, source details, tolerances and the training world registry with the run configuration.

```python
from studies.fit.search import Draws, Moment, Parameter, Structure, calibrate

structures = (
    Structure("responsive", (Parameter("wage_response", 0, 1),)),
    Structure("lagged", (Parameter("wage_response", 0, 1),)),
)
moments = (
    Moment("wage_2000_q1", "labour", "growth points", 2.3, 0.25, 0.08),
    Moment("gdp_2000_q1", "activity", "growth points", 1.1, 0.2, 0.06),
    Moment("wage_1999_q4", "labour", "growth points", None, 0.25, 0.08,
           mandatory=False),
)
report = calibrate(
    structures, moments, run_training_world, Draws((110, 111, 112), (210, 211, 212)),
    alternate_domain_weights={"labour": 2, "activity": 1},
)
```

The figures in the snippet are invented. Implement the callback as `run_training_world(structure_name, parameters, world_id)` and return a mapping from moment names to finite values. The callback must reproduce the same world for the same ID, using the training draw law and information set throughout. Keep randomness addressed so changes to one candidate do not reassign shocks to others. For an unavailable simulated cell, return `None` or omit its key. An observed cell requires values from every declared world. An observed simulator gap therefore makes both objectives unavailable for that batch and fails its admissibility gate. Exceptions raised by the callback propagate to the caller.

A target with `observed=None` is listed as unobserved. Mark an exclusion in the frozen coverage mask with `mandatory=False`. An unavailable mandatory target blocks admissibility, even when the score on the other cells is low. An observed optional moment contributes to loss. The residual and simulation error limits apply to each mandatory moment separately. At least one mandatory observation must be supplied to admit a fit.

## Scoring and replay

The signed residual is the simulated mean minus the observation. Each domain loss is the mean of the squared residuals divided by squared tolerances. The primary objective averages the covered domain losses. The alternate objective takes their weighted mean with the declared positive relative weights. With only one covered domain the objectives coincide. The residual limits use the original units. The Monte Carlo standard error uses the world-level sample standard deviation divided by the square root of the number of worlds. Fit requires the absolute residual and the Monte Carlo standard error to stay within their respective limits. These are deterministic screening rules for the declared run. They do not provide confidence regions for the data or model.

Each structure is searched under both objectives from a central and stratified starts, with strict-descent coordinate moves across a descending schedule of step sizes. Parameters move within declared physical bounds. Search budgets are the same across structures and objectives, with shared upper bounds based on the largest parameter dimension. Cache hits, clipped proposals and smaller active dimensions can reduce actual simulator calls. `report.budgets` records proposal caps and executed panel calls by phase. Each panel call uses all worlds of its batch. A model can encode additional feasibility restrictions through unavailable predictions, with the reasons recorded in the caller's run log.

Profile refits hold one physical coefficient at each declared grid position or its anchor value and search the nuisance coordinates from two starting points. Both objective searches and all nuisance proposals freeze before fresh replay begins. The candidate archive records every distinct proposal and its origins, including starts, losing proposals and profile visits. Every proposal with a comparable search batch receives independent replay, including proposals that missed a search-batch tolerance. Initially unavailable predictions remain in the archive with their affected world IDs. `report.retained` keeps every proposal passing all mandatory limits on replay. The earlier batch verdict remains visible. For each fixed value, a profile reports the lowest initial loss across the whole frozen archive at that coordinate and the fresh loss of that same vector. The permissible flag is true if any vector at that coordinate passed fresh replay. Fresh scores leave the search-loss minimizer fixed.

Jacobian columns measure changes across each parameter's declared bound width. Rows divide changes in predicted moments by their residual tolerances. At each step, compute a secant using the same search worlds, truncating at the parameter bounds where necessary. The rank threshold is the greater of the declared minimum singular value and a multiple of the Frobenius norm of derivative Monte Carlo errors. Those errors use paired world differences. The Jacobian anchor is the lowest search loss among replay-admissible proposals for that structure and weighting. If a structure has no such proposal, the diagnostic instead uses the search-loss anchor and labels it `search_loss`. Unavailable derivative cells leave rank unavailable at the affected step.

## Interpreting the report

- `no_admissible_fit` blocks the calibrated counterfactual.
- `underidentified` retains rivals when structures tie the admissibility criteria, entire domains are unobserved, the admissible span of a coefficient exceeds the declared fraction of its bound width, a local Jacobian is weak or unavailable, or a constrained loss profile is numerically flat. For each batch and weighting, compare the minimum and maximum losses across two or more comparable fixed values using absolute and relative tolerances of 1e-12. A flat profile blocks a point estimate even when only one candidate passes all mandatory replay limits. Publish the retained alternatives in place of a unique coefficient.
- `identified_in_search` means the finite explored set passes these screening criteria. Publish the ranges, tested steps, grids and actual search effort alongside that result.

A local Jacobian can miss other minima, and the search can miss smaller basins and off-grid flat regions. A discrete or rounded simulator can also yield step-size-dependent ranks. The engine verifies disjoint world IDs. The caller supplies independent draws and enforces training-only roles and vintages. Training results alone do not establish forecast validity or welfare effects.

## Synthetic recovery

From the repository root with the reference NumPy environment:

```sh
python -B -m unittest discover -s studies/fit/search -v
```

The training fixture uses wage growth, activity growth and arrears. Early wage data are unavailable and early credit cells are suppressed. Six search and six fresh worlds come from distinct seeded draws. The declared tolerance is 0.15 in each moment's unit, with a Monte Carlo error limit of 0.02. The model generating the six observed cells has wage adjustment 0.75 and rate response 2.5. The two alternatives impose structural arrears discrepancies of one and two loans per thousand.

The search visits and rechecks 613 unique vectors across the three structures. Only the generating vector is admissible on fresh worlds. Its tolerance-scaled Jacobian singular values are approximately 123.65 and 77.75 at all three step sizes. Removing wage and arrears observations leaves nine admissible vectors with wage adjustment spanning 0 to 2 and rate response spanning 1.25 to 3.25. The activity data measure their sum and the Jacobian has rank one. The synthetic violations remove an observed arrears value from one fresh world, increase the fresh Monte Carlo error without moving the wage mean, and declare a missing target mandatory. Each blocks a fit. The training fixture does not use Canadian observations.
