# Why did both construction firms close?

The original conversion put corporate cash at 0.223 quarters of model payroll. The [new Canadian estimate](finance.md) assigns 0.524 quarters. Both the total and its allocation changed, so comparing only those two cases cannot separate them.

The [opening experiment](opening.py) replays the same eight quarters of 1995–96 activity under seven allocations. It keeps the total deposits of the economy fixed. Each extra tick held by firms comes from household deposits. All allocations precede the same trade-credit, term-deposit and mortgage steps. No intervention adds loans or forgives an obligation. The two unchanged allocations must reproduce every row and state of the corresponding run-in.

| Total corporate cash | Division among firms | Construction cash, billion ticks | Construction defaults | Firms operating at split | Planned production unfunded, lots |
|---|---|---:|---:|---:|---:|
| Old | Old | 20.12 | 2 | 9 | 361,805 |
| Old | New overall weights | 16.91 | 2 | 9 | 362,052 |
| Old | Old industry totals, new within-industry weights | 20.12 | 2 | 9 | 357,261 |
| New | New | 39.77 | 0 | 10 | 73,626 |
| New | Old overall weights | 47.33 | 0 | 10 | 48,138 |
| New | New industry totals, old within-industry weights | 39.77 | 0 | 10 | 81,809 |
| Industry sales rule | 1994 cash per dollar of external sales | 20.92 | 2 | 9 | 325,493 |

**The cash total separates the default outcomes in these tests.** Changing the allocation at the old total leaves both construction firms unable to continue at the second transition in 1995 Q3. A successor reopens one site at the sixth transition in 1996 Q3, after four closed quarters. All ten firms survive at the new total under every tested allocation. Even there, the distribution matters for the production shortfall. These seven comparisons do not establish a universal cash threshold.

The old total uses the prior corporate revenue conversion. Its allocation follows the prior sector profiles and within-sector split. The new total uses imputed payroll at 1994 sector-specific coverage ratios. The final check uses those same sectors' external sales instead and funds 0.251 quarters of model payroll. Its two defaults point to the importance of the denominator. Gross enterprise revenue and payment for modeled value added have different economic coverage.

The simulated firms are representative plants. These failures are consequences of the model's payment order and financing constraints. They do not indicate that the Canadian construction industry closed in 1995. The additional comparisons were prompted by the opening pilot and were excluded from the calibration score. [All opening experiments](report.json) · [Supplier and recovery results](README.md)
