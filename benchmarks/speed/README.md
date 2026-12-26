# H02 CPU reference profiles and cohort recovery

## Workloads and acceptance

Each public synthetic F04 workload runs both fixed-base labels (`B` and `K`) on the same six-quarter country inputs. Each country has three households and four people.

- `baseline` uses the published country tape, including the first-quarter bond auction.
- `credit-freeze` starts the factory and public buyers without cash or opening finished goods. Demand is 20 goods per quarter and new advances close after quarter 1.
- `labour-stop` removes all available workers in quarter 3 of the baseline. Workers are available again in quarter 4.
- `reserve-limit` repeats the baseline with 20 opening bank reserve ticks. The opening loan request exceeds capacity.

Run the same cases in serial and with two spawned CPU workers, submitting the workers' cases in reverse order. Each mode has one cold process and five timed repetitions after the initial pass has warmed that mode. Each repetition starts from fresh model state and writes complete checkpoint traces. Acceptance requires byte-exact equality of all ordered settlement, money and fiscal entries and all quarterly diagnostics across modes, warmed runs and recovery. F04 cash and nominal and real GDP gaps must all be zero. The two fixed-base labels must agree field for field after normalizing the label. Equal labels in this control cannot establish a policy effect. There is no speedup threshold.

Check population stability separately through D04's `tools.replay_housing.replay`. Use one shared regional rental queue and 33, 133, 533 and 2,133 two-person families, all arriving at once. Each of eight quarters adds `floor(N/10)` rental slots for N households. Families earn 100 ticks each quarter, pay 30 ticks in rent when housed and buy the same available and affordable non-housing services. Returning tenants stay housed. Housing accounts for one quarter of the reference basket, and a household's people share its shortfall. Prices, goods, wages and the dwelling supply schedule are imposed. Larger runs add households to the same interacting pool.

For quarter `q`, `N - q × floor(N/10)` households wait. The mean person-quarter share without housing approaches `11/20`, and mean essential shortfall approaches `11/80`. Require equality to the finite-population formulas at every size, decreasing absolute errors, and a largest-size error at most `1/1000` for headcount and `1/4000` for essential shortfall. Check total liquid ticks against the unused rent and keep exactly `16 × N` person-quarters per run. Each size has its own cold start and five warm repetitions. These sizes all leave a remainder of three when divided by ten. Multiples of ten hit the limit exactly. This tests indivisible rental slots under a fixed scaling rule and does not establish the tolerances for every larger N or a population threshold for F04 or H1.

The fixture has no simultaneous depositor withdrawals, insolvent intermediary, repair queue or calibrated inputs. F04 makes an indivisible matched pair the restart unit because its public entry point replays a whole country path. B04 separately exercises quarter-level restart on its own fixture.

## Run and recover

From the repository root with the existing NumPy dependency installed, on macOS or Linux:

```sh
python -B tools/plan.py verify H02
python -B -m benchmarks.speed profile > h02-profile.json

scratch=$(mktemp -d)
python -B -m benchmarks.speed cohort "$scratch/full"
python -B -m benchmarks.speed cohort "$scratch/resumed" --interrupt during-write
# The interrupted process exits with status 75. Start a new process.
python -B -m benchmarks.speed cohort "$scratch/resumed" --resume --workers 2 --reverse
diff -r "$scratch/full" "$scratch/resumed"
```

Omit `--workers` to use the serial CPU reference. A coordinator writes one complete B/K pair at a time locally. It syncs the staged file, replaces the pair's final file atomically and syncs the directory. Restart checks the original fixture, source and dependency fingerprints and checks each pair's configuration and trace checksum before reusing it. An incomplete pair starts from its opening balances. The acceptance test starts new processes after exit between arms, midway through a staged write, and after atomic publication. It compares every field against a clean cohort and confirms that a reordered journal or a valid trace copied from another configuration blocks recovery. The checks exercise process exits on a local filesystem. They do not simulate host power loss.

The profile launches a fresh interpreter for each cold measurement, including worker startup and shutdown where applicable. Each warm series uses a separate interpreter with one priming pass and five measured passes. The two-worker mode retains its spawned pool across warm passes. Every country pass starts four fresh pairs, serializes their complete journals and quarterly reports, writes and syncs the files, and reads them back for exact replay checks. The phase breakdown sums per-pair wall times for simulation (including built-in accounting checks), extra validation and encoding. These phase sums can overlap across workers. Timed cohort wall includes coordinator publication and replay verification. The housing runs execute D04's per-family reconciliation and write the aggregate report. Numerical library threads are limited to one in profile subprocesses.

## Measured results

[Raw CPU samples](profile.json) use Python 3.12.16 and NumPy 2.3.5 against the F04 reference reviewed at `b69e917`. Times are seconds. The RSS column sums the coordinator lifetime peak and sampled lifetime peaks of any workers in the pass, then takes the largest observed sum. Worker peaks need not occur at the same time. RSS includes interpreter and library overhead. It excludes filesystem cache and does not measure total system memory.

| Workload | Cold process | Warm median (min–max) | Observed RSS envelope (MiB) | Saved bytes per run |
|---|---:|---:|---:|---:|
| F04 serial, four pairs | 0.365 | 0.135 (0.133–0.140) | 53.39 | 1,145,292 |
| F04 two workers, four pairs | 0.573 | 0.080 (0.079–0.085) | 143.27 | 1,145,292 |
| D04 shared queue, 33 households | 0.244 | 0.0048 (0.0045–0.0049) | 43.55 | 189 |
| D04 shared queue, 133 households | 0.261 | 0.0189 (0.0187–0.0229) | 43.75 | 199 |
| D04 shared queue, 533 households | 0.316 | 0.0754 (0.0739–0.0789) | 44.19 | 200 |
| D04 shared queue, 2,133 households | 0.547 | 0.323 (0.312–0.335) | 47.97 | 201 |

The warm medians give fixture throughputs of about 107,000 serial and 180,000 two-worker complete pairs per hour. Both modes produced identical results, including on the cold passes. Starting and shutting down the worker pool took enough time for the serial mode to finish the cold cohort sooner. Use the serial measurements for the single-process fallback and the two-worker memory envelope for this repeated fixture. These rates apply to four small predetermined country paths. They supply no estimate for a calibrated study or H1.

| Households | New slots per quarter | Person-quarters without housing / total | Mean essential shortfall | Headcount gap to limit |
|---|---:|---:|---:|---:|
| 33 | 3 | 312 / 528 | 13/88 | 9/220 |
| 133 | 13 | 1,192 / 2,128 | 149/1064 | 27/2660 |
| 533 | 53 | 4,712 / 8,528 | 589/4264 | 27/10660 |
| 2,133 | 213 | 18,792 / 34,128 | 87/632 | 1/1580 |

The largest population has a mean shortfall gap of `1/6320`. Both gaps meet their target on the predeclared sizes. The deliberate 2,139-household case exceeds both targets because `floor(N/10)` leaves a larger fractional capacity gap, even though the population grows. This is a sensitivity of the fixed rental supply rule.
