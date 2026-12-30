"""Synthetic checks for project timing and exposure on the normal investment path."""
from dataclasses import dataclass, fields, replace
from unittest import TestCase
from unittest.mock import patch

from studies.fit.adaptive.conditions import Signal
from studies.fit.continuity import model as continuity
from studies.fit.growing.model import CAPITAL_RATIO, WEAR, innovations
from studies.fit.renewal import model as renewal, projects as ledger
from studies.fit.renewal.test_model import configuration

from . import projects


@dataclass(frozen=True, slots=True)
class Design(continuity.Design):
    defer_replacement: bool = True
    exposed_expansion: bool = True


class Projects(TestCase):
    def setUp(self):
        self.p, self.supply, base, self.oil = configuration(8)
        self.design = Design(**{f.name: getattr(base, f.name) for f in fields(base)})
        self.old, self.initial = continuity.opening(self.p, self.design)

    def decide(self, *, prior=None, policy=None, oil=Signal(), active=None, gap=0.,
               old=None, asset_demand=None):
        return projects._investment(self.old if old is None else old,
                                    self.initial if prior is None else prior,
                                    self.initial, self.p, self.design if policy is None else policy,
                                    oil, self.old.potential, (.02 + .006) * CAPITAL_RATIO, gap,
                                    self.initial.active if active is None else active,
                                    asset_demand=asset_demand)

    def test_extraction_and_suppliers_react_once_and_reverse(self):
        exposure = projects.buyer_exposure(self.initial)
        for i, e in enumerate(exposure):
            numerator = self.initial.shipments[0][i] + self.initial.shipments[1][i]
            self.assertEqual(e, 0. if i < 2 else numerator / self.initial.sales[i])
        self.assertGreater(exposure[2], 0.)
        self.assertEqual(exposure[6], 0.)

        control = replace(self.design, exposed_expansion=False)
        for impulse in (.5, 2.):
            oil = Signal(impulse=impulse)
            baseline, *_ = self.decide(policy=control, oil=oil)
            actual, *_ = self.decide(oil=oil)
            for i in (0, 1, 6, 7):
                self.assertEqual(actual[i], baseline[i])
            for i in (2, 3, 4, 5, 8, 9):
                n, m = baseline[i].expansion.proposed, actual[i].expansion.proposed
                self.assertLessEqual(abs(m - n * (1 + exposure[i] * (impulse - 1))), 1.)
                self.assertGreater((m - n) * (impulse - 1), 0)
                self.assertEqual(actual[i].replacement, baseline[i].replacement)

    def test_deferral_and_recovery_conserve_wear_and_queue(self):
        negative = replace(self.initial, confidence=(-.8,)*len(self.initial.capital))
        decisions, approvals, limited = self.decide(prior=negative, oil=Signal(collateral=.6))
        next_gap, next_stock, repairs = [], [], []
        for i, d in enumerate(decisions):
            wear = round(WEAR * negative.capital[i])
            self.assertEqual(d.wear, wear)
            self.assertEqual(d.replacement.proposed, (wear + 1) // 2)
            self.assertEqual(d.requested, approvals[i] + limited[i])
            offer = replace(ledger.propose(1, ledger.opening_vintages(i), ((), ()),
                                           d.expansion.proposed, wear), replacement=(wear + 1) // 2)
            ledger.validate(offer, d)
            execution = ledger.execute(d, approvals[i] // 2)
            self.assertEqual(execution.maintenance_gap, wear - execution.replacement)
            next_gap.append(execution.maintenance_gap)
            next_stock.append(negative.capital[i] - wear + approvals[i] // 2)
            repairs.append(execution.replacement)

        recovery = replace(self.initial, decisions=decisions, maintenance_gap=tuple(next_gap),
                           capital=tuple(next_stock))
        resumed, approval, limit = self.decide(prior=recovery, old=replace(self.old, period=1))
        for i, d in enumerate(resumed):
            wear = round(WEAR * next_stock[i])
            uncovered = next_gap[i] - decisions[i].replacement.backlog
            self.assertEqual(d.replacement.proposed, wear + min(uncovered, max(1, (wear+3)//4)))
            execution = ledger.execute(d, approval[i], maintenance_gap=next_gap[i])
            self.assertEqual(execution.maintenance_gap + execution.replacement + repairs[i],
                             decisions[i].wear + wear)
            self.assertEqual(d.requested, approval[i] + limit[i])

        direct, *_ = self.decide(oil=Signal(collateral=.6))
        self.assertEqual(direct[0].replacement.proposed, -(-3 * direct[0].wear // 5))
        self.assertEqual(direct[6].replacement.proposed, direct[6].wear)

    def test_asset_factor_moves_fresh_flow_even_with_other_switches_off(self):
        policy = replace(self.design, defer_replacement=False, exposed_expansion=False)
        base, *_ = self.decide(policy=policy)
        demand = (2.,) + (1.,)*9
        moved, *_ = self.decide(policy=policy, asset_demand=demand)
        new_flow = .25 * policy.weights[0] / sum(policy.weights) * .006 * CAPITAL_RATIO
        self.assertLessEqual(abs(moved[0].expansion.proposed - base[0].expansion.proposed
                                 - self.old.potential * new_flow), 1.)
        self.assertEqual(moved[0].replacement, base[0].replacement)
        self.assertEqual(moved[1:], base[1:])
        for invalid in ((1.,)*9, (0.,)*10, (float("nan"),)*10):
            with self.assertRaises(ValueError):
                self.decide(asset_demand=invalid)

    def test_estate_cancels_pending_once_and_ledger_checks_wear(self):
        decisions, *_ = self.decide(gap=.045)
        d = decisions[0]
        self.assertGreater(d.backlog, 0)
        prior = replace(self.initial, decisions=decisions,
                        maintenance_gap=tuple(x.wear for x in decisions))
        active = (False,) + self.initial.active[1:]
        failed, approvals, limits = self.decide(prior=prior, active=active,
                                                old=replace(self.old, period=1))
        estate = failed[0]
        self.assertEqual((estate.requested, estate.backlog, approvals[0], limits[0]), (0, 0, 0, 0))
        self.assertEqual(estate.cancelled, d.backlog)
        self.assertEqual(ledger.execute(estate, 0, maintenance_gap=d.wear).maintenance_gap, 0)

        offer = ledger.propose(2, ledger.opening_vintages(0), d.pending, 0, estate.wear,
                               maintenance_gap=d.wear, active=False)
        ledger.validate(offer, estate)
        with self.assertRaises(ArithmeticError):
            ledger.validate(offer, replace(estate, cancelled=estate.cancelled + 1))

    def test_expiring_replacement_intention_does_not_clear_wear(self):
        decisions, *_ = self.decide()
        expired = ledger.Cohort(created=1, band=3, edition=0, deadline=4, lots=10)
        previous = replace(decisions[0], pending=((expired,), ()))
        prior = replace(self.initial, decisions=(previous,) + decisions[1:], maintenance_gap=(10,) +
                        tuple(d.wear for d in decisions[1:]))
        revised, *_ = self.decide(prior=prior, old=replace(self.old, period=4),
                                  oil=Signal(collateral=.5))
        d = revised[0]
        self.assertEqual(d.replacement.expired, 10)
        self.assertEqual(d.replacement.released, 0)
        self.assertEqual(ledger.execute(d, 0, maintenance_gap=10).maintenance_gap, 10 + d.wear)

    def test_integrated_legacy_controls_and_active_ledgers(self):
        control = replace(self.design, defer_replacement=False, exposed_expansion=False)
        tape = innovations(42, 8)
        events = self.oil[:2] + (Signal(.45, .6), Signal(1.9, .9)) + self.oil[4:]
        reference = continuity.compare(tape, self.p, self.supply, control, events)
        with patch.object(renewal, "_investment", wraps=projects._investment) as decide:
            self.assertEqual(continuity.compare(tape, self.p, self.supply, control, events), reference)
            neutral = continuity.compare(tape, self.p, self.supply, self.design, self.oil)
            runs = continuity.compare(tape, self.p, self.supply, self.design, events)
        self.assertEqual(decide.call_count, 3 * 3 * len(tape))
        self.assertNotEqual(runs["F"].states[3].decisions, reference["F"].states[3].decisions)
        self.assertEqual(runs["B"], runs["K"])
        for arm, run in runs.items():
            self.assertIsNone(run.failure)
            self.assertEqual(neutral[arm].states[:3], run.states[:3])
            self.assertNotEqual(neutral[arm].states[3].expansion_plan, run.states[3].expansion_plan)
            for old, row, previous, current in zip(run.rows[:-1], run.rows[1:], run.states[:-1],
                                                    run.states[1:], strict=True):
                self.assertEqual(old.capital - row.wear + row.investment, row.capital)
                for i, d in enumerate(current.decisions):
                    self.assertEqual(current.investment[i], current.replacement[i] + current.expansion[i])
                    self.assertEqual(current.maintenance_gap[i] + current.replacement[i],
                                     previous.maintenance_gap[i] + d.wear if current.active[i] else 0)
