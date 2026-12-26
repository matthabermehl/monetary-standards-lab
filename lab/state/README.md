# Simulation state records

The B01 fixture represents two households, two banks and one producer in two regions. It records an exit and a three-unit order with one unit filled. Whole goods, cents and satoshis have distinct scales. All values are synthetic.

From the repository root, run:

```sh
python3.12 -B tools/plan.py verify B01
```

Import the records from `lab.state`. A snapshot carries the study, world and branch for every nested record. `Period.quarter` is a simulation index that starts at zero. A stamp orders transitions by quarter, phase and sequence. The clock assigns phase numbers. Actor IDs are nonzero unsigned 64-bit integers. Event actor zero denotes a global event. Preallocated entrants may have future birth quarters. Keep exited actors to preserve cohort membership and references. Their events remain valid through the exit quarter, inclusive. Later estate actions can identify the estate as the acting entity. Orders may appear from the buyer's birth quarter onward. Historical orders can remain after exit. Active reservations must open on or after the buyer's birth and can remain through the buyer's exit quarter, inclusive.

An amount is a signed integer count of ticks in a declared unit. The registry identifies each unit by code and specifies its dimension and ticks per whole unit. An account retains its full signed balance and counts restricted ticks separately. An absent issuer denotes an outside instrument. An active reservation locks part of the restriction in the account's currency, with an inclusive opening stamp and exclusive expiry. It cannot open before the account is available. Other restrictions, such as legally protected cash, can account for any difference. The schema validates current snapshots. The ledger and clock implement settlement, release, cross-snapshot ID history and recovery.

Observations become visible at their `available_at` stamp. A snapshot rejects a future event or release. Order quantities share one unit, and an unmet amount needs a reason.

`dump_snapshot(snapshot, path)` and `load_snapshot(path)` serialize records to and from JSON schema version 1. Collections restore as tuples and records restore as frozen dataclasses. Unsupported versions, duplicate JSON keys, unknown fields, fractional ticks and invalid references fail on read. Use readers that preserve arbitrary-precision integers. The caller owns durable checkpoint publication and recovery.
