"""Exact, stand-alone hand checks for the synthetic examples in docs/CREDIT.md.

Run with python3 -B tools/oracle.py. The zero-coupon fixture uses cumulative
entitlements and cash conservation. It has no pricing engine or macro feedback.
All cash fields are Fractions in currency units, each an exact multiple of 0.01.
"""

from dataclasses import dataclass
from fractions import Fraction as F

PRINCIPAL = F(1000)
INSTALMENT = PRINCIPAL / 40
PROTECTED = F(40)
HORIZON = 60


@dataclass(frozen=True)
class Row:
    quarter: int
    earnings: F
    payment: F
    spending: F
    arrears: F  # Memo immediately before any charge-off, already in the claim.
    principal_left: F
    write_off: F  # This quarter only. A loss moves no cash.
    closure: str  # Empty except on the closing quarter.
    payroll: F
    seller: F
    saver: F
    borrower: F


def ledger(contract, *, expiry=40, threshold=3, path="rebound"):
    """Return the Q0 equipment purchase and 60 quarterly closes for one loan."""
    if contract not in ("level", "cap", "share"):
        raise ValueError("unknown contract")
    if expiry not in (40, 60) or (contract == "level" and expiry != 40):
        raise ValueError("level ends at 40, flexible contracts at 40 or 60")
    if threshold not in (3, 4) or path not in ("rebound", "no_rebound", "permanent"):
        raise ValueError("unsupported fixture")

    wages = [F(100)] * HORIZON
    wages[8:16] = [F(55)] * 8
    if path == "rebound":
        wages[16:24] = [F(145)] * 8
    elif path == "permanent":
        wages[16:] = [F(55)] * (HORIZON - 16)

    # The saver advances the principal, which the borrower pays to the seller.
    payroll = sum(wages)
    seller = PRINCIPAL
    saver = borrower = entitled = F(0)
    outstanding = PRINCIPAL
    rows = [Row(0, F(0), F(0), PRINCIPAL, F(0), outstanding, F(0), "",
                payroll, seller, saver, borrower)]

    for q, wage in enumerate(wages, 1):
        payroll -= wage
        borrower += wage
        payment = arrears = loss = F(0)
        closure = ""
        if outstanding:
            # Compare all scheduled cash through q against cash collected to date.
            # Flexible instalments never breach available funds on these wage paths.
            if contract == "level":
                entitled = q * INSTALMENT
            elif contract == "cap":
                entitled += min(INSTALMENT, wage / 4)
            else:
                entitled += INSTALMENT * wage / 100
            claim = min(PRINCIPAL, entitled) - saver
            available = max(F(0), borrower - PROTECTED)
            payment = min(claim, available, wage / 4 if contract == "cap" else claim)
            borrower -= payment
            saver += payment
            arrears = claim - payment
            outstanding = PRINCIPAL - saver
            if not outstanding:
                closure = "repaid"
            elif arrears >= threshold * INSTALMENT or q == expiry:
                closure = "default" if arrears >= threshold * INSTALMENT else "expiry"
                loss, outstanding = outstanding, F(0)

        spending = borrower
        seller += spending
        borrower -= spending
        rows.append(Row(q, wage, payment, spending, arrears, outstanding, loss,
                        closure, payroll, seller, saver, borrower))
    return tuple(rows)


def capped_balance(opening, rate, ceiling):
    """End debt and negative-amortization flag after paying up to the ceiling."""
    if any(type(x) not in (int, F) for x in (opening, rate, ceiling)):
        raise TypeError("use integers or fractions")
    if opening < 0 or rate <= -1 or ceiling < 0:
        raise ValueError("invalid balance, rate or payment ceiling")
    ending = max(F(0), F(opening) * (1 + rate) - ceiling)
    return ending, ending > opening


def payment_capacity(ceiling, rate, quarters):
    """Sum the exact discounted payment stream at a quarterly rate."""
    if type(quarters) is not int or quarters < 1:
        raise ValueError("quarters must be a positive integer")
    if any(type(x) not in (int, F) for x in (ceiling, rate)):
        raise TypeError("use integers or fractions")
    if rate <= -1 or ceiling < 0:
        raise ValueError("invalid quarterly rate or payment ceiling")
    return sum(F(ceiling) / (1 + rate) ** q for q in range(1, quarters + 1))


def quote_surplus(basis_points):
    """One-year price fixture. Both repayment states incur the servicing cost."""
    gross = 100 * (1 + F(basis_points, 10_000))
    return F(9, 10) * (gross - 1) + F(1, 10) * (-1) - 100


def main():
    print("Zero coupon, rebound path, amounts in currency units")
    print("Contract   Expiry  Threshold  Closed   Reason   Collected   Written off")
    for name, end, limit in (("level", 40, 3), ("cap", 40, 3), ("cap", 60, 3),
                             ("share", 40, 3), ("level", 40, 4)):
        journal = ledger(name, expiry=end, threshold=limit)
        close, = (row for row in journal if row.closure)
        print(f"{name:<10} {end:>6} {limit:>10} {close.quarter:>7} "
              f"{close.closure:>8} {str(close.saver):>11} {str(close.write_off):>13}")
    ending, grows = capped_balance(1000, F(1, 100), 9)
    print(f"At 1% quarterly, 1000 after a payment of 9 becomes {ending}.")
    print(f"Negative amortization = {grows}")
    viable = next(bp for bp in range(-200, 3001, 25) if quote_surplus(bp) >= 0)
    print(f"First viable one-year quote = {viable} basis points")


if __name__ == "__main__":
    main()
