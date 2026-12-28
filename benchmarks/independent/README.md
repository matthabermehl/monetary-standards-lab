# G02 independent one-asset HANK replay

The isolated solve supplies the first part of [G02](../../protocol/work.json). The benchmark calls the unmodified `hank.dag()` at the project's cited Sequence-Jacobian revision. Upstream code stays in a separate checkout. The example uses its built-in calibration. [Source](https://github.com/shade-econ/sequence-jacobian/blob/eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9/src/sequence_jacobian/examples/hank.py) · [MIT license](https://github.com/shade-econ/sequence-jacobian/blob/eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9/LICENSE)

## Design

Use the upstream quarterly steady state. Real output and productivity are normalized to 1. Government debt supplies 5.6 units of the single real asset, which households hold in aggregate. Households can own zero units. The asset grid extends to 150 units with ten grid points. Households have two persistent earnings states and endogenous hours. The fiscal rule holds debt fixed with contemporaneous taxes `Tax_t = r_t B`. Dividends and taxes are allocated in proportion to earnings states. The stationary real rate is 0.005 per quarter and the price-adjustment block uses `kappa = 0.1`.

Apply one small additive productivity innovation. At impact `Z` increases by `0.001`, or 0.1% of steady productivity. The path `0.001 × 0.8^t` is unanticipated before impact and known afterward. The monetary intercept has zero innovation. Compute a linear transition with 80 quarters and recheck the first four quarters with 160. Report the consumption and output responses in percentages of their own steady levels. The four-quarter cumulative response sums the first four percentage deviations, in percent-quarters.

The flexible-price real allocation uses the upstream static markup equation `w = Z / mu` in place of dynamic pricing. It solves for output and the real rate to clear asset and goods markets, retaining the fiscal rule and borrowing limit. At zero steady inflation, adjustment expenditure is quadratic in inflation, so its first derivative vanishes. The real allocation holds inflation at its steady value and omits the nominal rule. As a separate diagnostic, propagate the original linearized nominal rule forward with this real rate, zero prior inflation and a fixed intercept. Report the largest implied inflation deviation at each horizon as a check on local nominal closure.

Require finite values. Asset, goods, labour and price condition gaps must be at most `1e-7` in steady state and over the full linear paths. Audit the public debt roll and aggregate household budget independently from stocks and flows with the same absolute tolerance. Require the first four consumption and output deviations at the two horizons to agree within `1e-4` percentage points. These are numerical replay gates for the isolated example.

## Reproduce on CPU

From the Monetary Standards Lab repository root with Python 3.12 and Git, use a separate work directory. Use binary CPU packages for NumPy, SciPy and Numba. The recorded versions are in [results.json](results.json).

```sh
scratch=$(mktemp -d)
git init "$scratch/hank-source"
git -C "$scratch/hank-source" fetch --depth=1 https://github.com/shade-econ/sequence-jacobian.git eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9
git -C "$scratch/hank-source" checkout --detach FETCH_HEAD
python3.12 -m venv "$scratch/hank-env"
"$scratch/hank-env/bin/python" -m pip install --no-cache-dir --only-binary=:all: numpy scipy numba
"$scratch/hank-env/bin/python" -I -B benchmarks/independent/replay.py --source "$scratch/hank-source"
HANK_SOURCE="$scratch/hank-source" "$scratch/hank-env/bin/python" -B -m unittest discover -s benchmarks/independent -v
```

The runner checks the exact clean source revision before importing the upstream modules and limits numerical library threads to one. The tests exercise the command with an explicit checkout path, compare the responses with independently calculated expectations, and reject an incompatible checkout before importing numerical dependencies. The original source is fetched separately. This directory ships the adapter, tests and small numerical result.

## Results

| Independent case | Consumption impact (%) | Output impact (%) | Consumption, four quarters (%-quarters) | Output, four quarters (%-quarters) |
|---|---:|---:|---:|---:|
| Upstream sticky prices | +0.025681 | +0.025681 | +0.145301 | +0.145301 |
| Flexible-price real allocation | +0.073768 | +0.073768 | +0.216985 | +0.216985 |

The steady goods gap is `−5.40e-9` in normalized real output units. The maximum absolute linear household budget residual is `3.35e-8` under sticky prices and `3.39e-8` under flexible prices. The linear labour gaps reach `4.02e-8` and `4.07e-8` in effective labour units. Under fixed debt, the fiscal flow residual is zero at reported precision. The largest difference from doubling the horizon is `4.59e-11` percentage points in the first four consumption or output responses. Replay checks use numerical tolerances for floating-point responses and residuals. Two fresh processes agreed on impact and cumulative responses to within `3e-17` in their stated units, with differences in the last floating-point digits. The reported household residual comes from `C_t + A_t = (1+r_t) A_(t-1) + w_t NE_t + Div_t − Tax_t`, using steady assets before impact and the first-order products along the path. The government check separately rolls forward fixed debt with interest less tax.

The flexible real allocation fails to give a bounded local nominal path under the original lagged monetary rule with zero inherited inflation and a fixed intercept. Its linearized recurrence is `d_pi_t = (phi × d_pi_(t-1) − d_r_t) / (1+r_ss)`. The coefficient on past inflation is `1.5 / 1.005`, which exceeds one. The maximum implied absolute deviations grow from about `3.33e10` at 80 quarters to `2.73e24` at 160, in decimal rate units. These values diagnose the breakdown of that linear nominal closure. They have no economic interpretation as inflation forecasts.

The [nonlinear robustness check](nonlinear/README.md) solves the same upstream models at both horizons and both shock sizes and signs. Across 20 paths including placebos, all solves converged. At a positive 0.1% shock, the nonlinear sticky-price impacts are +0.025686% for consumption and +0.026055% for output. This difference reflects the resources used to change prices.

## A common shock in the coupled fiat model

Run the complete comparison after the source checkout and environment setup above. The command executes the isolated upstream solver again. The local engine uses the reference environment from the [project instructions](../../README.md).

```sh
export HANK_SOURCE="$scratch/hank-source"
export HANK_PYTHON="$scratch/hank-env/bin/python"
python3 -B -m benchmarks.independent.compare
python3 -B tools/plan.py verify G02
```

The [coupled economy](fiat/README.md) uses the issued settlement ledger, funded payroll, two household types, sales and dividends, indexed public notes, current taxes and a lagged policy decision. It is a reduced one-good comparator for the [fixed-base country](../../lab/country/README.md). The credit and housing modules are outside this steady-state comparison. The [stock-flow credit benchmark](stockflow/README.md) separately reconciles a mortgage and interbank loan to the exact tick after each event.

Match the normalized steady consumption, output, price, productivity and effective labour at 1, quarterly real rate at 0.005, constant real public debt at 5.6, gross markup at 1.2, no household borrowing and taxes funding real interest. Both sticky cases use the same lagged nominal feedback slope and intercept around the steady state. The simulated rate floor is inactive for this shock. Both models face the same unexpected productivity increase and subsequent decay. HANK knows the path after impact. The settlement model bases each order on current quotes and past information.

| Price rule | Quantity | HANK impact (%) | Settled impact (%) | HANK four-quarter sum | Settled four-quarter sum |
|---|---|---:|---:|---:|---:|
| Sticky | Consumption and output | +0.025681 | +0.019922 | +0.145301 | +0.074334 |
| Flexible | Consumption and output | +0.073768 | +0.037699 | +0.216985 | +0.115108 |

Sums are in percent-quarters. Equal numbers for the two quantities follow from first-order goods clearing in the linear solve and full sales of a single good in these settlement paths. Impact and cumulative signs agree. The magnitude differs substantially. With flexible prices, quarter four differs even in sign. The linear real allocation remains 0.037419% above steady output. The settlement model falls 0.006785% below it. The [order decomposition](fiat/README.md#baseline-and-local-results) shows that the expected real rate term outweighs the other contributions given the inherited state. Removing rate sensitivity for the entire path still leaves a smaller negative response. Doubling the half-size response changes the four individual positive-shock responses by less than 0.000011 percentage points each. The sign difference survives this numerical check.

Households in the settlement model hold fixed shares of notes, have an additional cash instrument (0.3 for households and 1 for the firm), and follow spending rules with fixed earnings types. HANK households trade one asset under idiosyncratic transitions and optimize labour supply. The settlement economy uses demand-led employment. Its flexible nominal wage equation anchors the price path, while flexible HANK determines a real allocation only. This comparison cannot isolate the effect of one closure choice. It tests local responses and provides no calibration of a default tail, run or monetary transition.
