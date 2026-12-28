"""Dated synthetic credit quotes and paired cash valuation."""
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.contracts import LoanState, LoanTerms, advance, originate, quarterly_coupon
from lab.pool import CashMove, Entry, apply_cash
from lab.pool.custody import Custody, Fee
from lab.state import Period, Stamp, Unit


FUND = "pool"
INVESTOR = "investor"
PROVIDER = "provider"
CUSTODIAN = "custodian"
SELLER = "seller"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _nonnegative(value):
    return type(value) is int and value >= 0


def _exact(value):
    return type(value) in (int, Fraction)


@dataclass(frozen=True, slots=True)
class Application:
    need_id: str
    quoted_at: Stamp
    verified_at: Stamp
    purpose: str
    geography: str
    principal_ticks: int
    reference_earnings_ticks: int
    leverage: Fraction
    payment_burden: Fraction
    income_volatility: Fraction

    def __post_init__(self):
        _require(all(isinstance(label, str) and label.strip()
                     for label in (self.need_id, self.purpose, self.geography)), "missing application identity")
        _require(isinstance(self.quoted_at, Stamp) and isinstance(self.verified_at, Stamp)
                 and self.verified_at <= self.quoted_at, "application inputs are from the future")
        _require(all(_nonnegative(ticks) and ticks > 0 for ticks in
                     (self.principal_ticks, self.reference_earnings_ticks)), "invalid requested financing")
        _require(all(_exact(ratio) and ratio >= 0 for ratio in
                     (self.leverage, self.payment_burden, self.income_volatility)), "invalid verified ratios")


@dataclass(frozen=True, slots=True)
class Segment:
    purpose: str
    geography: str
    leverage_band: int
    burden_band: int
    volatility_band: int


@dataclass(frozen=True, slots=True)
class Segmenter:
    frozen_at: Stamp
    leverage_cuts: tuple[Fraction, ...]
    burden_cuts: tuple[Fraction, ...]
    volatility_cuts: tuple[Fraction, ...]

    def __post_init__(self):
        _require(isinstance(self.frozen_at, Stamp), "missing cut-point date")
        for cuts in (self.leverage_cuts, self.burden_cuts, self.volatility_cuts):
            _require(type(cuts) is tuple and all(_exact(value) and value >= 0 for value in cuts)
                     and tuple(sorted(set(cuts))) == cuts, "cut points must be strictly increasing")

    def classify(self, application: Application) -> Segment:
        _require(self.frozen_at <= application.quoted_at, "cut points frozen after quote")
        return Segment(application.purpose, application.geography,
                       bisect_right(self.leverage_cuts, application.leverage),
                       bisect_right(self.burden_cuts, application.payment_burden),
                       bisect_right(self.volatility_cuts, application.income_volatility))


@dataclass(frozen=True, slots=True)
class Product:
    design: str
    amortization_quarters: int
    expiry_quarters: int
    cap_share: Fraction = Fraction(27, 100)

    def __post_init__(self):
        _require(type(self.cap_share) is Fraction and 0 <= self.cap_share <= 1, "invalid cap share")
        if self.design == "one_year_bullet":
            _require(self.amortization_quarters == self.expiry_quarters == 4,
                     "bullet contract must mature after four quarters")
        else:
            self._d01_terms(1, 1, 0)
        _require(_nonnegative(self.amortization_quarters) and _nonnegative(self.expiry_quarters),
                 "invalid product dates")

    def _d01_terms(self, principal_ticks, reference_earnings_ticks, coupon_bps):
        return LoanTerms(principal_ticks, self.amortization_quarters, self.expiry_quarters,
                         self.design, quarterly_coupon(Fraction(coupon_bps, 10_000)),
                         reference_earnings_ticks, self.cap_share)

    def schedule(self, application: Application, coupon_bps: int) -> LoanTerms:
        _require(type(coupon_bps) is int, "coupon must use integer basis points")
        return self._d01_terms(application.principal_ticks, application.reference_earnings_ticks, coupon_bps)


@dataclass(frozen=True, slots=True)
class Funding:
    unit: Unit
    subscription_ticks: int
    horizon: int
    fixed_cost_ticks: int = 0
    loan_cost_ticks: int = 0
    custody_fee_ticks: int = 0
    quarterly_discount: Fraction = Fraction(0)
    liquid_premium_baskets: Fraction = Fraction(0)
    distribute_collections: bool = False

    def __post_init__(self):
        _require(isinstance(self.unit, Unit) and self.unit.dimension == "currency", "invalid funding unit")
        _require(_nonnegative(self.horizon) and self.horizon > 0, "invalid valuation horizon")
        _require(all(_nonnegative(ticks) for ticks in
                     (self.subscription_ticks, self.fixed_cost_ticks, self.loan_cost_ticks,
                      self.custody_fee_ticks)), "invalid funding ticks")
        _require(self.subscription_ticks >= max(self.fixed_cost_ticks, self.custody_fee_ticks),
                 "initial cash must cover fixed costs and custody")
        _require(all(_exact(value) and value >= 0 for value in
                     (self.quarterly_discount, self.liquid_premium_baskets)), "invalid investor preference")
        _require(type(self.distribute_collections) is bool, "invalid distribution policy")


@dataclass(frozen=True, slots=True)
class BorrowerPath:
    """Private willingness at origination, then dated realized cash in a synthetic draw."""
    coupon_limit_bps: int
    earnings_ticks: tuple[int, ...]
    available_ticks: tuple[int, ...]

    def __post_init__(self):
        _require(type(self.coupon_limit_bps) is int, "borrower limit must use integer basis points")
        _require(type(self.earnings_ticks) is tuple and type(self.available_ticks) is tuple
                 and len(self.earnings_ticks) == len(self.available_ticks)
                 and all(_nonnegative(value) for series in (self.earnings_ticks, self.available_ticks)
                         for value in series), "invalid borrower cash tape")

    def accepts(self, coupon_bps: int) -> bool:
        return coupon_bps < self.coupon_limit_bps


@dataclass(frozen=True, slots=True)
class FutureApplication:
    application: Application
    borrower: BorrowerPath


@dataclass(frozen=True, slots=True)
class Scenario:
    draw_id: str
    weight: Fraction
    borrower: BorrowerPath
    basket_price_ticks: tuple[int, ...]
    future: tuple[FutureApplication, ...] = ()

    def __post_init__(self):
        _require(isinstance(self.draw_id, str) and self.draw_id.strip(), "missing scenario draw ID")
        _require(_exact(self.weight) and self.weight > 0, "scenario weight must be positive and exact")
        _require(type(self.basket_price_ticks) is tuple and all(_nonnegative(ticks) and ticks > 0
                 for ticks in self.basket_price_ticks), "invalid basket prices")
        _require(type(self.future) is tuple and all(isinstance(row, FutureApplication) for row in self.future),
                 "invalid continuation applications")


@dataclass(frozen=True, slots=True)
class Ensemble:
    family: str
    role: str
    available_at: Stamp
    segment: Segment
    scenarios: tuple[Scenario, ...]

    def __post_init__(self):
        _require(isinstance(self.family, str) and self.family.strip(), "missing scenario family")
        _require(self.role in ("training", "recheck") and isinstance(self.available_at, Stamp),
                 "invalid ensemble role or date")
        _require(type(self.scenarios) is tuple and all(isinstance(row, Scenario) for row in self.scenarios),
                 "invalid scenario records")
        _require(len({row.draw_id for row in self.scenarios}) == len(self.scenarios), "duplicate scenario draws")


@dataclass(frozen=True, slots=True)
class ContinuationPolicy:
    frozen_at: Stamp
    product: Product
    segmenter: Segmenter
    rates: tuple[tuple[Segment, int], ...]
    training_families: frozenset[str]
    training_draw_ids: frozenset[str]

    def __post_init__(self):
        _require(isinstance(self.frozen_at, Stamp) and isinstance(self.segmenter, Segmenter)
                 and self.segmenter.frozen_at <= self.frozen_at, "invalid continuation freeze date")
        _require(isinstance(self.product, Product) and type(self.rates) is tuple
                 and all(type(row) is tuple and len(row) == 2 and isinstance(row[0], Segment)
                         and type(row[1]) is int and row[1] > -10_000 for row in self.rates),
                 "invalid continuation rates")
        _require(len({segment for segment, _ in self.rates}) == len(self.rates), "duplicate continuation segment")
        _require(all(type(ids) is frozenset and all(isinstance(value, str) and value.strip() for value in ids)
                     for ids in (self.training_families, self.training_draw_ids))
                 and (not self.rates or bool(self.training_families and self.training_draw_ids)),
                 "invalid continuation training provenance")

    def coupon(self, application: Application) -> int | None:
        _require(self.frozen_at <= application.quoted_at, "continuation policy frozen after quote")
        return dict(self.rates).get(self.segmenter.classify(application))


@dataclass(frozen=True, slots=True)
class Offer:
    need_id: str
    quoted_at: Stamp
    expiry: Period
    segment: Segment
    principal_ticks: int
    unit: Unit
    product: Product
    coupon_bps: int
    reference_earnings_ticks: int
    training_family: str


@dataclass(frozen=True, slots=True)
class Decision:
    need_id: str
    quoted_at: Stamp
    coupon_bps: int | None
    reason: str


@dataclass(frozen=True, slots=True)
class CashPath:
    journal: tuple[Entry, ...]
    decisions: tuple[Decision, ...]
    unsold_face: tuple[tuple[str, int], ...]
    opening_cash: tuple[tuple[str, int], ...]
    closing_cash: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class ScenarioValue:
    draw_id: str
    weight: Fraction
    with_loan: CashPath
    without_loan: CashPath
    custody: tuple[Entry, ...]
    marginal_baskets: Fraction
    participant_baskets: Fraction
    unit_marginal_baskets: Fraction
    unit_custody_baskets: Fraction


@dataclass(frozen=True, slots=True)
class PriceRow:
    coupon_bps: int
    take_up: Fraction
    capacity_feasible_take_up: Fraction
    marginal_baskets: Fraction | None
    participant_baskets: Fraction | None
    unit_marginal_baskets: Fraction | None
    unit_custody_baskets: Fraction | None
    scenario_values: tuple[ScenarioValue, ...]
    reason: str

    @property
    def viable(self) -> bool:
        return self.reason == "viable"


@dataclass(frozen=True, slots=True)
class Menu:
    application: Application
    segmenter: Segmenter
    product: Product
    funding: Funding
    training: Ensemble
    continuation: ContinuationPolicy | None
    hurdle_baskets: Fraction
    rows: tuple[PriceRow, ...]
    selected: PriceRow | None
    offer: Offer | None
    reason: str
    boundary_hit: bool


@dataclass(frozen=True, slots=True)
class Recheck:
    family: str
    row: PriceRow
    optimism_baskets: Fraction | None
    participant_optimism_baskets: Fraction | None


def diagnostic_grid(low_bps=-200, high_bps=3000, step_bps=25) -> tuple[int, ...]:
    _require(all(type(value) is int for value in (low_bps, high_bps, step_bps))
             and -10_000 < low_bps <= high_bps and step_bps > 0
             and (high_bps - low_bps) % step_bps == 0, "invalid coupon grid")
    return tuple(range(low_bps, high_bps + 1, step_bps))


@dataclass(slots=True)
class _Loan:
    application: Application
    borrower: BorrowerPath
    due: int
    coupon_bps: int
    outstanding: int
    schedule: LoanState | None


def _borrower_account(application):
    return f"borrower:{application.need_id}"


def _opening(application, funding, scenario):
    applications = (FutureApplication(application, scenario.borrower), *scenario.future)
    return {FUND: 0, INVESTOR: funding.subscription_ticks, PROVIDER: 0, CUSTODIAN: 0, SELLER: 0,
            **{_borrower_account(row.application): sum(row.borrower.available_ticks) for row in applications}}


def _simulate(application, product, funding, scenario, opening, coupon_bps, continuation):
    """Value one paired branch with the same privately sampled opportunity tape."""
    cash = opening
    journal = []
    decisions = []
    loans = []
    origin = application.quoted_at.period.quarter
    future_at = {}
    for future in sorted(scenario.future, key=lambda row: (row.application.quoted_at, row.application.need_id)):
        future_at.setdefault(future.application.quoted_at.period.quarter - origin, []).append(future)
    last_stamp = application.quoted_at
    reserved = 0

    def post(kind, key, source, destination, ticks, *, after=None, terms=None, payment=None):
        nonlocal cash, last_stamp
        earliest = after or Stamp(Period(origin + quarter), 0, 0)
        cursor = max(last_stamp, earliest)
        last_stamp = replace(cursor, sequence=cursor.sequence + 1)
        legs = (CashMove(source, destination, ticks),) if ticks else ()
        cash = apply_cash(cash, legs)
        journal.append(Entry(last_stamp, kind, key, legs, terms=terms, payment=payment))

    def commit(request, borrower, coupon):
        nonlocal reserved
        principal = request.principal_ticks
        if coupon is None:
            reason = "no_continuation_offer"
        elif not borrower.accepts(coupon):
            reason = "borrower_declines"
        elif principal + reserved + funding.loan_cost_ticks > cash[FUND]:
            reason = "insufficient_capacity"
        else:
            reason = "funded"
            schedule = None
            if product.design != "one_year_bullet":
                schedule = originate(product.schedule(request, coupon))
            due = quarter + product.expiry_quarters
            loans.append(_Loan(request, borrower, due, coupon, principal, schedule))
            reserved += funding.loan_cost_ticks
            post("draw", request.need_id, FUND, SELLER, principal, after=request.quoted_at,
                 terms=schedule.terms if schedule is not None else None)
        decisions.append(Decision(request.need_id, request.quoted_at, coupon, reason))

    for quarter in range(funding.horizon + 1):
        if quarter == 0:
            post("subscription", "initial", INVESTOR, FUND, funding.subscription_ticks)
            if funding.fixed_cost_ticks:
                post("invoice", "fixed", FUND, PROVIDER, funding.fixed_cost_ticks)
            if coupon_bps is not None:
                commit(application, scenario.borrower, coupon_bps)
        collected = 0
        for loan in loans:
            age = quarter - (loan.application.quoted_at.period.quarter - origin)
            if age == 0:
                continue
            need_id = loan.application.need_id
            account = _borrower_account(loan.application)
            if loan.schedule is None and quarter == loan.due:
                due_ticks = round(loan.outstanding * (1 + Fraction(loan.coupon_bps, 10_000)))
                payment_ticks = min(due_ticks, loan.borrower.available_ticks[age - 1])
                loan.outstanding = due_ticks - payment_ticks
                post("collection", need_id, account, FUND, payment_ticks)
                collected += payment_ticks
            elif loan.schedule is not None and loan.schedule.closure is None:
                payment = advance(loan.schedule, age, loan.borrower.earnings_ticks[age - 1],
                                  loan.borrower.available_ticks[age - 1])
                loan.schedule = payment.state
                loan.outstanding = payment.state.balance_ticks
                post("collection", need_id, account, FUND, payment.payment_ticks, payment=payment)
                collected += payment.payment_ticks
            if quarter == min(loan.due, funding.horizon):
                reserved -= funding.loan_cost_ticks
                if funding.loan_cost_ticks:
                    post("invoice", need_id, FUND, PROVIDER, funding.loan_cost_ticks)

        for future in future_at.get(quarter, ()):
            coupon = continuation.coupon(future.application) if continuation is not None else None
            commit(future.application, future.borrower, coupon)
        if quarter != funding.horizon and funding.distribute_collections and collected:
            post("pass_through", "interim", FUND, INVESTOR, min(collected, cash[FUND] - reserved))

    _require(reserved == 0, "unsettled terminal cost reserve")
    post("liquidation", "terminal", FUND, INVESTOR, cash[FUND])
    face = tuple(sorted((loan.application.need_id, loan.outstanding) for loan in loans if loan.outstanding))
    return CashPath(tuple(journal), tuple(decisions), face, tuple(sorted(opening.items())), tuple(sorted(cash.items())))


def _check_tapes(application, product, funding, ensemble):
    origin = application.quoted_at.period.quarter
    Period(origin + funding.horizon)
    for row in ensemble.scenarios:
        _require(len(row.basket_price_ticks) == funding.horizon + 1, "basket path must reach the common horizon")
        _require(len(row.borrower.available_ticks) >= min(product.expiry_quarters, funding.horizon),
                 "incomplete focal cash path")
        ids = {application.need_id}
        for future in row.future:
            request = future.application
            offset = request.quoted_at.period.quarter - origin
            _require(0 < offset < funding.horizon, "continuation case outside the open valuation dates")
            _require(request.quoted_at.phase > 0, "continuation quotes must follow the servicing phase")
            _require(request.need_id not in ids, "duplicate continuation need")
            _require(len(future.borrower.available_ticks) >= min(product.expiry_quarters, funding.horizon - offset),
                     "incomplete continuation cash path")
            ids.add(request.need_id)


def investor_baskets(journal: tuple[Entry, ...], investor: str, origin: Period,
                     prices: Mapping[int, int | Fraction], *,
                     quarterly_discount: Fraction = Fraction(0)) -> Fraction:
    """Value signed cash movements to one investor using dated basket prices."""
    _require(_exact(quarterly_discount) and quarterly_discount >= 0, "invalid discount")
    value = Fraction(0)
    for entry in journal:
        quarter = entry.when.period.quarter
        _require(quarter >= origin.quarter, "journal predates the valuation origin")
        ticks = sum((int(leg.destination == investor) - int(leg.source == investor)) * leg.ticks
                    for leg in entry.moves)
        if ticks:
            price = prices.get(quarter)
            _require(_exact(price) and price > 0, "missing or invalid dated basket price")
            value += Fraction(ticks, price) / (1 + quarterly_discount) ** (quarter - origin.quarter)
    return value


def _scenario_value(application, product, funding, scenario, coupon, continuation):
    opening = _opening(application, funding, scenario)
    with_loan = _simulate(application, product, funding, scenario, opening, coupon, continuation)
    without_loan = _simulate(application, product, funding, scenario, opening, None, continuation)
    custody = Custody(funding.unit, CUSTODIAN, opening)
    origin = application.quoted_at.period
    if funding.subscription_ticks:
        start = replace(application.quoted_at, sequence=application.quoted_at.sequence + 1)
        custody.deposit(start, INVESTOR, funding.subscription_ticks)
    terminal = Stamp(Period(origin.quarter + funding.horizon), application.quoted_at.phase, 1)
    if funding.custody_fee_ticks:
        custody.charge(Fee(terminal, INVESTOR, PROVIDER, funding.custody_fee_ticks))
        terminal = replace(terminal, sequence=terminal.sequence + 1)
    custody.close(terminal)

    prices = dict(enumerate(scenario.basket_price_ticks, start=origin.quarter))

    def value(journal, discount):
        return investor_baskets(journal, INVESTOR, origin, prices, quarterly_discount=discount)

    weighted_loan = value(with_loan.journal, funding.quarterly_discount)
    weighted_baseline = value(without_loan.journal, funding.quarterly_discount)
    weighted_custody = value(custody.journal, funding.quarterly_discount)
    unit_loan = value(with_loan.journal, 0)
    return ScenarioValue(scenario.draw_id, Fraction(scenario.weight), with_loan, without_loan, custody.journal,
                         weighted_loan - weighted_baseline,
                         weighted_loan - weighted_custody - funding.liquid_premium_baskets,
                         unit_loan - value(without_loan.journal, 0),
                         unit_loan - value(custody.journal, 0))


def _evaluate(application, product, funding, ensemble, coupon, continuation, hurdle):
    total = sum(row.weight for row in ensemble.scenarios)
    accepted = tuple(row for row in ensemble.scenarios if row.borrower.accepts(coupon))
    mass = sum(row.weight for row in accepted)
    take_up = Fraction(mass, total) if total else Fraction(0)
    if not accepted:
        reason = "no_applicants" if not total else "borrower_declines"
        return PriceRow(coupon, take_up, Fraction(0), None, None, None, None, (), reason)
    if application.principal_ticks + funding.fixed_cost_ticks + funding.loan_cost_ticks > funding.subscription_ticks:
        return PriceRow(coupon, take_up, Fraction(0), None, None, None, None, (), "insufficient_capacity")

    values = tuple(_scenario_value(application, product, funding, row, coupon, continuation)
                   for row in accepted)

    def mean(field):
        return sum(row.weight * getattr(row, field) for row in values) / mass

    marginal = mean("marginal_baskets")
    participant = mean("participant_baskets")
    reason = "viable"
    if marginal < hurdle:
        reason = "below_lender_hurdle"
    elif participant <= 0:
        reason = "investor_prefers_alternative"
    return PriceRow(coupon, take_up, take_up, marginal, participant, mean("unit_marginal_baskets"),
                    mean("unit_custody_baskets"), values, reason)


def price_menu(application: Application, segmenter: Segmenter, product: Product, funding: Funding,
               training: Ensemble, coupons: tuple[int, ...], *,
               continuation: ContinuationPolicy | None = None, hurdle_baskets: Fraction = Fraction(0)) -> Menu:
    """Evaluate every posted coupon. Only the training ensemble may set the quote."""
    segment = segmenter.classify(application)
    _require(training.role == "training" and training.available_at <= application.quoted_at,
             "pricing needs training available at the quote")
    _require(training.segment == segment, "training segment does not match the application")
    _require(type(coupons) is tuple and bool(coupons)
             and all(type(coupon) is int and coupon > -10_000 for coupon in coupons)
             and coupons == tuple(sorted(set(coupons))), "menu must be strictly increasing valid coupons")
    _require(_exact(hurdle_baskets) and hurdle_baskets >= 0, "lender hurdle must be nonnegative and exact")
    _require(continuation is None or (type(continuation) is ContinuationPolicy
             and continuation.frozen_at <= application.quoted_at
             and continuation.product == product and continuation.segmenter == segmenter),
             "future lending requires a compatible frozen policy")
    _check_tapes(application, product, funding, training)
    rows = tuple(_evaluate(application, product, funding, training, coupon, continuation, hurdle_baskets)
                 for coupon in coupons)
    selected = next((row for row in rows if row.viable), None)
    offer = None
    if selected:
        offer = Offer(application.need_id, application.quoted_at, application.quoted_at.period, segment,
                      application.principal_ticks, funding.unit, product, selected.coupon_bps,
                      application.reference_earnings_ticks, training.family)
    reason = "offered" if selected else next((reason for reason in
             ("investor_prefers_alternative", "below_lender_hurdle", "insufficient_capacity", "borrower_declines",
              "no_applicants") if any(row.reason == reason for row in rows)))
    return Menu(application, segmenter, product, funding, training, continuation, Fraction(hurdle_baskets),
                rows, selected, offer, reason, bool(selected and selected.coupon_bps in (coupons[0], coupons[-1])))


def fit_continuation(cases: tuple[tuple[Application, Ensemble], ...], segmenter: Segmenter, product: Product,
                     funding: Funding, coupons: tuple[int, ...], *, frozen_at: Stamp) -> ContinuationPolicy:
    """Fit a finite lookup on standalone originations. Its replay performs no search."""
    rates = []
    seen = set()
    families = set()
    draws = set()
    _require(isinstance(frozen_at, Stamp) and segmenter.frozen_at <= frozen_at, "invalid policy freeze date")
    for application, ensemble in cases:
        _require(application.quoted_at <= frozen_at, "continuation fit uses a later application")
        _require(not any(row.future for row in ensemble.scenarios), "continuation fit requires standalone tapes")
        result = price_menu(application, segmenter, product, funding, ensemble, coupons)
        _require(ensemble.segment not in seen, "duplicate continuation segment")
        seen.add(ensemble.segment)
        families.add(ensemble.family)
        draws.update(row.draw_id for row in ensemble.scenarios)
        if result.offer:
            rates.append((ensemble.segment, result.offer.coupon_bps))
    return ContinuationPolicy(frozen_at, product, segmenter, tuple(rates), frozenset(families), frozenset(draws))


def recheck_quote(menu: Menu, validation: Ensemble) -> Recheck:
    """Revalue the frozen price once against a separate ensemble."""
    _require(menu.offer is not None and menu.selected is not None, "no selected offer to recheck")
    training_families = {menu.training.family}
    training_draws = {row.draw_id for row in menu.training.scenarios}
    if menu.continuation is not None:
        training_families.update(menu.continuation.training_families)
        training_draws.update(menu.continuation.training_draw_ids)
    _require(validation.role == "recheck" and validation.family not in training_families
             and training_draws.isdisjoint(row.draw_id for row in validation.scenarios),
             "recheck must use a disjoint scenario family and draw IDs")
    _require(validation.available_at >= menu.application.quoted_at, "recheck predates the selected quote")
    _require(validation.segment == menu.offer.segment, "recheck segment does not match the offer")
    _check_tapes(menu.application, menu.product, menu.funding, validation)
    row = _evaluate(menu.application, menu.product, menu.funding, validation, menu.offer.coupon_bps,
                    menu.continuation, menu.hurdle_baskets)
    marginal_gap = None if row.marginal_baskets is None else menu.selected.marginal_baskets - row.marginal_baskets
    participant_gap = (None if row.participant_baskets is None
                       else menu.selected.participant_baskets - row.participant_baskets)
    return Recheck(validation.family, row, marginal_gap, participant_gap)


def one_year_example():
    """Invented weighted repayment paths for the documented break-even case."""
    known = Stamp(Period(0), 0, 0)
    quote = Stamp(Period(0), 1, 0)
    segmenter = Segmenter(known, (Fraction(4, 5),), (Fraction(1, 3),), (Fraction(1, 4),))
    application = Application("equipment", quote, known, "equipment", "town", 10_000, 3000,
                              Fraction(1, 2), Fraction(1, 4), Fraction(1, 5))
    product = Product("one_year_bullet", 4, 4)
    funding = Funding(Unit("synthetic", "currency", 100), 10_100, 4, loan_cost_ticks=100)
    segment = segmenter.classify(application)

    def ensemble(family, role, repayers, available_at):
        paths = tuple(Scenario(f"{family}:{index}", Fraction(1),
                               BorrowerPath(3001, (3000,) * 4, (0, 0, 0, 20_000 if index < repayers else 0)),
                               (100,) * 5) for index in range(10))
        return Ensemble(family, role, available_at, segment, paths)

    training = ensemble("price-fit", "training", 9, known)
    validation = ensemble("price-recheck", "recheck", 8, Stamp(Period(1), 0, 0))
    return application, segmenter, product, funding, training, validation
