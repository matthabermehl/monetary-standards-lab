# I02 manufacturer menus and warranty service

Run from the repository root with the existing reference Python environment.

```sh
python3 -B -m lab.products
python3 -B tools/plan.py verify I02
```

The synthetic fixture has two buyers and two brands. Each buyer can buy one washer or take an outside option. A separately specified fault occurs after the sale window closes. I01 settles machine titles and actual laundry service in both quarters. Amounts are integer LAB ticks. Products use whole manufacturing goods and slots, and repairs use part packages and technician hours. Delivered laundry is measured in kilograms. A fixed consumption basket costs 400 ticks in the standalone case.

| Scenario | Chosen assembly | Sale prices | Parent HHI | First fault | Unsettled promise | Laundry delivered to claimants |
|---|---|---|---:|---|---:|---:|
| 6% expected covered failure | Sealed | 700, 700 | 1/2 | Covered | 0 | 10 kg |
| 10% expected covered failure | Modular | 700, 700 | 1/2 | Covered | 0 | 10 kg |
| 10%, joint parent | Modular | 760, 760 | 1 | Covered | 0 | 10 kg |
| 10%, realized parts stockout | Modular | 700, 700 | 1/2 | No parts | 40 ticks | 0 kg |

## Posted offers and entry

A manufacturer chooses a technology, price, replacement part margin, warranty and service access from its finite menu. The fixture supplies the finance available before sales and requires that inventory, production slots, capacity, fixed costs, unit costs and escrow can all be covered. Candidate entrants have the same choices and must cover their entry costs. Each owner jointly tests the menu combinations of every brand it controls. The solver updates owners in ID order and allocates funded demand, including stock rationing, in buyer ID order. A repeated profile or exhausted sweep limit carries no authority to settle. This is a bounded best-response exercise. Both inactive and last-offer starts arrive at the same baseline prices. These runs do not establish a unique equilibrium for arbitrary menus.

An informed buyer incorporates expected uncovered repair bills and an expected inconvenience cost for a closed repair network. An uninformed buyer uses posted prices and an explicit brand preference. The information gate uses the publication quarter. A future disclosure does not affect today's sale. Production plans use the design's stated failure probability and an ex ante repair availability assumption. Actual faults, parts, technician capacity and payer insolvency are separate post-sale inputs. A known expected stockout can reduce anticipated aftermarket income, and no part markup accrues for a buyer whose opening cash cannot pay for it after purchase.

The producer score uses sales less production and entry costs and the expected net cost of a claim. It includes the opportunity cost of escrow as a separate fraction of committed cash. At an unchanged price and sale, modularity adds 12 ticks and saves 200 on one covered fault. The manufacturer breaks even at 6% and saves 8 ticks at 10%. When the buyer pays and has no repairability information, the maker's repair saving disappears. A separate funded demand comparison gives informed buyers a reason to pay for modularity, a more reliable design or access to independent repair. Design probabilities are synthetic underwriting inputs. The realized fault tape supplies the same explicitly dated fault in the threshold comparison.

## Repair delivery and funded promises

A sale can attach a full repair promise through the next quarter. The forecast liability is the face amount times the design's failure probability. A manufacturer with a warranty can offer open manuals and parts access at a stated support cost. Closed access gives the authorized shop exclusive access in this fixture. Open access routes to an independent shop with sufficient hours before trying the authorized shop. Both need a shared part package. A repair posts the manufacturer's parts margin once, pays a named technician workforce 10 ticks per hour and pays a named supplier for the remaining inputs. Unused parts and labour remain available. I01 records actual delivered cycles, unmet laundry and the repair queue.

Each promised sale has its own escrow. Escrow funding reserves cash and does not count as a repair expense. A realized claim that can obtain parts and a technician draws from escrow, the solvent maker and then the solvent guarantor. Only a fully funded repair vector moves money to the temporary clearing account. Otherwise the buyer can pay the whole repair if affordable. Insolvent parties retain their balances in the trace and cannot authorize new warranty outlays. Escrow is released when the bounded exposure ends without an open claim. An unfulfilled promise, unresolved award and retained escrow stay visible even if a household finances its own repair. Guarantor cash is an identified opening endowment in this fixture.

A firm can select strategic denial under weak enforcement and retain the repair cost it would otherwise have paid. Realized harm stays in the household and warranty records. Under strong enforcement an attempted denial leaves the normal promise in force and creates an 80-tick compensation claim on the manufacturer. Payment is limited by its remaining settled cash. Marketed promises and realized amounts have separate fields. Expected claims and the escrow opportunity cost are not cash postings. Every opening and closing wallet, including the resource supplier, repair network, guarantor and escrow, reconciles from the journal.

## Country boundary and limits

`Resources.from_country` can price baskets with a prior observed F04 CPI and cap production with the dated unsold stock and an explicit eligible labour supply net of F04 commitments. It maps an uncommitted slot to one possible production slot and one independent repair-hour in the following service phase. Product resource consumption and remaining capacity are reported separately. The standalone replay uses an invented resource budget. The F04 adapter demonstrates a dated opportunity-cost constraint and does not feed a product market back into a country trajectory.

This fixture covers one sale window, one potential fault per washer and one service window, with no discounting between those dates beyond the supplied escrow opportunity cost. It does not measure manufacturer solvency hazard, future parts replenishment, long-run warranties, repeat entry, use or resale, correlated failures, general equilibrium or historical outcomes. The tests include a deliberate corrupted I01 balance and require it to fail before a product result can publish.
