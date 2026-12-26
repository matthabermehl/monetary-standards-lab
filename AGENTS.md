# Working in Monetary Standards Lab

Read [README](README.md) and the relevant stage in [PLAN](PLAN.md). The research design is a draft. Never manufacture a result or change a scientific criterion to get a green build. Use the [work register](protocol/work.json) for dependencies, write areas and concrete acceptance. [Study settings](protocol/study.json) define the proposed H1 design. Report contradictions for resolution with an example and a suggested correction.

## Orchestrator

1. Start in the repository root. Inspect the branch, remote and changes. Keep private files, access details and credentials outside the project. Use only the explicitly authorized personal owner for remote writes. Do not use any organization account or copy a private workspace. Verify owner and destination before publication.
2. Run the following offline commands. The initial graph has A01, A02 and A03 ready. They can run in parallel. Assign each a separate workspace or worktree, one builder, one independent reviewer and one integration owner for shared types and manifests. Do not parallelize edits to a shared file.

```sh
python3 -B tools/plan.py check
python3 -B tools/plan.py next
python3 -B tools/plan.py show A01
python3 -B tools/oracle.py
python3 -B -m unittest discover -s tests -v
```

3. Hand a worker the task record, [interface agreements](docs/ENGINEERING.md), prerequisite revision and only the necessary chapters. Separate a large task into smaller reviewed commits behind the same acceptance test. If unresolved prerequisites block a task, advance another ready item. Code for a narrower methods note may continue when an empirical claim is blocked. Record the limitation. Never mark an unverified dependency passed to unlock the graph.
4. Integrate small changes, inspect diffs and rerun new and affected earlier tests in a clean checkout. Require a separate economic review of any changed contract, institutional rule, calibration or interpretation. A code agent can inspect consistency. It cannot supply external expert endorsement. Retain the failed cases and record material decisions in tracked notes. Invalidate dependent receipts if a prerequisite materially changes.
5. After acceptance, update [reviewed.json](protocol/reviewed.json) with a mapping keyed by ID. Keep only passed tasks in this file. Each value has decision equal to pass, distinct builder and reviewer identifiers, the reviewed revision and the relative path to evidence or a public record. The checker validates structure and dependency closure only. Independently verify that the revision, evidence, tests and actual reviewer exist. Do not place private identities or machine logs in the public register.
6. Stop at a failed relevant gate and preserve the evidence. A methodologically failed gate can warrant publication of the negative result. Update the delivery forecast with completed tests, blocked dependencies and measured resource costs. No automatic confirmation or full-device run.

## Worker packet

> Implement one ID from the current ready set. Read its sources and fixture. State your economic assumption and units. Work only in the assigned area and its acceptance test. Write a failing example first, then the smallest implementation, then a deliberate violation. Keep adjustments to shared types in a separate request. Report the paths, commands, actual outputs, deliberate failure, limitations, changes of assumption and the first unexplained discrepancy. Do not update receipts, access held-out outcomes, publish, reserve hardware or alter another worker's files.

Every task delivers a directory, reproducible instructions and the exact stdlib discovery entry point listed as its test. For a Julia or data task, the Python acceptance test invokes the pinned external command and inspects its output. Test the real artifact. An unavailable dependency is a reported block. A synthetic smoke check cannot stand in for an empirical validation.

```sh
python3 -B tools/plan.py show D01
python3 -B tools/plan.py verify D01
```

The second command intentionally fails until a worker has built D01. It checks only that task. Integration also requires the graph, regression suite, relevant earlier checks and independent review. The oracle is a reference only. Implement future production arithmetic independently. Never import its answers into the simulator.

## Review checklist

- Are all units, dates, actors, treatment rules and comparators explicit? Does the example genuinely fail under a sign, priority or ownership error?
- Can another implementer trace cash, goods, services, debt, defaults, funding, credit exclusions and resource costs? Has the denominator lost any people?
- Does a name-only change preserve every outcome? Can an agent access future information? Does a failed branch consume someone else's random draws?
- Has any data crossed the training, development or evaluation boundary? Do computed results match the evidentiary label?
- Can the smallest case be reproduced on CPU? Does the evidence include the negative or contradictory result? Are all external artifacts eligible for release?

Use exact integer accounting and addressed randomness. Do not hide losses with floors, residual buyers or equilibrium fallbacks. No raw third-party archives, personal notes, upstream private materials, secrets, hardware inventory or production traces in Git. Keep public synthetic fixtures small and labelled.
