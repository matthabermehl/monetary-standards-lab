# Computing reproducible policy comparisons

A borrower defaults in one world and continues paying in another. If that changes the next borrower’s random income draw, the measured policy effect now includes a change in luck. Preserve the identities of economic events through every optimization. This chapter proposes an execution and verification plan. The performance targets and tolerances below are design choices. No accelerator benchmark has been run.

## Establish two references

Build a small, serial Python implementation of the experiment. Use explicit quarter phases, immutable IDs, sorted records and an inspectable double-entry journal. Begin with the [single-loan examples](CREDIT.md), then two competing borrowers, two banks and two trading regions. Save expected intermediate states, including rejected applications and unsettled orders. Compare each candidate implementation with the Python reference under identical rules and inputs.

Run the [unchanged Julia BeforeIT comparator](UPSTREAM.md) independently. Use its pinned environment, separate random streams and original timing. Compare selected economic equations on deterministic fixtures and aggregate behaviour on matched inputs. Its banking and settlement conventions differ. Keep all policy contrasts within the experimental engine. A timing comparison between engines solving different problems cannot establish acceleration.

## Give every random draw a permanent address

Use [counter-based simulation draws](https://www.thesalmons.org/john/random123/) with a versioned address registry. The following candidate convention uses [NumPy Philox 4×64](https://numpy.org/doc/stable/reference/random/bit_generators/philox.html). Register distinct study numbers for training, development and held-out worlds. Within each study assign independent world IDs in advance. All four monetary and credit cells in a [paired comparison](RESEARCH.md) reuse that world’s key. Exclude policy names, device numbers, worker IDs and row positions.

```python
from numpy.random import Philox

def draw(study, world, actor, peer, period, channel, slot):
    fields = (study, world, actor, peer, period, channel, slot)
    widths = (64, 64, 64, 64, 32, 32, 64)
    if any(type(x) is not int or not 0 <= x < (1 << b)
           for x, b in zip(fields, widths)):
        raise ValueError("invalid simulation address")
    key = (study << 64) | world
    counter = (actor | (peer << 64) | (period << 128)
               | (channel << 160) | (slot << 192))
    raw = int(Philox(key=key, counter=counter).random_raw())
    return raw, ((raw >> 12) + 0.5) * 2**-52

assert draw(1, 17, 42, 0, 9, 2, 0)[0] == 7952242816061143944
```

Use zero for absent peers and reserve actor zero for global shocks. Give each mechanism a unique channel, for example channel 2 for individual earnings innovations. Assign separate slots to components and retries, with documented bounds. Keep the first raw word per address and convert to an open-interval uniform as shown. Pin the transformation from uniforms to each distribution. Supply shared CPU-generated draws to alternative backends until they reproduce the reference vectors. Identically named generators can differ in counter conventions and distribution transforms.

Preallocate IDs for potential entrants by origin, birth cohort and candidate number before selection. Preserve IDs through relocation and record exits. Never recycle an ID. A new project gets a stable proposal ID, with technical success keyed by proposal and milestone, even if the milestone date moves. Use calendar dates for weather. Use shared uniforms and each branch’s own conditional hazards for events such as job loss. Match innovations while allowing realized outcomes to differ.

Test by deleting actor 41, reversing storage order, changing batch size, skipping a failed firm’s decisions and adding an unrelated draw. Actor 42’s common raw draws must reproduce exactly. For a shuffled queue, sort eligible candidates by addressed random priority and break ties by immutable ID. Do not let GPU scheduling allocate scarce credit.

## Protect the accounts and decision rules

Use Python integers for reference settlement ticks. Carry contractual fractions explicitly, book the final rounding adjustment and test extreme values against high-precision arithmetic. Before using fixed-width integers, bound intermediate products and sums, including gross transfers, weights and accumulated interest. Route unsafe operations to wider arithmetic or stop the run. Never silently wrap, clip a negative balance or inject money to close an account.

Use binary64 for behavioural calculations, specify operation order and disable fast math in the reference. Parallel reductions and [fused arithmetic](https://docs.nvidia.com/cuda/floating-point/index.html) can change threshold decisions. Log signed distances to funding, solvency and default thresholds. Recompute ambiguous comparisons in reference order before committing the event. Test exact ties and one tick on either side. A changed foreclosure can shift every subsequent market price.

## Optimize in measured stages

1. **Profile the CPU.** Measure simulation, validation, output and memory separately. Vectorize repeated calculations in arrays by field. Parallelize independent matched worlds first. Limit nested library threads and retain the serial implementation.
2. **Profile a possible GPU workload.** Batch regular work such as household budgets, scheduled payments and component hazards across agents and worlds. Keep sequential auctions, insolvency priorities, final posting and resolution on the CPU initially. Transfer contiguous batches. Include synchronization costs. If 30% of runtime is eligible, even instantaneous kernels yield at most 1.43× overall before transfer overhead.
3. **Preserve economic timing.** Freeze the information set at each permitted parallel phase and apply decisions in the specified clearing order. Sorting agents into similar workloads may reduce divergent GPU branches. Restore their original priority before settlement. Replacing sequential withdrawals with simultaneous pro rata payment changes the institution. Study it as a separate treatment.

## Verify before reporting speed

Freeze the benchmark cases and thresholds before examining timings. Include a calm path, a regional shock, simultaneous withdrawals, an insolvent intermediary, concentrated lending and a crowded repair queue. Repeat with different row orders, worker counts and batch boundaries.

| Check | Proposed release criterion |
|---|---|
| Raw draws, accepted offers, title transfers, defaults, settlement order and integer journal entries | Exact agreement on paired replay fixtures. No unexplained discrete change. |
| Nonmonetary continuous state in declared model units | At each phase, absolute error at most `1e-10 + 1e-9 × abs(reference)` per scalar. Require finite values and identical missingness codes. |
| Monetary, debt and ownership identities | Zero unexplained ticks or unmatched claims after each close. Test physical balances separately in their defined units. |
| Ensemble effects | For each primary paired contrast, require the simultaneous 95% interval for candidate minus reference to lie within ±5% of its predeclared practical margin. For a zero margin require exact replay. |

Treat numerical failures as unresolved. Keep economic failures as results. Compare whole matched worlds in inference. A wide interval calls for more independent worlds or a narrower claim. Inspect the first divergent event before interpreting averages. A backend that fails verification remains experimental.

Time cold starts separately. After warming each path, run at least five repetitions with identical output, checks and fresh initial states. [Synchronize device work](https://docs.cupy.dev/en/stable/user_guide/performance.html) before stopping the clock. Report median and range, complete paired worlds per hour, peak host and device memory, storage and total elapsed time including transfers and checkpoints.

## Store enough to restart and audit

At 100,000 households, 64 eight-byte fields occupy 51.2 MB per current state. Keeping all 200 quarterly snapshots costs 10.24 GB per branch before loans, markets or temporary arrays. Measure actual peak usage. Increase independent paths before population size, then check whether larger populations change concentration, rationing, tail losses or policy rankings.

Write immutable [Parquet](https://parquet.apache.org/docs/file-format/) partitions containing world, branch, region, quarter, cohorts, numerators, denominators, failure codes and diagnostics. Retain full journals for small fixtures, prespecified audit paths and retrievable failure cases. Keep sampled agents fixed through exit. Record the source revision and local patch, dependency locks, hardware, compiler and driver settings, input digests, units, model configuration, address registry, planned worlds and output checksums in a manifest.

Checkpoint after a reconciled quarter. Include all branches, balances, pending orders, liens, arrears, learning state, price histories, queues, IDs, cumulative metrics, journal offsets and next period. On a local POSIX filesystem, write a fresh generation, flush and sync its files and directory, then [atomically replace](https://docs.python.org/3/library/os.html#os.replace) the manifest pointer on the same filesystem and [sync its parent](https://man7.org/linux/man-pages/man2/fsync.2.html). Retain the prior generation.

On restart verify the manifest, configuration and checksums. Ignore partial generations, restore the last complete matched set and replay from its next quarter. Reject duplicate partition keys and report missing worlds. Test interruption during posting, file writing and pointer replacement. Compare canonical journals and final results with uninterrupted execution on the same pinned environment before accepting recovery.
