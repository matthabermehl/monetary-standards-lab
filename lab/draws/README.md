# Addressed simulation draws

This is the NumPy Philox 4×64 CPU reference specified in [the compute plan](../../docs/COMPUTE.md). The address version covers field widths, key and counter layout, the first raw word from each address, and its conversion to one binary64 uniform strictly between zero and one. The dependency pins the numerical reference used by the golden vectors. Other Python and NumPy versions should reproduce the vector set before being used to compare studies.

From the repository root, install the dependency in an isolated environment and run the acceptance checks.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r lab/draws/requirements.txt
.venv/bin/python -B tools/plan.py verify B02
```

## Assign addresses before drawing

Use `DrawAddress(study, world, actor, peer, period, channel, slot)`. The study and world occupy 64 bits each. So do the actor, peer and slot; the period and channel occupy 32 bits each. Use simulation quarter for quarterly innovations, actor zero for global draws and peer zero when a counterparty is absent. The API accepts every in-range address for replay and golden vector comparison. Callers use the registry to allocate the addresses for their mechanisms.

The first study IDs are 1 for training, 2 for development and 3 for held-out work. Assign world IDs in advance within study and use the same world IDs in each matched policy arm. The golden data are synthetic examples. They do not access any study results. Channel 1 is reserved for global shocks and channel 2 for earnings innovations. Channel 3 identifies durable failures. Use the machine serial in the actor field, peer zero, the current quarter, slot 0 for occurrence and slot 1 for cause. Resale preserves the serial.

Channel 4 ranks applications within equal-risk cells. Use the applicant ID as actor, lender ID as peer, the decision quarter and a stable need ID as slot. Reuse the rank across rival price updates and capacity comparisons. A rejected or absent applicant leaves all other ranks unchanged.

Allocate a separate channel for each new mechanism. A model must document component and retry slots before running it. Changing a policy name cannot change a draw address.

`validate_addresses(plan)` rejects duplicates in one arm's complete manifest. Validate that plan before splitting it into batches or resuming. `draw_batch` also checks the batch it receives and returns draws in request order. Replaying one address with `draw`, including across different arms, is deterministic and intentional. The clock owns checkpoint position, and there is no mutable generator state to persist.

## Stable actor IDs

Use `initial_actor_id` to verify initial actors lie between 1 and 2⁶³ − 1. Allocate potential entrants with `potential_entrant_id(origin, birth_cohort, candidate)`. It sets the high bit and encodes the three stable unsigned indices in 12, 32 and 19 bits respectively. Assign immutable origin numbers and candidate numbers before selection. An actor keeps that ID after relocation and exit. Multiple references to a candidate use the same ID. Treat repeated IDs among entity rows as invalid under the state schema. Equal high-bit entrant IDs in matched worlds represent the same preallocated opportunity. The world part of their draw address separates unrelated realizations.

[Golden vectors](golden.json) include the published actor 42 vector, another partition, a retry, a global draw, a named counterparty and maximum-width fields. They store the raw integer in decimal and the uniform as an exact hexadecimal floating-point string. The suite exercises reordered and skipped actors, batch splits, a fresh-process checkpoint restart, duplicate addresses and overflowing fields. Future distribution transforms need their own numerical checks.
