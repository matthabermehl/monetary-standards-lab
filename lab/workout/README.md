# D02 · Workout and housing disposition

This synthetic policy uses exact integer settlement ticks in one caller-specified
currency. Quarters count from the D01 origination date. The policies below are
model assumptions.

Start with `Servicing(originate(terms))` and call `service` once per quarter
with verified earnings and cash already cleared above protected spending.
The D01 payment records principal, interest, rounding and cash. The workout
module ages the arrears memo oldest first and tracks a cure when the remainder
clears. A permitted reduction in required service creates no arrears. The
default rule counts consecutive closes with outstanding arrears. The default
threshold is two and can be set to one or four for sensitivity. The scheduled
expiry is recorded separately if it occurs on the same close as the threshold.
Servicing uses D01's gross-balance path with the zero-recovery pilot disabled.

`open_estate` consumes the default or expiry decision and transfers the full
unpaid D01 tick balance into a first-rank claim. The arrears remain a memo.
Interest freezes at the handoff. Any remaining sub-tick interest carry is
reported as terminal rounding. An allowance is a separate opening contra-asset.

Run `auction` in the next quarter and continue quarterly. After the configured
delay, the highest offer covering the reserve and costs wins if the offer is
for this asset, currently valid and fully funded. Expiry is inclusive. Offer
IDs are unique stable integers, and the smallest ID breaks a price tie. A
quarter with no qualifying bid keeps the gross balance, allowance and collateral
in the listed estate. Costs are deducted only at a settled sale. Creditor
recoveries follow the lien ranks, then unsecured claims share any remainder
proportionally. Largest remainders and then the smallest claim ID resolve
fractional ticks within a rank. The borrower receives any remaining surplus.

The opening estate holds title while the borrower retains the original unit
of occupancy service until sale. Title transfer records displacement at the
sale quarter and removes that original unit of housing service. A replacement
rental or purchase requires its own market transaction.

With nonrecourse, the sale discharges the unpaid claim balances. With recourse,
the remaining balances stay open for the stated number of quarters after sale.
Collect at most the share of verified, cleared gross earnings left after
protected spending. The cap rounds down. Share each collection pro rata across
the remaining balances after extinguishing the lien priorities at sale. On the
final eligible quarter, apply collection before discharging any deficiency.
Listed and recourse estates remain reportable at the horizon.

Each claim movement satisfies opening gross balance = recovery + unpaid
closing balance + discharge. It reports allowance used against the loss and
allowance released as the balance falls. For a 100-tick claim, an 80-tick sale
and a 5-tick cost produce 75 cash and a 25-tick nonrecourse loss. An opening
10-tick allowance absorbs 10, leaving 15 incremental loss at disposition.

The module is a single-estate calculation and returns immutable payment,
title and claim instructions. The caller owns actual reservations, clearance
and posting of cash and title, along with authority, unique estate ownership
and cancellation of losing bids. Publish the transition only if those postings
commit. B04 integration, a rental market and creditor balance sheet effects
remain separate work.

From the repository root, run the synthetic acceptance workflow.

```sh
python3.12 -B tools/plan.py verify D02
```
