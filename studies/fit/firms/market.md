# Settlement of supplier invoices

[Clearing](market.py) uses the same five buyers and sellers in every arm. Each row of the [supplier map](../network/suppliers.md) describes a buyer's investment mix. The columns are producers. This is a mapping from asset classes to likely suppliers. The transactions are real transfers between simulated accounts. The Canadian data do not identify counterparties or imported content.

1. Split approved orders by row using integer largest remainders. Self supply consumes real goods and requires no cash transfer. Each buyer can spend only cash available after debt service, borrowing and payroll. Reduce unaffordable external orders proportionally.
2. Ration each seller's deliveries proportionally against opening usable stocks plus funded production. Self demand competes under the same rule. Exact ties follow the prior sector order. Distinguish the lots cut for insufficient buyer funds from those lost to supply shortages.
3. Transfer each external invoice at the common price. Buyers cannot reuse supplier proceeds or released funds within the clearing round. Each buyer's deliveries increase its installed capital once. Each seller's shipments leave available stock once. Self supply contributes to realized volume and confidence while generating no cash receipts.
4. Allocate combined public and household purchases by opening investment weights. If a preferred seller runs short, redistribute the remaining demand by available stock. Pay only actual suppliers. Hold any unsold goods as inventory. Failed estates cannot sell or spend.

Each business closes with its own available cash less purchases plus receipts, dividends deducted separately. Gross payments cancel across firms. Total production equals investment plus public and household purchases plus the change in inventories. Summing intermediate cash flows again would overstate output.

[Synthetic tests](test_market.py) reconstruct settlement independently, including insufficient cash, self supply, large balances, quantity rationing, malformed inputs and a one-tick posting error.
