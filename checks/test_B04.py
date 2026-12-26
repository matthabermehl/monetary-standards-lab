"""Two-quarter clock acceptance through the real reference CLI."""
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


from lab.clock import Clock, ClockError, InjectedCrash, Phase
from lab.clock.checkpoint import Checkpoints
from lab.clock.fixture import example
from lab.draws import draw
from lab.state import Period


ROOT = Path(__file__).resolve().parents[1]


def invoke(run, *flags):
    return subprocess.run(
        [sys.executable, "-B", "-m", "lab.clock", str(run), *flags],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )


def result(run):
    manifest = json.loads((run / "manifest.json").read_text())
    trace = (run / manifest["checkpoint"]["file"]).read_bytes()
    return manifest, trace


class ClockTest(unittest.TestCase):
    def test_fresh_process_resume_matches_two_quarter_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = Path(directory)
            full, interrupted = paths / "full", paths / "interrupted"
            direct = invoke(full)
            self.assertEqual(direct.returncode, 0, direct.stderr)
            crash = invoke(interrupted, "--crash-quarter", "1")
            self.assertEqual(crash.returncode, 75, crash.stderr)
            self.assertIn("after allocation", crash.stderr)
            manifest, _ = result(interrupted)
            self.assertEqual(manifest["next_quarter"], 1)
            replay = invoke(interrupted, "--resume")
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertEqual(result(full)[1], result(interrupted)[1])
            manifest, trace = result(interrupted)
            self.assertEqual(manifest["next_quarter"], 2)
            self.assertEqual(json.loads(trace)["quarters"][-1]["wage_claims"][0]["outstanding"]["ticks"], 3)
            quarters = json.loads(trace)["quarters"]
            first, second = quarters
            opening_second = second["phases"][0]["snapshot"]
            self.assertEqual(opening_second["reservations"], [])
            self.assertEqual({order["order_id"]: order["residual_reason"] for order in opening_second["orders"]},
                             {"purchase-machine": None, "purchase-spare": "expired"})
            self.assertEqual(second["journal"][0]["event"]["reason"], "expired")
            self.assertEqual([row["observation_id"] for row in opening_second["observations"]], ["initial-index"])
            self.assertEqual([row["observation_id"] for row in second["phases"][1]["snapshot"]["observations"]],
                             ["initial-index", "lagged-index"])
            closes = [row["phases"][-1]["snapshot"] for row in quarters]
            self.assertEqual([{asset["asset_id"]: asset["owner_id"] for asset in close["assets"]}
                              for close in closes], [{"machine": 1, "spare": 2}] * 2)
            self.assertEqual([row["settlement_stock"][0]["ticks"] for row in quarters], [20, 20])
            cash = {row["account_id"]: row["balance"]["ticks"] for row in closes[-1]["accounts"]
                    if row["instrument"] == "cash"}
            self.assertEqual(cash, {"buyer": 15, "payroll": 0, "seller": 5})
            claim = second["wage_claims"][0]
            self.assertEqual((claim["obligor"], claim["holder"], claim["face"]["ticks"]), (5, 1, 8))
            self.assertEqual([row["quarter"] for row in quarters], [0, 1])
            self.assertEqual(sum(entry["event"]["kind"] == "payroll" for entry in first["journal"]), 1)

    def test_no_partial_state_publishes_at_each_interruption_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = Path(directory)
            full = paths / "full"
            completed = invoke(full)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            expected = result(full)[1]
            for stage, progress in (("after-posting", 0), ("during-trace", 0), ("after-trace", 0),
                                    ("before-pointer", 0), ("after-pointer", 1)):
                with self.subTest(stage=stage):
                    run = paths / stage
                    stopped = invoke(run, "--crash-quarter", "0", "--crash-stage", stage)
                    self.assertEqual(stopped.returncode, 75, stopped.stderr)
                    manifest, _ = result(run)
                    self.assertEqual(manifest["next_quarter"], progress)
                    if stage == "during-trace":
                        (partial,) = run.glob("close-0001-*/trace.json")
                        with self.assertRaises(json.JSONDecodeError):
                            json.loads(partial.read_bytes())
                    resumed = invoke(run, "--resume")
                    self.assertEqual(resumed.returncode, 0, resumed.stderr)
                    self.assertEqual(result(run)[1], expected)

    def test_corrupt_checkpoint_and_duplicate_checkpoint_writers_fail(self):
        plan = example()
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory) / "run"
            first, second = Clock(plan), Clock(plan)
            a, b = Checkpoints(run, plan), Checkpoints(run, plan)
            mismatched = Clock(replace(plan, branch="other"))
            with self.assertRaisesRegex(ClockError, "clock plan differs"):
                a.start(mismatched)
            self.assertFalse(run.exists())
            a.start(first)
            with self.assertRaisesRegex(ClockError, "clock plan differs"):
                b.restore(mismatched)
            b.restore(second)
            first.run_quarter(Period(0))
            second.run_quarter(Period(0))
            a.publish(first)
            manifest, expected = result(run)
            with self.assertRaisesRegex(ClockError, "already advanced"):
                b.publish(second)
            with self.assertRaisesRegex(ClockError, "duplicate or out-of-order"):
                a.publish(first)
            with self.assertRaisesRegex(ClockError, "clock plan differs"):
                a.publish(mismatched)
            self.assertEqual(result(run)[1], expected)
            path = run / manifest["checkpoint"]["file"]
            path.write_bytes(expected + b" ")
            failed = invoke(run, "--resume")
            self.assertEqual(failed.returncode, 1)
            self.assertIn("checkpoint checksum mismatch", failed.stderr)
            self.assertEqual(result(run)[0], manifest)

    def test_phase_records_are_immutable_and_clock_rejects_time_travel(self):
        clock = Clock(example())
        with self.assertRaisesRegex(ClockError, "time travel"):
            clock.run_quarter(Period(1))
        trace = clock.run_quarter(Period(0))
        self.assertEqual(tuple(row.snapshot.as_of.phase for row in trace.phases),
                         tuple(phase.value for phase in Phase))
        opening = trace.phases[0]
        with self.assertRaises(FrozenInstanceError):
            opening.snapshot.as_of = trace.phases[-1].snapshot.as_of
        with self.assertRaisesRegex(ClockError, "duplicate quarter commit"):
            clock.run_quarter(Period(0))
        self.assertEqual(clock.next_quarter, 1)
        innovation = opening.innovations[0]
        raw, uniform = draw(innovation.address)
        self.assertEqual((innovation.raw, innovation.uniform_hex), (raw, uniform.hex()))
        other_branch = Clock(replace(example(), branch="same-address"))
        self.assertEqual(other_branch.run_quarter(Period(0)).phases[0].innovations, opening.innovations)
        with self.assertRaises(InjectedCrash):
            clock.run_quarter(Period(1), crash_stage="after-allocation")
        self.assertEqual(clock.trace, (trace,))
        with self.assertRaisesRegex(ClockError, "requires restart"):
            clock.run_quarter(Period(1))

    def test_indivisible_title_rejects_excess_quantity_and_rations_competing_orders(self):
        plan = example()
        initial, subsequent = plan.quarters
        purchase, pending = initial.purchases
        excessive = replace(purchase, quantity=replace(purchase.quantity, ticks=5))
        with self.assertRaisesRegex(ClockError, "exact capacity"):
            Clock(replace(plan, quarters=(replace(initial, purchases=(excessive, pending)), subsequent)))
        competing = replace(purchase, order_id="competing-machine", priority=1)
        ordered = replace(initial, purchases=(purchase, competing, pending))
        shuffled = replace(initial, purchases=(pending, competing, purchase))
        first = Clock(replace(plan, quarters=(ordered, subsequent))).run_quarter(Period(0))
        second = Clock(replace(plan, quarters=(shuffled, subsequent))).run_quarter(Period(0))
        self.assertEqual(first, second)
        close = first.phases[-1].snapshot
        self.assertEqual({row.order_id: (row.filled.ticks, row.residual_reason) for row in close.orders},
                         {"competing-machine": (0, "title_reserved"), "purchase-machine": (1, None),
                          "purchase-spare": (0, "awaiting_delivery")})
        self.assertEqual([entry.payment_id for entry in first.journal if entry.title], ["purchase-machine"])
