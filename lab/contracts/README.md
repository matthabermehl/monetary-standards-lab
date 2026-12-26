# Fixed and earnings-linked loan schedules

The schedule takes original principal, verified earnings and cleared funds above protected spending in integer settlement ticks of the same loan currency. The caller supplies the currency and posts the cash and loan entries. Quarter numbers are relative to origination. Rates and the cap share are exact fractions. `quarterly_coupon` converts an effective annual coupon using 50 significant decimal digits for the fourth root and preserves small signed coupons near zero. A quarterly rate supplied directly is used exactly.

`originate` sets the level instalment from the contractual rate and amortization horizon. `advance` returns a new state and a payment record for the next quarter. It accrues interest on the full opening debt. Past-due amounts are already part of that debt. The arrears memo only affects how much the contract asks to collect. The income cap applies to combined current and catch-up payments. The income share follows verified earnings, and only the level contract accelerates its balance at original maturity. Forgone service measures the reduction of the current instalment before catch-up, with both instalment amounts bounded by outstanding debt.

Balance, scheduled payments and arrears catch-up round to the nearest tick with ties to even. A cap rounds down to respect the ceiling. The exact opening balance is the posted opening balance plus the carried fractional interest residual. The closing balance is rounded once, and later interest uses the opening loan balance including the residual. The arrears memo carries its own fractional remainder separately from the loan balance. When the required amount is fully paid or servicing closes, `arrears_rounding_ticks` discloses the signed memo remainder being cleared. This memo entry moves no cash and changes no principal. On exit from servicing, `terminal_rounding_ticks` records the signed exact amount removed from carry. Check both the integer and exact identities.

```text
opening ticks + posted interest = collected ticks + remaining ticks + realized loss ticks
opening ticks + opening carry + exact interest =
    collected ticks + remaining ticks + ending carry + realized loss ticks + terminal rounding
```

Without a pilot rule, maturity or expiry ends servicing and preserves any outstanding amount for separate resolution. The result keeps the closing quarter's arrears memo. The synthetic `PilotChargeOff` rule instead writes remaining principal off at the specified inclusive arrears threshold or expiry. This rule has zero recovery. Legal delinquency, relief, collateral and recourse belong to the workout module.

Run the 60-quarter acceptance comparison from the repository root.

```sh
python3.12 -B tools/plan.py verify D01
```

Run this example to see the default threshold reversal in the production schedule.

```sh
python3.12 -B - <<'PY'
from fractions import Fraction
from lab.contracts import LoanTerms, PilotChargeOff, advance, originate
for threshold in (3, 4):
    state = originate(LoanTerms(100_000, 40, 40, "level", Fraction(0), 10_000))
    paid = 0
    for quarter in range(1, 61):
        earnings = 5500 if 9 <= quarter <= 16 else 14_500 if 17 <= quarter <= 24 else 10_000
        payment = advance(state, quarter, earnings, earnings - 4000,
                          pilot=PilotChargeOff(threshold))
        paid += payment.payment_ticks
        state = payment.state
        if state.closure:
            print(threshold, quarter, state.closure, paid, payment.loss_ticks)
            break
PY
```

With 100 ticks per currency unit, three missed instalments' worth of arrears triggers default in quarter 16 after collecting 320, with a 680 write-off. At the four-instalment threshold the original loan repays all 1,000 by quarter 40. The earnings path and recovery rule are synthetic.
