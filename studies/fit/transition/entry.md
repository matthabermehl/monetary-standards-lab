# Reopening an inactive establishment

An establishment becomes eligible after four consecutive inactive quarterly closes if it still has installed capital. At the opening of the next quarter the high-income household can acquire an eligible estate and fund a new operator at the same site. Eligible estates are considered in firm order. Entry can be disabled for a matched comparison.

The household protects its term deposits and a one-month buffer equal to one third of its previous quarter's consumption spending, rounded up to a whole tick. An estate only reopens if the household can pay both opening legs from the remaining accessible deposits.

- Seed equity is one payroll quarter at the previous quote, the model wage share and the original establishment's quarterly sales volume. The deposit transfer is rounded up to a whole tick. The household debit and firm deposit credit are equal.
- The household also pays the bank the smaller of its recorded principal loss and one quarter of the previous quote times the surviving capital and inventory. The collateral value is rounded down to whole ticks. The recovery reduces household deposits and raises bank equity by the same amount. The unpaid balance is extinguished on entry. Existing debt, reserve balances and the issuer advance carry through the transaction.

The new operator retains the estate's surviving capital and inventory, marks the establishment active, and starts with neutral confidence. Its prior closed-quarter project state and physical flows carry through as recorded. New projects, hiring and credit use the regular quarter rules. The first close under a successor carries zero confidence because the previous operator's sales do not provide a growth baseline. Existing coupons keep their inherited spread. Subsequent funding reflects the equity recovered by the bank. The four-quarter wait, payroll seed and 25% liquidation valuation are fixed experimental assumptions.

The revenue stress also uses a three-month spending buffer. A one-quarter buffer can exceed accessible deposits under the term-renewal rule. A financing constraint can therefore keep a site closed even when its assets are productive. Neither buffer is an estimated preference.

The [synthetic tests](test_entry.py) exercise multiple entrants, insufficient available deposits, remaining bank losses, zero remaining capital and exact opening balances. Run them from the checkout with the shared environment.

```sh
../.venv/bin/python -B -m unittest studies.fit.transition.test_entry
```
