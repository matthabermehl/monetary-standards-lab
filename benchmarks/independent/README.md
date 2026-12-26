# G02 independent one-asset HANK replay

This is a partial G02 deliverable. The benchmark calls the unmodified `hank.dag()` at the project's cited Sequence-Jacobian revision. Upstream code stays in a separate checkout. The example uses its built-in calibration. [Source](https://github.com/shade-econ/sequence-jacobian/blob/eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9/src/sequence_jacobian/examples/hank.py) · [MIT license](https://github.com/shade-econ/sequence-jacobian/blob/eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9/LICENSE)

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

## Missing comparison with the coupled engine

The F04 reference replays a six-quarter fixed-base country under two equivalent labels. A coupled fiat steady state, shared normalized asset supply and fiscal closure, and a flexible-price counterpart are unavailable. A matched test needs a stationary coupled fiat baseline, aligned real consumption and output accounting, and a common dated and scaled productivity path under comparable fiscal and monetary rules. F04 GDP includes inventory and construction flows. In upstream HANK, output equals consumption to first order around the steady state. An unmatched sign comparison would combine these differences with the shock response. G02 therefore remains partial, and this local linear experiment supplies no evidence for large defaults, bank runs or policy effects in the study. [F04 reference](../../lab/country/README.md)
