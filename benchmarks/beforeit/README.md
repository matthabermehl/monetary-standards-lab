# Frozen BeforeIT replay

The benchmark uses the Bank of Italy's [BeforeIT.jl v0.6.0 release](https://github.com/bancaditalia/BeforeIT.jl/tree/f1fea1d4e6ab02f9240074895557207392f2a470) with the bundled Italy 2010 Q1 initial state and the bundled deterministic Austria comparisons. The isolated manifest fixes the code and dependencies so a numerical difference can be investigated against the same baseline. The simulation is a reference for model development. Published forecast accuracy and monetary policy counterfactuals require separate experiments.

## Prepare the depot

Install [Julia 1.10.11](https://julialang.org/downloads/oldreleases/) and verify the package checksum for your platform. Use a disposable depot and keep it out of Git. From the repository root:

```sh
export JULIA_DEPOT_PATH="$PWD/.julia-depot/beforeit"
export JULIA_LOAD_PATH="@:@stdlib"
export JULIA_NUM_PRECOMPILE_TASKS=2
julia --startup-file=no --threads=1 --project=benchmarks/beforeit -e 'import Pkg; Pkg.instantiate(); Pkg.precompile()'
```

This step may download packages and their build artifacts. Keep the checked-in manifest for benchmark comparisons. Changing Julia, selected packages or initial states defines a different run.

## Run the bundled benchmark

```sh
python3.12 -B tools/plan.py verify A03
python3.12 -B benchmarks/beforeit/replay.py artifacts/beforeit-first
```

The replay accepts a new output directory. It runs two fresh single-threaded Julia processes with the same seed and requires identical Italy CSVs, 29,916 household agents, 50 new observations after the opening state and a period-by-period reconciliation of nominal and real GDP, gross value added, and each bank balance sheet. The expenditure calculation adds household and government consumption, total capital formation including inventories, and net exports. The source columns are retained in the CSVs in upstream model units.

A third Julia process invokes the unchanged deterministic Austria t1 and t5 test, which compares against MATLAB fixtures from the exact upstream package. This keeps upstream's deterministic method replacements separate from the stochastic Italy processes. The runner verifies both countries’ starting inputs, the MATLAB fixtures and the test files before invocation. It requires 54 successful comparisons and keeps stdout and stderr logs. A successful run produces `run.json` with the source revision, manifest fingerprint, platform, seed, output fingerprints and elapsed times. The reported timings include Julia startup and compilation.

## Network-dependent upstream suite

The offline replay uses only installed packages and bundled benchmark inputs. The full upstream `Pkg.test("BeforeIT")` runs a broader suite including Zenodo calibration fetching. If specifically running that suite, use a disposable environment based on the same source commit and a separate depot. Record network or dataset failures separately from the bundled replication.

Upstream inputs, logs, CSV outputs, local preferences and caches stay outside the tracked source. Upstream code and its terms are available from the [pinned release](https://github.com/bancaditalia/BeforeIT.jl/tree/f1fea1d4e6ab02f9240074895557207392f2a470).

## First verification

On macOS ARM64 with Julia 1.10.11 and Python 3.12, both 50-quarter Italy trajectories were byte-identical. The quarterly CSV SHA-256 was `ef011da195288c475ee10efebf4967ef645a59f5d84f8c9a66c54ca54f617ee2` for manifest SHA-256 `399ec0b3808011d3503b2f1676e48401bfc7abab2fbe98722eb63ce631b752f0`. All five accounting identities reconciled each quarter. The Austria test passed 54 comparisons. The warm Julia processes each took about six seconds including startup.

In a separate process, the upstream accounting test passed five assertions and the bundled deterministic checks through t1/t5 passed 275 assertions. This subset excluded the prediction pipeline and network-dependent calibration. The project acceptance tests also check rejection of a changed GDP value, a missing fixture and a missing Austria result. Raw run products remain local.

## Replication review

On 26 December 2026 a separate review agent checked the eight input digests against the pinned upstream source and ran `python3.12 -B tools/plan.py verify A03` in the same local Julia environment. Both tests passed, including the negative examples. The integrated replay reproduced the Italy digest above and all 54 Austria comparisons. The review covers this bundled computational benchmark only. It supplies no external endorsement, Canadian calibration or forecast validation.
