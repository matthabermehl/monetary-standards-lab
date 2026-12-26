# I04 · Venture projects and risk capital

Run the synthetic acceptance examples from the repository root.

```sh
python3 -B tools/plan.py verify I04
```

| Example | Result |
|---|---|
| Invest 20 at a pre-money value of 80. A funded acquisition leaves 50 for shareholders. | Common equity receives 10. The 1× nonparticipating preference receives 20. At an exit of 120 it converts and receives 24. |
| A second investor pays 20 for a 25% stake after a verified milestone. | The founder and first investor move from 80% and 20% to 60% and 15%. A cheaper loan can preserve the original stakes. Removing second-round funding leaves the first milestone in the record. |
| Change a financed proposal's resources, dates or precommitted shock. | Late materials delay verification. An impossible schedule attracts no advance. A technical failure consumes the same research inputs as a successful test of that milestone. |
| A named buyer pays 7 for a failed venture with 20 of unpaid debt. | The creditor recovers 7 and records a loss of 13. An unfunded bid leaves the estate and claim open. |
| A working design yields five service units per operating lot against three at the reference technology. | A paid order using two lots delivers ten units. A separate adopter needs its own cash and operating input after the diffusion lag. Raising the acquisition price leaves both physical service traces unchanged. |

## Inputs and priority

Pass the same immutable proposal roster, project IDs and milestone shock values to `lab.venture.replay` in each comparison. The caller precommits one exact uniform value per `(project_id, milestone_index)`. There is no venture draw channel in the shared registry. The fixture supplies the addressed draws directly and uses no sequential generator. A milestone uses its own draw only after the required purchases and elapsed quarters. New stages can raise capital from the quarter following verification. A proposal that no longer has enough time for all remaining stages cannot raise another tranche. Results retain every proposal, including those without funding, those that fail, and those awaiting financing or exit at the horizon.

Cash is in integer ticks of a supplied currency unit. Every project has a distinct opening-zero account. Founders, lenders, investors, buyers, adopters and suppliers use named prefunded accounts. Each quarter services existing amortizing D01 loans before new funding and research. Older tranches receive available interim cash first. Research buys limited dated skilled hours, material lots and equipment-use lots. Shared supply is allocated by stable proposal ID, with lower prices and then supplier-lot ID determining the available input order. Partial purchases carry toward the milestone. Each purchase consumes the specified resource and pays the supplier. A zero-capital stage can spend retained project cash.

## Quotes and control

A funding offer matches the stage's stated capital requirement. Founder savings, loans and equity compete using the latest published forecast for that stage while its expected exit is still in the future. The forecast is a weighted distribution of gross cash available at exit, excluding future tranches. In valuation, project loans accrue without interim collections until exit or expiry, whichever comes first. Actual debt services against cleared cash each quarter. The quoted investor value discounts expected exit receipts and subtracts the contribution. Offers must cover the declared premium above liquid cash. The founder chooses the highest discounted residual after any founder contribution, subject to a minimum voting share and a strict outside-option comparison. Explicit pre-money offers use `post_money_share`. The optional `stake_grid` supplies 5% through 95% alternatives. The smallest qualifying equity stake ordinarily gives the founder the largest residual for a given amount and security. Voting rights follow equity percentages in this fixture.

## Deployment and exit

A direct market deployment after technical verification pays for operating lots and any stated licence. It records service units from the physical input quantity and the supplied technology. Spillover orders follow the first commercial deployment by at least the stated lag and require an external adopter with its own dated budget and inputs. A successful project without a funded order remains uncommercialized.

The highest eligible funded acquisition bid transfers the design rights. An eligible liquidation bid buys a failed venture's estate. The sale and payouts settle together using the named buyer and the project's remaining cash. Exit creditors share cash pro rata ahead of equity. The venture supports one nonparticipating preferred lot and any number of common lots. Fair fractional shares use largest remainder by immutable lot ID. Open claims and losses are visible, including sub-tick loan rounding when a sale closes a running schedule. The closing cap table of an exited company records the seller's historical equity. The buyer holds the acquired rights.

These paired cases impose forecasts, proposal classes, technical risk, opportunities and service coefficients. The module does not set aggregate productivity, invent settlement funds or change the country engine's balance sheet. Forecast values and bid prices do not deliver inputs or services. Dated forecasts, one settlement currency, one nonparticipating preferred lot, orders for an asset acquisition and direct spillovers define this reference. Capital-market calibration, alternative voting contracts, operating forecasts and country-level integration require separate work.
