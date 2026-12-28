"""Resolve a single bank's cash run from its actual E03 settlement."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction

from lab.bank import BankBalance, BankLedger, BankPolicy, Entry, Payment, Refusal
from lab.ledger import BASE
from lab.pool import prorate
from lab.state import Account, Amount, Event, Stamp, Unit


class ResolutionError(ValueError):
    """A run or resolution instruction violates the declared treatment."""


def require(ok, reason):
    if not ok:
        raise ResolutionError(reason)


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


@dataclass(frozen=True, slots=True)
class Disclosure:
    published: Stamp
    deposit_ticks: int
    loss_ticks: int
    queued_ticks: int
    signal: Fraction = Fraction(0)


@dataclass(frozen=True, slots=True)
class Intent:
    payment: Payment
    switching_cost: Amount


@dataclass(frozen=True, slots=True)
class Decision:
    payment: Payment
    expected_wait_ticks: Fraction
    withdraw_now_ticks: int
    reason: str


def decide(withdrawal: Intent, disclosure: Disclosure, when: Stamp) -> Decision:
    """Compare par less switching costs to waiting under a stylized public signal."""
    payment = withdrawal.payment
    request = payment.amount
    cost = withdrawal.switching_cost
    require(request.unit == cost.unit and integer(request.ticks, 1) and integer(cost.ticks),
            'invalid withdrawal or switching cost')
    require(disclosure.published < when, 'disclosure is not known before this wave')
    require(all(integer(ticks) for ticks in (disclosure.deposit_ticks, disclosure.loss_ticks,
                                            disclosure.queued_ticks))
            and disclosure.deposit_ticks > 0 and type(disclosure.signal) is Fraction
            and -1 <= disclosure.signal <= 1, 'invalid disclosure')
    impairment = Fraction(disclosure.loss_ticks + disclosure.queued_ticks, disclosure.deposit_ticks)
    wait = request.ticks * min(Fraction(1), max(Fraction(0), 1 - impairment + disclosure.signal))
    now = request.ticks - cost.ticks
    return Decision(payment, wait, now, 'withdraw' if now > wait else 'wait')


def _redemption(ledger, bank, payment):
    source, destination = ledger.account(payment.source), ledger.account(payment.destination)
    require(source.instrument == 'deposit' and source.issuer_or_outside == bank,
            'only this bank\'s demand deposits can redeem at par')
    require(destination.instrument == 'cash' and source.holder == destination.holder == payment.actor_id,
            'cash redemption must pay the named depositor')


def clear_run(ledger: BankLedger, event: Event, bank: int, payments: tuple[Payment, ...]) -> Entry:
    """Clear cash redemptions in E03's declared payment priority and retain residuals."""
    sheet = ledger.bank_balance(bank)
    require(not payments or sheet.equity >= 0,
            'known insolvent bank must enter resolution before cash withdrawals')
    for payment in payments:
        _redemption(ledger, bank, payment)
    return ledger.clear_wave(event, payments)


@dataclass(frozen=True, slots=True)
class Bid:
    bid_id: str
    claim_id: str
    buyer: int
    funding: str
    price: Amount


@dataclass(frozen=True, slots=True)
class Share:
    owner: int
    units: int


@dataclass(frozen=True, slots=True)
class Contribution:
    owner: int
    funding: str
    amount: Amount


@dataclass(frozen=True, slots=True)
class Insurance:
    cash_account: str
    per_depositor: Amount


@dataclass(frozen=True, slots=True)
class ClaimPosition:
    claim_id: str
    asset_account: str
    creditor: int
    obligor: int
    instrument: str
    priority: int
    face_ticks: int
    carried_ticks: int
    restricted_ticks: int
    available: Stamp | None


@dataclass(frozen=True, slots=True)
class Snapshot:
    unit: Unit
    bank: BankBalance
    settlement: tuple[Account, ...]
    claims: tuple[ClaimPosition, ...]

    @property
    def stock(self):
        return sum(account.balance.ticks for account in self.settlement)

    def cash(self, account_id: str):
        return next(account.balance.ticks for account in self.settlement if account.account_id == account_id)

    def claim(self, claim_id: str):
        return next(claim for claim in self.claims if claim.claim_id == claim_id)


@dataclass(frozen=True, slots=True)
class RequestResult:
    payment: Payment
    claim_id: str | None
    creditor: int
    paid_in_wave_ticks: int
    wave_reason: str
    cleared_ticks: int
    remaining_ticks: int
    frozen_ticks: int
    reason: str


@dataclass(frozen=True, slots=True)
class CashMove:
    source: str
    destination: str
    ticks: int
    reason: str
    reference: str


@dataclass(frozen=True, slots=True)
class Sale:
    bid: Bid
    carried_ticks: int

    @property
    def loss_ticks(self):
        return self.carried_ticks - self.bid.price.ticks


@dataclass(frozen=True, slots=True)
class CreditorResult:
    claim: ClaimPosition
    paid_ticks: int
    loss_ticks: int


@dataclass(frozen=True, slots=True)
class InsurancePayment:
    claim_id: str
    creditor: int
    subrogated_claim_id: str
    paid_ticks: int


@dataclass(frozen=True, slots=True)
class OwnerResult:
    owner: int
    opening_ticks: int
    contributed_ticks: int
    closing_ticks: int
    distributed_ticks: int

    @property
    def loss_ticks(self):
        return self.opening_ticks + self.contributed_ticks - self.closing_ticks - self.distributed_ticks


@dataclass(frozen=True, slots=True)
class Result:
    wave: Entry
    event: Event
    pre_run: Snapshot
    opening: Snapshot
    closing: Snapshot
    requests: tuple[RequestResult, ...]
    moves: tuple[CashMove, ...]
    sales: tuple[Sale, ...]
    rejected_bids: tuple[tuple[str, str], ...]
    insurance: tuple[InsurancePayment, ...]
    creditors: tuple[CreditorResult, ...]
    owners: tuple[OwnerResult, ...]
    status: str
    reserve_floor_met: bool
    capital_floor_met: bool


class _Books:
    def __init__(self, ledger, bank, chart, positions, when):
        self.ledger = ledger
        self.unit = ledger.unit
        self.bank = bank
        self.when = when
        self.settlement = {key: row for key, row in chart.items() if row.instrument in BASE}
        self.reserve = next(row.account_id for row in self.settlement.values()
                            if row.holder == bank and row.instrument == 'reserve')
        self.claims = {}
        for key, pair in sorted(positions.items()):
            asset = next(row for row in map(chart.__getitem__, pair) if row.instrument != 'liability')
            debt = next(row for row in map(chart.__getitem__, pair) if row.instrument == 'liability')
            require(asset.balance == debt.balance, 'unpaired opening claim')
            restricted = max(asset.restricted_ticks, debt.restricted_ticks)
            available = max((stamp for stamp in (asset.availability, debt.availability) if stamp), default=None)
            if asset.instrument in BASE:
                self.settlement[asset.account_id] = replace(asset, restricted_ticks=restricted, availability=available)
                continue
            face = asset.balance.ticks
            allowance = chart[f'@allowance:{key}'].balance.ticks if asset.instrument == 'loan' else 0
            self.claims[key] = ClaimPosition(
                key, asset.account_id, asset.holder, debt.holder, asset.instrument, asset.seniority,
                face, face - allowance, restricted, available,
            )
        self.moves = []

    def snapshot(self):
        bank_claims = tuple(row for row in self.claims.values() if row.creditor == self.bank)
        loans = sum(row.face_ticks for row in bank_claims if row.instrument == 'loan')
        allowance = sum(row.face_ticks - row.carried_ticks for row in bank_claims)
        deposits = sum(row.face_ticks for row in self.claims.values()
                       if row.obligor == self.bank and row.instrument == 'deposit')
        other = sum(row.face_ticks for row in self.claims.values()
                    if row.obligor == self.bank and row.instrument != 'deposit')
        cash = sum(row.balance.ticks for row in self.settlement.values() if row.holder == self.bank)
        equity = cash + sum(row.carried_ticks for row in bank_claims) - deposits - other
        sheet = BankBalance(self.settlement[self.reserve].balance.ticks, loans,
                            allowance, deposits, other, equity)
        return Snapshot(self.unit, sheet, tuple(sorted(self.settlement.values(), key=lambda a: a.account_id)),
                        tuple(self.claims[key] for key in sorted(self.claims)))

    def amount(self, amount):
        require(isinstance(amount, Amount) and amount.unit == self.unit and integer(amount.ticks, 1),
                'resolution requires positive ticks in the bank currency')
        return amount.ticks

    def cash_account(self, key, owner=None):
        row = self.settlement.get(key)
        require(row is not None and row.instrument == 'cash'
                and (owner is None or row.holder == owner), 'named cash account or owner mismatch')
        return row

    def available(self, key):
        account = self.settlement[key]
        # A live holder and issuer are required even when the wave is empty.
        # Use the branch balance so a completed sale can fund the next payout.
        try:
            self.ledger._available(self.ledger.account(key), self.when)
        except Refusal:
            return 0
        return account.balance.ticks - account.restricted_ticks

    def move(self, source, destination, ticks, reason, reference):
        if not ticks:
            return
        require(source != destination and self.available(source) >= ticks,
                'insufficient funded settlement balance')
        # E03 knows the account's issuer-side link even when its opening balance was zero.
        for key in (source, destination):
            self.ledger._available(self.ledger.account(key), self.when)
        target = self.settlement[destination]
        prior = self.settlement[source]
        for account, change in ((prior, -ticks), (target, ticks)):
            self.settlement[account.account_id] = replace(
                account, balance=Amount(account.balance.ticks + change, self.unit))
        self.moves.append(CashMove(source, destination, ticks, reason, reference))

    def reduce(self, claim, ticks):
        require(ticks <= self.executable(claim), 'restricted or unavailable claim')
        require(claim.face_ticks == claim.carried_ticks, 'cannot settle an impaired creditor claim at par')
        self.claims[claim.claim_id] = replace(claim, face_ticks=claim.face_ticks - ticks,
                                              carried_ticks=claim.carried_ticks - ticks)

    def executable(self, claim):
        if claim.available is not None and claim.available > self.when:
            return 0
        return claim.face_ticks - claim.restricted_ticks


def _opening_books(ledger, bank, wave, when):
    bank_balance = ledger.bank_balance(bank)
    chart = {account.account_id: account for account in ledger.accounts}
    pairs = {}
    for entry in ledger.journal:
        for posting in entry.postings:
            if posting.claim_id is not None:
                pairs.setdefault(posting.claim_id, set()).add(posting.account_id)
    require(all(len(pair) == 2 for pair in pairs.values()), 'missing E03 claim side')
    prior = chart.copy()
    for posting in wave.postings:
        account = prior[posting.account_id]
        change = posting.debit_ticks - posting.credit_ticks
        if account.instrument in {'allowance', 'liability', 'equity'}:
            change = -change
        prior[posting.account_id] = replace(account, balance=Amount(account.balance.ticks - change, ledger.unit))
    pre_run = _Books(ledger, bank, prior, pairs, when).snapshot()
    books = _Books(ledger, bank, chart, pairs, when)
    opening = books.snapshot()
    require(opening.bank == bank_balance, 'opening bank books do not reconcile')
    require(pre_run.stock == opening.stock == ledger.stock, 'opening stock does not reconcile')
    return pre_run, opening, books


def _sell(books, bids, raised_for, liquidate):
    require(all(isinstance(bid.bid_id, str) and bid.bid_id.strip() for bid in bids)
            and len({bid.bid_id for bid in bids}) == len(bids), 'missing or duplicate bid ID')
    accepted, rejected = [], []
    ordered = sorted(bids, key=lambda bid: (-books.amount(bid.price), bid.bid_id))
    for bid in ordered:
        claim = books.claims.get(bid.claim_id)
        payer = books.cash_account(bid.funding, bid.buyer)
        require(bid.buyer != books.bank, 'bank cannot buy its own loan asset')
        if claim is None or claim.instrument != 'loan' or claim.obligor == bid.buyer:
            raise ResolutionError('invalid loan or buyer')
        if claim.creditor != books.bank:
            reason = 'asset_unavailable'
        elif not claim.face_ticks or claim.face_ticks != books.executable(claim):
            reason = 'claim_not_executable'
        elif books.available(payer.account_id) < bid.price.ticks:
            reason = 'buyer_unfunded'
        elif not liquidate and books.available(books.reserve) >= raised_for:
            reason = 'liquidity_already_raised'
        else:
            books.move(payer.account_id, books.reserve, bid.price.ticks, 'loan_sale', bid.bid_id)
            books.claims[claim.claim_id] = replace(claim, creditor=bid.buyer, carried_ticks=bid.price.ticks)
            accepted.append(Sale(bid, claim.carried_ticks))
            continue
        rejected.append((bid.bid_id, reason))
    return tuple(accepted), tuple(rejected)


def _premium_fund(ledger, wave, books, insurance):
    account = books.cash_account(insurance.cash_account)
    require(account.holder != books.bank, 'insurer must be separate from the bank')
    members = {row.creditor for row in books.claims.values()
               if row.instrument == 'deposit' and row.obligor == books.bank}
    members.discard(account.holder)
    cap = books.amount(insurance.per_depositor)
    premium_total = 0
    for entry in ledger.journal:
        if not any(posting.account_id == account.account_id for posting in entry.postings):
            continue
        require(entry.event.when < wave.event.when and entry.event.kind == 'insurance_premium'
                and len(entry.settlements) == 1, 'insurance requires advance premium funding')
        settled, = entry.settlements
        payment = settled.payment
        payer = ledger.account(payment.source)
        require(payment.destination == account.account_id and payer.holder in members
                and entry.event.actor_id == payment.actor_id == payer.holder
                and payer.instrument == 'cash' and settled.paid_ticks == payment.amount.ticks,
                'insurance premium must transfer named existing cash')
        premium_total += settled.paid_ticks
    require(premium_total > 0 and premium_total == account.balance.ticks,
            'insurance requires advance premium funding')
    return account, cap


def _insure(books, account, cap, payouts):
    eligible = tuple(row for row in books.claims.values()
                     if row.obligor == books.bank and row.instrument == 'deposit' and row.face_ticks)
    faces = Counter()
    for row in eligible:
        require(row.creditor != account.holder, 'insurer cannot pay itself')
        faces[row.creditor] += row.face_ticks
    coverage = {owner: min(cap, ticks) for owner, ticks in faces.items()}
    available = min(sum(coverage.values()), books.available(account.account_id))
    by_owner = prorate(available, coverage)
    paid = []
    for row in eligible:
        ticks = min(row.face_ticks, by_owner.get(row.creditor, 0))
        if ticks:
            recipient = _payout(books, payouts, row.creditor)
            books.move(account.account_id, recipient, ticks, 'insurance', row.claim_id)
            books.reduce(row, ticks)
            subrogated = f'@subrogation:{row.claim_id}'
            require(subrogated not in books.claims, 'duplicate subrogation position')
            books.claims[subrogated] = replace(row, claim_id=subrogated, asset_account=subrogated,
                                              creditor=account.holder, face_ticks=ticks, carried_ticks=ticks,
                                              restricted_ticks=0)
            by_owner[row.creditor] -= ticks
            paid.append(InsurancePayment(row.claim_id, row.creditor, subrogated, ticks))
    return tuple(paid)


def _payout(books, payouts, creditor):
    return books.cash_account(payouts.get(creditor), creditor).account_id


def _liquidate(books, payouts):
    require(not any(row.creditor == books.bank and row.face_ticks for row in books.claims.values()),
            'estate still owns claims without funded realization or legal discharge')
    require(all(row.holder != books.bank or row.account_id == books.reserve or not row.balance.ticks
                for row in books.settlement.values())
            and books.available(books.reserve) == books.settlement[books.reserve].balance.ticks,
            'estate still holds restricted or non-reserve assets')
    obligations = tuple(row for row in books.claims.values() if row.obligor == books.bank and row.face_ticks)
    creditor_results = []
    for rank in sorted({row.priority for row in obligations}):
        at_rank = tuple(row for row in obligations if row.priority == rank)
        owed = {row.claim_id: row.face_ticks for row in at_rank}
        paid = prorate(min(books.available(books.reserve), sum(owed.values())), owed)
        for row in at_rank:
            require(row.face_ticks == books.executable(row), 'restricted or unavailable claim')
            ticks = paid.get(row.claim_id, 0)
            if ticks:
                recipient = _payout(books, payouts, row.creditor)
                books.move(books.reserve, recipient, ticks, 'liquidation', row.claim_id)
            books.claims[row.claim_id] = replace(row, face_ticks=0, carried_ticks=0)
            creditor_results.append(CreditorResult(row, ticks, row.face_ticks - ticks))
    return tuple(creditor_results)


def resolve_wave(ledger: BankLedger, wave: Entry, event: Event, bank: int, *,
                 owners: tuple[Share, ...] = (), policy: BankPolicy = BankPolicy(),
                 bids: tuple[Bid, ...] = (), contributions: tuple[Contribution, ...] = (),
                 insurance: Insurance | None = None, liquidate: bool = False,
                 payouts: dict[int, str] | None = None) -> Result:
    """Continue the latest E03 wave on an isolated set of resolution books."""
    require(ledger.journal[-1] is wave and wave.event.actor_id == 0 and wave.event.kind != 'opening'
            and (wave.settlements or not wave.postings)
            and event.actor_id == 0 and event.when > wave.event.when and event.when.period == wave.event.when.period
            and not any(entry.event.event_id == event.event_id for entry in ledger.journal),
            'requires latest E03 clearing wave and a subsequent resolution event in the same quarter')
    require(isinstance(policy, BankPolicy), 'invalid bank policy')
    require(insurance is None or liquidate, 'this insurer pays on liquidation')
    payouts = dict(payouts or {})
    for settled in wave.settlements:
        _redemption(ledger, bank, settled.payment)
    pre_run, opening, books = _opening_books(ledger, bank, wave, event.when)
    require(not wave.settlements or pre_run.bank.equity >= 0,
            'known insolvent bank cannot settle a cash withdrawal wave')
    shares = {share.owner: share.units for share in owners}
    require(len(shares) == len(owners) and all(integer(owner, 1) and integer(weight, 1)
                                              for owner, weight in shares.items()),
            'invalid equity ownership shares')
    for owner in shares:
        require(owner != bank, 'bank cannot own its own equity')
        ledger.balance_sheet(owner)
    by_account = {row.asset_account: row.claim_id for row in opening.claims}
    pending = {row.claim_id: books.executable(row) for row in opening.claims}
    queue = []
    for settled in wave.settlements:
        key = by_account.get(settled.payment.source)
        eligible = min(settled.unpaid_ticks, pending.get(key, 0))
        if key is not None:
            pending[key] -= eligible
        queue.append((settled, key, eligible))
    insurer = _premium_fund(ledger, wave, books, insurance) if insurance is not None else None
    residual = sum(eligible for _, _, eligible in queue)
    sold, rejected = _sell(books, bids, residual, liquidate)
    added_capital = Counter()
    for contribution in contributions:
        require(contribution.owner in shares, 'recapitalization requires identified existing owner funding')
        payer = books.cash_account(contribution.funding, contribution.owner)
        ticks = books.amount(contribution.amount)
        books.move(payer.account_id, books.reserve, ticks, 'equity_contribution', str(contribution.owner))
        added_capital[contribution.owner] += ticks
    require(insurer is None or books.settlement[insurer[0].account_id] == insurer[0],
            'premium reserve cannot also fund a bid or contribution')

    retries = {}
    paid_by_insurer, creditor_results = (), ()
    distribution = {}
    if liquidate:
        if insurer is not None:
            paid_by_insurer = _insure(books, *insurer, payouts)
        creditor_results = _liquidate(books, payouts)
        distribution = _owner_value(books.available(books.reserve), shares)
        for owner, ticks in distribution.items():
            recipient = _payout(books, payouts, owner)
            books.move(books.reserve, recipient, ticks, 'owner_distribution', str(owner))
    elif books.snapshot().bank.equity >= 0:
        for settled, key, eligible in queue:
            payment = settled.payment
            ticks = min(eligible, books.available(books.reserve))
            if ticks:
                books.move(books.reserve, payment.destination, ticks, 'run_residual', payment.payment_id)
                books.reduce(books.claims[key], ticks)
                retries[payment.payment_id] = ticks

    requests = []
    for settled, key, eligible in queue:
        payment = settled.payment
        recovered = retries.get(payment.payment_id, 0)
        remaining = settled.unpaid_ticks - recovered
        frozen = 0 if liquidate else eligible - recovered
        if frozen:
            reason = 'frozen'
        elif liquidate and eligible:
            reason = 'estate_waterfall'
        else:
            reason = 'insufficient_payment_funds' if remaining else 'settled'
        requests.append(RequestResult(payment, key, payment.actor_id, settled.paid_ticks,
                                      settled.reason, recovered, remaining, frozen, reason))
    closing = books.snapshot()
    opening_value = _owner_value(max(0, opening.bank.equity), shares)
    closing_value = _owner_value(max(0, closing.bank.equity), shares)
    owner_results = tuple(OwnerResult(owner, opening_value.get(owner, 0), added_capital[owner],
                                      closing_value.get(owner, 0), distribution.get(owner, 0))
                          for owner in sorted(shares))
    require(closing.stock == opening.stock, 'resolution changed settlement stock')
    reserve_ok = books.available(books.reserve) >= policy.reserve_floor * closing.bank.deposits
    capital_ok = closing.bank.equity >= policy.capital_floor * (closing.bank.loans - closing.bank.allowance)
    if liquidate:
        status = 'liquidated'
    elif closing.bank.equity < 0:
        status = 'insolvent'
    elif any(row.frozen_ticks for row in requests):
        status = 'frozen'
    elif not reserve_ok or not capital_ok:
        status = 'prudential_hold'
    else:
        status = 'open'
    return Result(wave, event, pre_run, opening, closing, tuple(requests), tuple(books.moves), sold,
                  rejected, paid_by_insurer, creditor_results, owner_results, status, reserve_ok, capital_ok)


def _owner_value(ticks, shares):
    require(ticks == 0 or shares, 'positive equity requires identified owners')
    return prorate(ticks, shares)
