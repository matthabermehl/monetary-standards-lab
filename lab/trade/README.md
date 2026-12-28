# J01 bilateral settlement

Run the synthetic CPU checks from the repository root with Python 3.11 or later.

```sh
python3 -B tools/plan.py verify J01
```

Two regions start with 3 and 9 settlement ticks. Region A exports 7 units and wants to import 12 at one tick per unit. After receiving payment for the exports, A can prepay for 10 imports. The other 2 remain unfunded. In the financed case B lends its remaining 2 ticks to A and acquires a matching claim before dispatch. All 12 imports settle. World base remains 12 ticks in both cases.

| At trade close | A exports | A imports | A unfunded | A cash | A foreign debt | A current account |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No credit | 7 | 10 | 2 | 0 | 0 | −3 |
| Funded credit | 7 | 12 | 0 | 0 | 2 | −5 |

At maturity A has no unescrowed cash and defaults on 2 ticks. B remits 1 tick to A, which pays 1 of principal. B then writes off the remaining tick with matching entries on both books. The remittance improves A's current account by 1. The cashless discharge improves A's financial position by 1 and reduces B's by the same amount.

## Running the trade book

- Open a single-currency `TradeBook(unit, regions, credits)` with named regions, integer cash endowments and physical stocks. Prices are currency ticks per whole physical inventory tick. Each `Credit` declares the lender, borrower, principal limit and maturity before any draw.
- Pass a strictly increasing `Stamp` to each operation. The caller supplies dispatch priority through those stamps. `dispatch(when, Order(...))` fills up to available exporter stock and unescrowed buyer cash. It moves cash into buyer-owned escrow and goods from available inventory to seller-owned transit.
- `deliver(when, shipment_id)` releases escrow to the exporter and transfers the same quantity to the importer at or after the earliest arrival stamp. Only delivery enters imports and exports. `interrupt(when, shipment_id)` returns intact goods and refunds the buyer.
- `fund(when, credit_id, ticks)` makes one draw against the named lender's cash before maturity. `service(when, credit_id)` collects available cash against matured principal and preserves the unpaid claim as defaulted. `write_off(when, credit_id, ticks)` discharges recorded defaulted principal on both books. `remit(when, sender, recipient, ticks)` moves existing cash separately from shipments and principal.
- Use `snapshot()` for regional inventories, transit, escrow, claims and current accounts. `journal` dates economic outcomes and `settlement_journal` supplies the matching B03 monetary postings. The check rebuilds regional quantities from opening stocks, verifies shipment invoices and parties against the escrow postings, and reconciles each region's financial position.

The regional financial position includes wallet cash, escrow and net foreign claims. Net foreign claims sum to zero across regions. The shared base is an outside asset in this fixture and contributes separately to the world position. Regional position changes equal exports less imports plus net remittances and the signed value of write-offs. Portfolio draws and principal payments change cash and claims without entering the current account.

## F04 integration

`lab.trade.country.partition_country(country, residence)` assigns each actor from a completed [F04 replay](../country/README.md) to one region. It replays cash and both working-credit sides from E03 postings and reads household services, production and public bonds from the completed quarters. `reaggregate(rows)` adds dated regional quantities and balances. The acceptance test partitions one F04 trajectory into two regions of two people each and recovers the original money, physical and financial totals. It also compares two identical independently replayed F04 cells grouped in one region with the same cells assigned to separate regions. The first quarter contains 6,680 ticks and eight person-quarters under either grouping.

The geography check holds F04 matching fixed. The bilateral book tests trade on separate synthetic endowments. Feedback from trade into F04 production, transport costs and destruction, strategic matching, foreign exchange, interest on trade credit and empirical regional calibration remain outside these examples.
