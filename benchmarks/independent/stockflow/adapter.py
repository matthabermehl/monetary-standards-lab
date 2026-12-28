"""Apply the common tape to the E03 institution and observe its financial books."""
from lab.bank import BankLedger, BankPolicy, CreditLine, Payment, Refusal
from lab.ledger import Claim
from lab.state import Account, Actor, Amount, Asset, Event, Period, Stamp, Unit

from .model import FinancialRow

BANK_A, BANK_B, BORROWER, SELLER, SAVER, ISSUER = range(1, 7)
UNIT = Unit('SYNTH', 'currency', 1)


def opening_ledger(o):
    period = Period(0)
    actors = tuple(Actor(i, kind, period, 'fixture') for i, kind in enumerate(
        ('bank', 'bank', 'household', 'household', 'household', 'issuer'), start=1))
    accounts = []
    claims = []
    for name, holder, debtor, kind, ticks in (
        ('a_reserve', BANK_A, ISSUER, 'reserve', o.a_reserves),
        ('b_reserve', BANK_B, ISSUER, 'reserve', o.b_reserves),
        ('old_loan', BANK_A, SAVER, 'loan', o.old_loan),
        ('mortgage', BANK_A, BORROWER, 'loan', 0),
        ('other_loan', BANK_A, BORROWER, 'loan', 0),
        ('interbank', BANK_B, BANK_A, 'loan', 0),
        ('saver_deposit', SAVER, BANK_A, 'deposit', o.saver_deposit),
        ('borrower_a_deposit', BORROWER, BANK_A, 'deposit', 0),
        ('borrower_b_deposit', BORROWER, BANK_B, 'deposit', o.borrower_b_deposit),
        ('seller_deposit', SELLER, BANK_B, 'deposit', 0),
    ):
        liability = f'{name}_liability'
        accounts.extend((
            Account(name, holder, Amount(ticks, UNIT), issuer_or_outside=debtor, instrument=kind),
            Account(liability, debtor, Amount(ticks, UNIT), issuer_or_outside=debtor, instrument='liability'),
        ))
        claims.append(Claim(name, name, liability))
    policy = BankPolicy(o.capital_floor, o.reserve_floor)
    assets = tuple(Asset(asset, owner, 'fixture', Amount(1, Unit('ITEM', 'goods', 1)))
                   for asset, owner in (('home', BORROWER), ('equipment', BANK_A)))
    return BankLedger(actors=actors, accounts=tuple(accounts), claims=tuple(claims), unit=UNIT,
                      as_of=Stamp(period, 0, 0), policies={BANK_A: policy, BANK_B: policy},
                      assets=assets, central_bank=ISSUER)


def read_books(ledger):
    claims = ledger.reconcile()
    borrower = ledger.balance_sheet(BORROWER)
    issuer = ledger.balance_sheet(ISSUER)
    stocks = {
        'issuer_reserves_due': issuer.liabilities, 'issuer_equity': issuer.equity,
        'settlement_stock': ledger.stock,
        'borrower_debts': borrower.liabilities, 'borrower_net_worth': borrower.equity,
        'saver_debt': ledger.balance_sheet(SAVER).liabilities,
        'home_lien': ledger.lien('home'), 'equipment_lien': ledger.lien('equipment'),
    }
    for field in ('borrower_a_deposit', 'borrower_b_deposit', 'seller_deposit',
                  'saver_deposit', 'mortgage', 'other_loan'):
        stocks[field] = claims[field]
    for prefix, bank in (('a', BANK_A), ('b', BANK_B)):
        sheet = ledger.bank_balance(bank)
        for field in ('reserves', 'loans', 'deposits', 'other_liabilities', 'equity'):
            stocks[f'{prefix}_{field}'] = getattr(sheet, field)
    return stocks


def execute(ledger, opening, command, sequence):
    def event(actor):
        return Event(command.event, Stamp(Period(command.quarter), 1, sequence), 'bank', actor, command.kind)

    ticks = Amount(command.ticks, UNIT)
    interest = Amount(command.interest, UNIT)
    match command.kind:
        case 'originate':
            return ledger.originate(event(BANK_A), 'mortgage', 'borrower_a_deposit', ticks, collateral='home')
        case 'purchase':
            return ledger.transfer(
                event(BORROWER), Payment(command.event, BORROWER, 'borrower_a_deposit', 'seller_deposit', ticks))
        case 'external_credit' | 'internal_credit':
            destination = 'seller_deposit' if command.kind == 'external_credit' else None
            return ledger.originate(event(BANK_A), 'other_loan', 'borrower_a_deposit', ticks, destination=destination)
        case 'mortgage_payment':
            return ledger.repay(event(BORROWER), 'mortgage', 'borrower_b_deposit', ticks, interest=interest)
        case 'discharge':
            return ledger.charge_off(event(BANK_A), 'mortgage', ticks)
        case 'facility_open':
            limit = opening.facility_collateral * (1 - opening.facility_haircut)
            if limit.denominator != 1:
                raise ValueError('fixture facility limit must be exactly representable in ticks')
            line = CreditLine('interbank', 'equipment', Amount(opening.facility_collateral, UNIT),
                              opening.facility_haircut, Amount(int(limit), UNIT), 'b_reserve')
            return ledger.open_line(event(BANK_B), line)
        case 'facility_draw':
            return ledger.draw_line(event(BANK_A), 'interbank', ticks)
        case 'facility_repay':
            return ledger.repay_line(event(BANK_A), 'interbank', ticks, interest=interest)
        case 'facility_close':
            return ledger.close_line(event(BANK_A), 'interbank')
        case _:
            raise ValueError(f'unknown event kind: {command.kind}')


def production_replay(case):
    ledger = opening_ledger(case.opening)
    rows = [FinancialRow(0, 'opening', 'settled', read_books(ledger))]
    for sequence, command in enumerate(case.events, start=1):
        before = ledger.accounts, ledger.journal, ledger.as_of, ledger.stock
        try:
            entry = execute(ledger, case.opening, command, sequence)
        except Refusal as exc:
            if (ledger.accounts, ledger.journal, ledger.as_of, ledger.stock) != before:
                raise ValueError(f'Q{command.quarter} {command.event}: refusal changed the production ledger') from exc
            quarter, name, outcome = command.quarter, command.event, str(exc)
        else:
            if ledger.journal != before[1] + (entry,):
                raise ValueError(f'Q{command.quarter} {command.event}: expected one committed production entry')
            quarter, name, outcome = entry.event.when.period.quarter, entry.event.event_id, 'settled'
        rows.append(FinancialRow(quarter, name, outcome, read_books(ledger)))
    return tuple(rows)
