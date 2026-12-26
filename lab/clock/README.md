# Two-quarter clock and replay

The public synthetic example uses one tick per unit of base currency. The
buyer starts with 15 ticks and the employer with 5. The employer owes 8 and
pays 5. The remaining 3 stays on a bilateral wage claim naming the firm as
obligor and the buyer as holder. A purchase clears for 5 and changes title
once. A separate reservation expires at the next opening. Its replacement
is cancelled when the delivery fails. Both closes reconcile 20 base ticks.
The fixtures use one B02 global shock draw per quarter, available from
opening. The fixed contracts do not respond to that draw.

From the repository root with the B02 NumPy dependency installed, use a
fresh scratch directory.

```sh
python3.12 -B tools/plan.py verify B04
scratch=$(mktemp -d)
python3.12 -B -m lab.clock "$scratch/full"
python3.12 -B -m lab.clock "$scratch/resumed" --crash-quarter 1
python3.12 -B -m lab.clock "$scratch/resumed" --resume
```

The injected interruption exits with status 75 after allocation and before
settlement. The final manifest in each directory points to byte-identical
`trace.json` files. The other failpoints are `after-posting`, `during-trace`, `after-trace`,
`before-pointer`, and `after-pointer`. Select one with `--crash-stage`.

The clock exposes frozen B01 snapshots at opening, payroll, allocation,
delivery and close. Observations appear at their release stamps, and expired
reservations are cancelled at phase boundaries before snapshots are built.
Cash wages clear oldest due claim first, then explicit priority and claim ID.
The wage-claim table pairs employer payable and worker receivable separately
from settlement cash. Allocation uses the current title snapshot and clears
by priority and order ID. One live order may reserve a whole asset. Delivery
uses B03 to settle the reservation and change title atomically or to cancel
the hold with a reason. Close checks the ledger, cash stock, wage balances,
reservation locks and the conserved title capacity.

The POSIX checkpoint writer syncs one new generation at a time, retains older
generations, and atomically switches the manifest pointer under an advisory
writer lock. The manifest records the input digest, software and dependency
identity, addressed draw registry, environment, units and checkpoint digest.
Recovery validates the latest published generation and rebuilds its exact
trace from the recorded synthetic input and reference code before advancing.
This bounded replay starts from opening and is intended for small audit runs.
The example has scripted whole-asset orders, uses fixed-stock cash settlement,
and leaves bank policy and general market behavior to subsequent modules.
