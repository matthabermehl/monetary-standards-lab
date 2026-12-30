# How an oil shock reaches residential construction

The PR #18 developer already uses vacancy, rents, property prices and mortgage rates. Equipment collateral affects commercial approval separately. Yet a single denied commercial repair could veto all expansion by the same firm. At delivery, all repairs competed ahead of all expansion. These two later steps transmit a commercial shock to housing even when a developer's initial screen is unchanged.

## Controls

* The fiscal reference admits repairs before expansion within each of two existing limits, residential and commercial. The commercial limit includes equipment, intellectual property and nonprofit assets. `pooled_admission` restores the commercial repair veto. Neither rule adds cash or increases either limit.
* `neutral_project_oil` holds the commercial oil impulse and collateral multipliers at one. General external demand and equipment price changes stay on their original paths. `neutral_bank_oil` independently removes the collateral haircut on the two extraction borrowers at bank underwriting. Neither intervention changes trade's oil signal or reverses earlier decisions. The four combinations measure the interaction between the two interventions on matched histories.
* `residential_priority` pays for residential repairs and expansion before commercial repairs and expansion from a contractor's fixed physical receipt. Total delivery and cash in that settlement stay unchanged. The allocation affects subsequent wear, productive capital and credit. It can displace business renewals.

The firm still faces one financing decision and a common supplier market. Credit denials and supply shortages can be measured separately across private orders. Within a class we can follow requests, approvals and deliveries. We cannot separately assign the two causes of a delivery shortfall to housing without a more detailed credit ledger. Incomes, defaults, equipment stocks and the price of mortgages also change along each path.

## Checks

`projects.executions` records the actual repair and expansion mix. A receipt that funds residential expansion while a business repair remains unpaid must leave the business wear outstanding. The next period uses those category receipts to reconstruct wear. With all controls disabled, the planner reproduces the earlier decisions and allocations exactly.

`python3 -B -m unittest studies.fit.fiscal.test_projects -v` covers five synthetic cases including a commercial collateral refusal, a five-lot reallocation and three quarters of market clearing. In the first quarter of that example, 104,754 approved lots yield 25,713 deliveries, 62,123 financing denials and 16,918 supply shortfalls. Priority raises housing deliveries from 8,701 to 19,900 within the same total. The ledger checks payments, deliveries, stocks and maintenance. This example establishes the mechanism. Historical results are reported [separately](README.md).
