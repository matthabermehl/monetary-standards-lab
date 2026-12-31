"""Persistent foreign CAD earmarks within one deposit; amounts are nominal ticks."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from studies.fit.public.bonds import market_bid

BASIS = 10_000
MODES = ('stock', 'portfolio', 'exhaustion', 'fixed_buffer')


def _ticks(*values):
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError('expected nonnegative integer foreign CAD ticks')


def _mode(mode):
    if mode not in MODES:
        raise ValueError('unknown foreign portfolio control')


@dataclass(frozen=True, slots=True)
class State:
    working: int
    investor: int
    retention_bps: int = 1000

    def __post_init__(self):
        _ticks(self.working, self.investor, self.retention_bps)
        if self.retention_bps > BASIS:
            raise ValueError('invalid import proceeds retention')

    @property
    def cash(self):
        return self.working + self.investor


@dataclass(frozen=True, slots=True)
class Plan:
    state: State
    bid: int
    minimum_rate: Fraction
    target_bps: int
    transferred: int


def opening(cash: int, *, investor_bps: int = 1000) -> State:
    """Partition an explicitly supplied deposit, without creating foreign cash."""
    _ticks(cash, investor_bps)
    if investor_bps > BASIS:
        raise ValueError('invalid opening foreign allocation')
    investor = cash*investor_bps//BASIS
    return State(cash-investor, investor, investor_bps)


def prepare(state: State, *, rate: float, outside_rate: float,
            expected_fx_change: float = 0., mode: str = 'portfolio',
            adjustment_bps: int = 2500, base_bps: int = 1000,
            full_spread: float = .04) -> Plan:
    """One aggregate net-new bid shared by all sovereign issuers this quarter.

    Rates are annual fractions. Expected FX change is expected annual growth
    of CAD per outside unit: positive depreciation lowers the foreign return.
    Expectations must be dated inputs, never realized future exchange rates.
    """
    _mode(mode)
    _ticks(adjustment_bps, base_bps)
    if (adjustment_bps > BASIS or base_bps > BASIS or
            any(type(v) not in (int, float, Fraction) or not isfinite(v)
                for v in (rate, outside_rate, expected_fx_change, full_spread)) or
            rate < 0 or outside_rate < 0 or full_spread <= 0):
        raise ValueError('invalid ex ante foreign portfolio controls')
    coupon, outside, fx, spread = map(lambda v: Fraction(str(v)),
                                    (rate, outside_rate, expected_fx_change, full_spread))
    hurdle = max(Fraction(0), outside+fx)
    if mode not in ('stock', 'portfolio'):
        legacy = market_bid(state.cash, rate=rate, inflation=0., outside_rate=float(hurdle),
                            real_hurdle=0., max_bps=2000)
        control = State(state.cash, 0, 0 if mode == 'exhaustion' else 1000)
        return Plan(control, legacy.ticks, legacy.minimum_rate, control.retention_bps,
                    -state.investor)
    target = min(BASIS, max(0, base_bps + int(BASIS*(coupon-outside-fx)/spread)))
    desired = state.cash*target//BASIS
    difference = desired-state.investor
    # Round the change toward zero. Sub-tick target gaps remain visible.
    change = abs(difference)*adjustment_bps//BASIS
    if difference < 0:
        change = -change
    investor = state.investor+change
    allocated = State(state.cash-investor, investor, target)
    bid = investor if coupon >= hurdle else 0
    return Plan(allocated, bid, hurdle, target, change)


def replenish(state, last_imports):
    """Save toward a liquid stock, rather than earmarking the same share of every receipt.

    The target is a fraction of one tenth of last quarter's import bill.
    Close a quarter of the remaining gap, expressed as a share of receipts.
    """
    _ticks(last_imports)
    desired = last_imports*state.retention_bps//(10*BASIS)
    gap = max(0, desired-state.investor)
    rate = gap*BASIS//(4*last_imports) if last_imports else 0
    return State(state.working, state.investor, rate)


def trade_controls(state: State, *, mode: str = 'portfolio') -> tuple[int, int]:
    """Cash and import buffer for public.trade.prepare, leaving actual deposit whole.

    Prepare the existing trade engine with this cash rather than state.cash;
    restore the investor earmark to its closing deposit before ledger posting.
    In legacy controls all remaining cash is spendable by trade.
    """
    _mode(mode)
    if mode in ('stock', 'portfolio'):
        return state.working, state.retention_bps
    return state.cash, 1000 if mode == 'fixed_buffer' else 0


def settle(state: State, *, issued: int = 0, debt_service: int = 0,
           imports: int = 0, exports: int = 0, mode: str = 'portfolio',
           bid: int | None = None) -> State:
    """Settle gross cash flows, not a new deposit or an unbounded residual bid.

    Coupons and principal may fund same-quarter rollover. A supplied bid caps
    net new investment across the sum of federal and provincial allotments.
    Calls for auction and trade may be separate; import cash never funds the
    preceding auction. Debt service is an actual treasury payment only.
    """
    _mode(mode)
    _ticks(issued, debt_service, imports, exports)
    if bid is not None:
        _ticks(bid)
        if issued-debt_service > bid:
            raise ValueError('foreign net issue exceeds aggregate quarterly bid')
    if mode in ('stock', 'portfolio'):
        available = state.investor+debt_service
        if issued > available:
            raise ValueError('foreign auction overspends investor earmark')
        retained = imports*state.retention_bps//BASIS
        working = state.working+imports-retained-exports
        if working < 0:
            raise ValueError('foreign exports overspend working balance')
        end = State(working, available-issued+retained, state.retention_bps)
    else:
        available = state.cash+debt_service-issued
        retained = imports*(1000 if mode == 'fixed_buffer' else 0)//BASIS
        if available < 0 or exports > available+imports-retained:
            raise ValueError('foreign control overspends deposit or import buffer')
        end = State(available+imports-exports, 0,
                    1000 if mode == 'fixed_buffer' else 0)
    if end.cash != state.cash+debt_service-issued+imports-exports:
        raise ArithmeticError('foreign deposit conservation failed')
    return end
