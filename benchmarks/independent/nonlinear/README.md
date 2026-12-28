# G02 nonlinear one-asset HANK check

This extension compares the [isolated linear replay](../README.md) with Sequence-Jacobian's nonlinear transition solver at the same revision and built-in quarterly steady state. Productivity and output start at 1. Debt supplies 5.6 units of the real asset and the household borrowing floor is zero. The fiscal closure holds debt fixed with tax equal to contemporaneous interest. The sticky model retains the upstream lagged monetary rule and nonlinear pricing equation. The flexible-price real allocation uses the same household, production and fiscal blocks with the static markup condition, zero inflation and a market-clearing real rate.

Both methods use the same additive productivity path, with an impact of ±0.1% or ±0.05% and quarterly decay of 0.8. The innovation is unexpected before impact and its full path is known afterward. There is no monetary intercept shock. Run both methods at 80 and 160 quarters, including a zero-shock placebo. Nonlinear household decisions run backward from the upstream steady continuation and the distribution propagates forward from the upstream steady distribution. The Jacobian supplies iteration steps for nonlinear target equations evaluated along the full paths.

## First four quarters at the 80-quarter horizon

Consumption and output impacts are percentages of their respective steady levels. Four-quarter totals sum the quarterly percentage deviations, in percent-quarters. The cells show **linear → nonlinear**, using the raw deviations from the same steady state.

| Prices | Productivity impact (%) | Consumption impact (%) | Output impact (%) | Consumption total (%-quarters) | Output total (%-quarters) |
|---|---:|---:|---:|---:|---:|
| Sticky | +0.10 | +0.025681 → +0.025686 | +0.025681 → +0.026055 | +0.145301 → +0.145194 | +0.145301 → +0.145810 |
| Sticky | −0.10 | −0.025681 → −0.025678 | −0.025681 → −0.025305 | −0.145301 → −0.145413 | −0.145301 → −0.144793 |
| Sticky | +0.05 | +0.012841 → +0.012842 | +0.012841 → +0.012934 | +0.072651 → +0.072623 | +0.072651 → +0.072778 |
| Sticky | −0.05 | −0.012841 → −0.012840 | −0.012841 → −0.012747 | −0.072651 → −0.072680 | −0.072651 → −0.072525 |
| Flexible real | +0.10 | +0.073768 → +0.073766 | +0.073768 → +0.073766 | +0.216985 → +0.216981 | +0.216985 → +0.216981 |
| Flexible real | −0.10 | −0.073768 → −0.073769 | −0.073768 → −0.073769 | −0.216985 → −0.216987 | −0.216985 → −0.216987 |
| Flexible real | +0.05 | +0.036884 → +0.036884 | +0.036884 → +0.036884 | +0.108493 → +0.108490 | +0.108493 → +0.108490 |
| Flexible real | −0.05 | −0.036884 → −0.036884 | −0.036884 → −0.036884 | −0.108493 → −0.108493 | −0.108493 → −0.108493 |

The impact and four-quarter signs agree across methods. Over the first four quarters, the largest absolute differences under sticky prices are `7.84e-5` percentage points for consumption and `3.76e-4` for output at full size. The half-size maxima are `2.00e-5` and `9.35e-5`. The full-size output difference is about 1.46% of its linear impact. At the −0.1% shock the nonlinear price adjustment cost at impact is about `3.73e-6` in output units, which explains most of the extra output relative to the linear path. The cost is quadratic in log gross inflation and vanishes to first order at zero inflation. The flexible real differences are at most `2.01e-6` percentage points at full size and `7.23e-7` at half size.

## Numerical diagnostics and limits

All 20 nonlinear cases converged within the 30-iteration budget. The maximum solver target deviation from the upstream steady value is `2.99e-12`, below the `1e-11` solver tolerance. In reconstructed levels, asset, goods, labour, price, sticky monetary, firm, household and fiscal residuals satisfy the original `1e-7` limit. The largest residual is `6.49e-9` for labour. The upstream stationary goods gap is about `−5.40e-9` in normalized output units. Doubling the nonlinear horizon changes any reported quarterly consumption or output response by at most `5.60e-11` percentage points, within the `1e-4` horizon tolerance. The horizon tolerance measures truncation sensitivity. The linearization differences are reported separately.

The zero-shock nonlinear paths have first-four-quarter deviations as large as `3.63e-7` percentage points with sticky prices and `3.29e-7` for the flexible real allocation. The JSON includes a second comparison that subtracts the corresponding placebo. After subtraction, the largest sticky output difference is `3.76e-4` percentage points at full size and `9.39e-5` at half size. The largest flexible real difference moves from `2.00e-6` to `6.47e-7`. These checks show smaller discrepancies at half size. They do not establish an exact convergence rate for the finite-grid example or its numerically differentiated Jacobian.

This is a local robustness check of one synthetic calibration. The flexible-price allocation specifies real-market closure only, with the nominal-closure limitation documented in the linear replay. The [coupled comparison](../README.md#a-common-shock-in-the-coupled-fiat-model) uses the linear reference and reports its separate settlement and information assumptions. These experiments provide no evidence about large defaults, bank runs or welfare.

## Reproduce

Use the isolated CPU environment and upstream checkout from the [linear setup](../README.md#reproduce-on-cpu). From the Monetary Standards Lab repository root, with those paths assigned to `scratch` as in that setup, run

```sh
"$scratch/hank-env/bin/python" -I -B benchmarks/independent/nonlinear/nonlinear.py --source "$scratch/hank-source"
HANK_SOURCE="$scratch/hank-source" "$scratch/hank-env/bin/python" -I -B -m unittest discover -s benchmarks/independent/nonlinear -v
```

The command checks the clean source revision and sets one numerical library thread. A local run took 5.3 seconds wall time and used 224 MiB peak RSS on Python 3.12.16 with NumPy 2.5.5, SciPy 1.18.1, Numba 0.68.1 and llvmlite 0.50.0. Two fresh runs agreed on all nonlinear values reported in the response tables at the observed floating-point precision. On a failed solve or audit it exits with the model, shock and horizon of the failed transition. The standard linear replay has its own entrypoint and test discovery.
