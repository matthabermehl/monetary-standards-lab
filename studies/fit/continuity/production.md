# Sales forecasts and inventory recovery

A supplier can fill waiting equipment orders from stock in one quarter. The renewal rule then extrapolates the burst in sales and reacts to the stock drawdown in the same production plan. The [renewal diagnosis](../renewal/diagnosis.md) identifies this combination in its training-period trace. Test the two responses separately before attributing a change in output volatility to either one.

## Planning rule

At the start of each quarter, each firm combines current capacity with a forecast built from completed quarters. All sales, stocks and production are measured in physical lots. The switches apply to all three monetary arms.

| Component | Renewal rule | Alternative |
|---|---|---|
| Sales forecast | Last quarter's total sales | Last quarter's household and public deliveries plus the median of the last three quarters' supplier equipment shipments |
| Inventory adjustment | Plan to close 30% of the gap to target stock | Plan to close 15% of the gap to target stock at each quarterly review |

The smoothed forecast treats one quarter of unusually high or low equipment shipments as temporary. A sustained shift enters the forecast after two completed observations at the new level. At opening, repeat the earliest observed level to fill the three-quarter window. Equipment volumes include own-supplied lots because they draw on physical stock. Household short orders retain the renewal allocation by opening sales shares in both forecasts. The three-quarter window and halved adjustment rate are imposed design probes.

The planned lot count still starts from 75% of capacity plus 25% of forecast sales scaled by the existing growth factor. The stock adjustment uses actual inventory relative to 20% of capacity, adds production when stocks are low and subtracts production when stocks are high. Rounding, the zero floor and the 115% capacity cap apply to all four switch combinations. Closed estates have zero operating capacity. A plan changes quantities passed to funding and payroll calculations. The inventory identity still uses actual production and actual sales. Project approvals, supplier clearing, capital installation and settlement use their existing quantity and cash rules.

## Synthetic release probe

A plant with capacity of 1,000 lots, stocks of 200 lots and normal quarterly sales of 600 final and 400 equipment lots fills an extra 80 equipment lots from inventory. It ends the quarter with 120 stock lots. At constant capacity and growth factor of one, the next plan is as follows.

| Smooth equipment sales | Phase inventory recovery | Next production plan | Increase over baseline |
|---|---|---:|---:|
| No | No | 1,044 | 44 |
| Yes | No | 1,024 | 24 |
| No | Yes | 1,032 | 32 |
| Yes | Yes | 1,012 | 12 |

The remaining increase under both switches comes from the actual stock drawdown. Repeated equipment releases within three quarters can enter the median. Slower replenishment also keeps stocks further from target during a sustained shortage. Both tradeoffs matter when evaluating production and deliveries in the full simulation. The synthetic probe measures the immediate planning response and supplies no historical calibration evidence.

From the study repository root, run `../.venv/bin/python -B -m unittest studies.fit.continuity.test_production -v`. The suite exercises the pulse, a sustained equipment step, final and unfilled household orders, stock gaps in both directions, closed estates, the capacity cap and the exact renewal expression.
