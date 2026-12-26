"""Acceptance for the typed state schema using an invented two-region economy."""
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import tempfile
import unittest

from lab.state import (
    Account, Actor, Amount, Asset, Event, Observation, Order, Period, Reservation, Snapshot,
    Stamp, Unit, dump_snapshot, load_snapshot,
)

CAD = Unit("CAD", "currency", 100)
BTC = Unit("BTC", "currency", 100_000_000)
WASHER = Unit("washer", "good", 1)
INDEX = Unit("index_point", "price_index", 1)
TODAY = Stamp(Period(5), 3, 8)


def example():
    return Snapshot(
        study=1, world=7, branch="fixed", as_of=TODAY,
        units=(CAD, BTC, WASHER, INDEX),
        actors=(
            Actor(1, "household", Period(0), "east"),
            Actor(2, "household", Period(0), "west", exit=Period(4)),
            Actor(3, "bank", Period(0), "east"),
            Actor(4, "bank", Period(0), "west"),
            Actor(5, "firm", Period(0), "west"),
        ),
        accounts=(
            Account("cash", 1, Amount(3000, CAD), restricted_ticks=1200),
            Account("custody", 1, Amount(100_000_001, BTC), issuer_or_outside=4),
        ),
        events=(Event("departure", Stamp(Period(4), 0, 2), "exit", 2, "migration"),),
        orders=(Order("order", 1, Amount(3, WASHER), Amount(1, WASHER), "stockout"),),
        reservations=(Reservation("hold", "cash", "order", Amount(1200, CAD),
                                  Stamp(Period(5), 3, 1), Stamp(Period(5), 4, 0)),),
        observations=(Observation("cpi", "synthetic-source", Period(4),
                                  Stamp(Period(5), 0, 0), Amount(101, INDEX)),),
        assets=(Asset("production-line", 5, "west", Amount(3, WASHER)),),
    )


class StateTest(unittest.TestCase):
    def test_versioned_round_trip_preserves_records_and_integer_ticks(self):
        original = example()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            dump_snapshot(original, path)
            self.assertEqual(json.loads(path.read_text())["schema_version"], 1)
            restored = load_snapshot(path)
        self.assertEqual(restored, original)
        self.assertIs(type(restored), Snapshot)
        self.assertIs(type(restored.accounts), tuple)
        self.assertIs(type(restored.accounts[0].balance.ticks), int)
        self.assertIs(type(restored.actors[1].exit), Period)
        self.assertEqual(restored.accounts[0].restricted_ticks, 1200)
        self.assertEqual(restored.accounts[1].balance, Amount(100_000_001, BTC))
        self.assertEqual(restored.orders[0].remaining, Amount(2, WASHER))
        with self.assertRaises(FrozenInstanceError):
            restored.orders[0].order_id = "changed"

    def test_empty_state_is_valid(self):
        snapshot = Snapshot(1, 8, "fixed", TODAY)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            dump_snapshot(snapshot, path)
            self.assertEqual(load_snapshot(path), snapshot)

    def test_reused_ids_fail_before_reference_resolution(self):
        state = example()
        for table, key in (("actors", "actor_id"), ("events", "event_id"),
                           ("reservations", "reservation_id"), ("assets", "asset_id")):
            with self.subTest(table=table):
                rows = getattr(state, table)
                with self.assertRaisesRegex(ValueError, f"reused {key}"):
                    replace(state, **{table: rows + rows[:1]})

    def test_units_must_match_in_order_and_reservation(self):
        state = example()
        with self.assertRaisesRegex(ValueError, "mixed units in order"):
            replace(state.orders[0], filled=Amount(1, BTC))
        with self.assertRaisesRegex(ValueError, "mixed units in reservation"):
            replace(state, reservations=(replace(state.reservations[0], amount=Amount(1200, BTC)),))
        scaled_cad = replace(CAD, ticks_per_unit=1)
        with self.assertRaisesRegex(ValueError, "unit is undeclared"):
            replace(state, accounts=(replace(state.accounts[0], balance=Amount(3000, scaled_cad)),
                                     state.accounts[1]))

    def test_expired_reservation_and_same_quarter_future_release_are_rejected(self):
        state = example()
        with self.assertRaisesRegex(ValueError, "stale reservation"):
            replace(state, as_of=state.reservations[0].expires_at)
        next_sequence = replace(TODAY, sequence=TODAY.sequence + 1)
        with self.assertRaisesRegex(ValueError, "future release"):
            replace(state, observations=(replace(state.observations[0], available_at=next_sequence),))

    def test_two_locks_cannot_spend_the_same_restricted_ticks(self):
        state = example()
        additional = replace(state.reservations[0], reservation_id="another", amount=Amount(1, CAD))
        with self.assertRaisesRegex(ValueError, "reservations exceed restricted"):
            replace(state, reservations=state.reservations + (additional,))

    def test_reservation_cannot_precede_account_availability(self):
        state = example()
        opened = state.reservations[0].opened_at
        too_late = replace(opened, sequence=opened.sequence + 1)
        with self.assertRaisesRegex(ValueError, "before account availability"):
            replace(state, accounts=(replace(state.accounts[0], availability=too_late),
                                     state.accounts[1]))
        replace(state, accounts=(replace(state.accounts[0], availability=opened),
                                 state.accounts[1]))

    def test_event_must_fall_within_actors_lifetime(self):
        state = example()
        before_birth = replace(state.actors[1], birth=Period(4))
        before_exit = replace(state.events[0], when=Stamp(Period(3), 0, 0))
        replace(state, events=(before_exit,))
        replace(state, actors=state.actors + (Actor(6, "firm", Period(10), "east"),))
        with self.assertRaisesRegex(ValueError, "event before actor birth"):
            replace(state, actors=(state.actors[0], before_birth, *state.actors[2:]),
                    events=(before_exit,))
        with self.assertRaisesRegex(ValueError, "event after actor exit"):
            replace(state, events=(replace(state.events[0], when=TODAY),))

    def test_reader_rejects_unsupported_version_and_coerced_ticks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.json"
            dump_snapshot(example(), path)
            content = json.loads(path.read_text())
            content["schema_version"] = True
            path.write_text(json.dumps(content))
            with self.assertRaisesRegex(ValueError, "unsupported snapshot version"):
                load_snapshot(path)
            content["schema_version"] = 1
            content["snapshot"]["accounts"][0]["balance"]["ticks"] = 3000.0
            path.write_text(json.dumps(content))
            with self.assertRaisesRegex(ValueError, "ticks must be int"):
                load_snapshot(path)
            path.write_text('{"schema_version":1,"schema_version":1,"snapshot":{}}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON field"):
                load_snapshot(path)

    def test_order_cannot_precede_buyer_birth(self):
        state = example()
        future_buyer = replace(state.actors[0], birth=Period(6))
        with self.assertRaisesRegex(ValueError, "order before buyer birth"):
            replace(state, actors=(future_buyer, *state.actors[1:]), reservations=())
        replace(state, actors=(future_buyer, *state.actors[1:]), orders=(), reservations=())

    def test_hold_requires_buyer_active_at_opening_and_at_snapshot(self):
        state = example()
        hold = state.reservations[0]
        late_buyer = replace(state.actors[0], birth=TODAY.period)
        premature = replace(hold, opened_at=Stamp(Period(4), 3, 1))
        with self.assertRaisesRegex(ValueError, "reservation before buyer birth"):
            replace(state, actors=(late_buyer, *state.actors[1:]), reservations=(premature,))
        departed_buyer = replace(state.actors[0], exit=Period(4))
        with self.assertRaisesRegex(ValueError, "reservation after buyer exit"):
            replace(state, actors=(departed_buyer, *state.actors[1:]))
        started_earlier = replace(hold, opened_at=Stamp(Period(4), 3, 1))
        with self.assertRaisesRegex(ValueError, "reservation after buyer exit"):
            replace(state, actors=(departed_buyer, *state.actors[1:]), reservations=(started_earlier,))
        exiting_today = replace(departed_buyer, exit=TODAY.period)
        replace(state, actors=(exiting_today, *state.actors[1:]))
        fulfilled = replace(state.orders[0], filled=state.orders[0].requested, residual_reason=None)
        replace(state, actors=(departed_buyer, *state.actors[1:]), orders=(fulfilled,), reservations=())
