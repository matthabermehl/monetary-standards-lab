# F01 real production bridge

F01 compares five quarters for two invented firms and five exchangeable active workers. It uses Julia 1.10.11 and the unmodified BeforeIT v0.6.0 package from the existing locked benchmark project. Python reads the same invented opening stocks and observations and computes its own trace without using the Julia outputs as inputs. The trace contains one row per firm and quarter. [Benchmark environment](../../benchmarks/beforeit/README.md)

## Run the comparison

Prepare the benchmark depot and put Julia on PATH. From the repository root, run the acceptance check or print the compact upstream CSV.

```sh
python3 -B tools/plan.py verify F01
JULIA_LOAD_PATH='@:@stdlib' JULIA_PKG_OFFLINE=true OPENBLAS_NUM_THREADS=1 \
  julia --startup-file=no --threads=1 --project=benchmarks/beforeit \
  lab/production/beforeit.jl lab/production/microcase.toml
```

The Python test starts Julia with the benchmark lock and checks the trace in quarter and firm order. It compares integer counts and classifications exactly and real values within `1e-10 + 1e-9 × abs(BeforeIT)`. The first missing row or divergent field identifies its quarter and firm.

## What the trace compares

Opening capital, material and final-goods stocks are in their respective physical units. Demand, sales and output are goods per quarter. The wage is BeforeIT's household-price-index-deflated wage per worker and the price is a nominal posted price per good. A transaction price appears only when recorded sales are positive.

Each quarter supplies prior demand, expected growth and inflation, household and investment price levels, sector prices, settled sales and delivered inputs. Firms plan from these opening observations. BeforeIT matches labour, sets wages and produces against opening stocks. The close deducts depreciation, consumes materials, adds delivered inputs and carries unsold inventory into the next quarter. In quarter 2 firm 1 sells five goods using four new units and one unit from opening inventory. The supplied tape represents transactions and observations for this slice. Pricing feedback from endogenous demand, credit rationing, payroll settlement, goods matching and full macroeconomic closure stay outside this comparison.

| Quarter | Firm 1 output and limit | Firm 2 output and limit | Workforce outcome |
|---|---|---|---|
| 1 | 9, labour | 5, demand | Firm 1 fills two slots and reaches the labour constraint with three workers |
| 2 | 4, materials | 6, capital | All five workers remain employed |
| 3 | 0, no demand | 6, capital | Firm 1 keeps one worker at zero wage and firm 2 hires the two workers released |
| 4 | 5, demand | 2, demand | Firm 1 hires one worker, firm 2 releases three and two workers remain unemployed |
| 5 | 9, labour | 6, demand and capital | Each firm fills one vacancy in the same matching round |

Binding inputs use the opening stock limits and the labour capacity at the upstream 1.5 utilization cap. The project compares firm headcounts, hires, separations and aggregate unemployment. Worker identity can change with the upstream shuffle even when these aggregate counts are invariant. The Python reference accepts aggregate allocations determined by complete matching rounds and stops when the last available workers could be allocated to different firms under different upstream shuffles.

## Upstream behavior preserved

BeforeIT v0.6.0 chooses the lexicographically smaller entire vector of target demand and capital capacity for desired **investment and employment**. Desired material deliveries and physical output use firm-level limits. The fixture orders firms by declared ID so the vector comparison has a fixed interpretation. With quarter 1 demand of (20, 5) and capital limits of (16, 6), firm 2 plans 0.6 units of investment. A firm-wise planning minimum would imply 0.5. With quarter 2 demand of (8, 8) and capital limits of (15, 6), it targets three workers where firm-wise planning would target two. It still produces six units. Both effects are part of the pinned baseline comparison. [BeforeIT firm decision and production methods](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/firms.jl#L1-L185)

The no-demand case uses BeforeIT's minimum desired employment of one. A separate adverse case verifies that zero employment together with zero demand or exhausted inputs makes the upstream utilization ratio undefined. The Julia result contains NaN wages and output for the zero-employment, zero-demand firm. Python reports the affected quarter and firm and rejects that state. The five-quarter comparison stays inside the defined domain. This synthetic agreement supplies no evidence about historical predictive accuracy or a monetary regime.
