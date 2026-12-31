"""Reconstruct fiscal financing from transactions and changes in stocks."""

from dataclasses import asdict, dataclass
from fractions import Fraction


ISSUERS = ("federal", "provincial")
PENSIONS = ("cpp", "qpp")


@dataclass(frozen=True)
class Financing:
    """Reconciling columns in millions of CAD, unadjusted.

    Transactions come from the financial accounts. Bond stock change can differ
    from transactions because of valuation, reclassification or other changes.
    """
    primary_net_lending: int
    gross_interest: int
    net_lending: int
    asset_purchases_net: int
    deposit_purchases_net: int
    liability_issuance_net: int
    bond_transactions: int
    bond_stock_change: int
    bond_other_changes: int
    asset_stock_change: int
    asset_other_changes: int
    liabilities_stock_change: int
    liabilities_other_changes: int
    borrowing_discrepancy: int
    gross_bond_issues: int | None
    bond_retirements: int | None
    reported_net_bond_issues: int | None


@dataclass(frozen=True)
class PensionFlow:
    contributions: int
    investment_income: int
    benefits: int
    other_expenditure: int
    balance: int


def pension(panel, plan, quarter):
    def get(key):
        return panel[plan + "_" + key][quarter]
    contributions, income = get("contributions"), get("investment_income")
    benefits = get("benefits")
    if contributions + income != get("revenue") or not 0 <= benefits <= get("expenditure"):
        raise ValueError(f"{plan} income or benefit coverage mismatch in {quarter}")
    return PensionFlow(contributions, income, benefits, get("expenditure") - benefits,
                       get("revenue") - get("expenditure"))


def pension_reconciliation(panel, quarter, flows):
    """Verify the combined current balances and the social-security financial account."""
    nfi = panel["social_security_financial_account_net_lending"][quarter]
    assets = panel["social_security_asset_transactions"][quarter]
    liabilities = panel["social_security_liability_transactions"][quarter]
    if nfi != assets - liabilities:
        raise ValueError(f"social security fund financial account does not reconcile in {quarter}")
    if sum(flow.balance for flow in flows) != nfi:
        raise ValueError(f"CPP and QPP balances do not reconcile to the pooled account in {quarter}")


def bridge(panel, book_bonds, issuer, old, now):
    def value(name):
        return panel[issuer + "_" + name][now]

    def delta(name):
        return value(name) - panel[issuer + "_" + name][old]

    lend, interest = value("net_lending"), value("interest")
    assets, deposits = value("asset_transactions"), value("deposits_transactions")
    liabilities, bonds = value("liability_transactions"), value("bond_transactions")
    financial_investment = value("financial_account_net_lending")
    if financial_investment != assets - liabilities:
        raise ValueError(f"{issuer} invalid financial accounting identity in {now}")
    bond_delta = book_bonds[issuer][now] - book_bonds[issuer][old]
    gross, redemption, net_issue = (
        panel[k + "_" + issuer].get(now) for k in ("issue", "retire", "net_issue")
    )
    if gross is not None and (redemption is None or net_issue is None
                              or min(gross, redemption) < 0 or abs(gross - redemption - net_issue) > 1):
        raise ValueError(f"{issuer} par issue reconciliation failed in {now}")
    asset_delta, liability_delta = delta("asset_book"), delta("liability_book")
    return Financing(lend + interest, interest, lend, assets, deposits, liabilities, bonds,
                     bond_delta, bond_delta - bonds, asset_delta, asset_delta - assets,
                     liability_delta, liability_delta - liabilities,
                     liabilities - (assets - lend), gross, redemption, net_issue)


def stock_years(book_bonds, quarters, retirement):
    """Approximate effective length from training retirements over opening book stock.

    Guaranteed securities may not be in this issuer's national accounts bond stock.
    Investor maturity schedules and maturity-specific coupons remain unobserved.
    """
    periods = [(old, now) for old, now in zip(quarters, quarters[1:]) if now <= "2013-Q4"]
    outgoing = sum(retirement[now] for _, now in periods)
    exposure = sum(book_bonds[old] for old, _ in periods)
    if not 0 < outgoing < exposure:
        raise ValueError("invalid debt retirement calibration")
    return Fraction(exposure, outgoing)


def history(panel, book_bonds, saa_nominal_gdp):
    quarters = sorted(saa_nominal_gdp)
    gdp = {q: float(saa_nominal_gdp[q]) / 1e6 for q in quarters}
    periods = list(zip(quarters, quarters[1:]))
    pairs = {issuer: {now: bridge(panel, book_bonds, issuer, old, now) for old, now in periods}
             for issuer in ISSUERS}
    plans = {plan: {q: pension(panel, plan, q) for q in quarters} for plan in PENSIONS}
    for q in quarters:
        pension_reconciliation(panel, q, tuple(plans[plan][q] for plan in PENSIONS))

    def flow_window(start, stop):
        dates = [q for _, q in periods if start <= q <= stop]
        total = sum(gdp[q] for q in dates)
        def flows(rows):
            columns = tuple(asdict(rows[dates[0]]))
            return {col: 100 * sum(getattr(rows[q], col) for q in dates) / total
                    if all(getattr(rows[q], col) is not None for q in dates) else None
                    for col in columns}
        return dict(issuers={key: flows(pairs[key]) for key in ISSUERS},
                    separate_pensions={key: flows(plans[key]) for key in PENSIONS},
                    government_operations={key: {
                        label: 100 * sum(panel[key + "_" + label][q] for q in dates) / total
                        for label in ("revenue", "expenditure", "investment_income", "capital_acquisition",
                                      "taxes_production", "transfers_received")
                    } for key in (*ISSUERS, "local")},
                    pooled_pension_transactions={
                        label: 100 * sum(panel["social_security_" + label][q] for q in dates) / total
                        for label in ("asset_transactions", "deposits_transactions", "liability_transactions",
                                      "financial_account_net_lending")
                    })

    def stock_window(quarter):
        y = 4 * gdp[quarter]
        return {key: {
            "assets_to_annual_gdp": 100 * panel[key + "_asset_book"][quarter] / y,
            "deposits_to_annual_gdp": 100 * panel[key + "_deposits_book"][quarter] / y,
            "liabilities_to_annual_gdp": 100 * panel[key + "_liability_book"][quarter] / y,
            "net_debt_to_annual_gdp": 100 * (panel[key + "_liability_book"][quarter] -
                                             panel[key + "_asset_book"][quarter]) / y,
            "bond_stock_to_annual_gdp": 100 * book_bonds[key][quarter] / y if key in ISSUERS else None,
        } for key in (*ISSUERS, "social_security")}

    # A 2019 development flow field is undefined if its gross series stops in 2017.
    return dict(
        windows={name: flow_window(left, right) for name, left, right in (
            ("payoff_comparison", "1997-Q2", "2007-Q1"),
            ("training", "1997-Q2", "2013-Q4"),
            ("bridge", "2014-Q1", "2014-Q4"),
            ("development_gross_observed", "2015-Q1", "2017-Q4"),
            ("development", "2015-Q1", "2019-Q3"),
        )},
        stocks={q: stock_window(q) for q in ("1997-Q1", "2007-Q1", "2013-Q4", "2019-Q3")},
        mean_refinancing_quarters={key: float(stock_years(book_bonds[key], quarters, panel["retire_" + key]))
                                   for key in ISSUERS},
        standalone_pension_flow_quarters=len(quarters) * len(PENSIONS),
        verified_financing_quarters=len(periods) * len(ISSUERS),
    )
