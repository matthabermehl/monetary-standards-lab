"""Verify matched transition replays on synthetic operating histories."""
from contextlib import redirect_stdout
from dataclasses import asdict, fields, replace
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from studies.fit.formation import model as formation
from studies.fit.formation.test_model import setup
from studies.fit.growing.fit import measures
from studies.fit.growing.model import Shock
from studies.fit.labour import metrics

from . import __main__, replay
from .test_model import design


class ReplayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        p, labour, plan, oil = setup(90)
        cls.formation = replay.previous.Case(p, labour, plan, oil)
        cls.transition = replay.Case(p, labour, design(plan), oil)
        cls.tape = (Shock(),) * 90
        cls.formation_runs = cls.formation.run(cls.tape)
        cls.actual = metrics.trajectory(cls.formation_runs["F"].rows)

    def test_all_disabled_preserves_every_inherited_field(self):
        inherited = replace(self.transition, policy=replace(self.transition.policy, **replay.DISABLED))
        for arm, run in inherited.run(self.tape).items():
            expected = self.formation_runs[arm]
            for field in fields(formation.Run):
                if field.name == "prefix":
                    for part in fields(expected.prefix):
                        self.assertEqual(getattr(run.prefix, part.name), getattr(expected.prefix, part.name))
                else:
                    self.assertEqual(getattr(run, field.name), getattr(expected, field.name))
        tapes = {133001: self.tape}
        _, old, old_log = replay.evaluate(self.formation, tapes, self.actual)
        _, new, new_log = replay.evaluate(inherited, tapes, self.actual)
        def paths(log):
            return replay.previous.paths([dict(entry, window="development") for entry in log], replay.ARMS)

        old_paths, new_paths = paths(old_log), paths(new_log)
        replay.assert_inherited(new, new_paths, old, old_paths)
        altered = new_paths | {(133001, "F"): dict(new_paths[133001, "F"], Y=[999.])}
        with self.assertRaisesRegex(ArithmeticError, "changed formation paths"):
            replay.assert_inherited(new, altered, old, old_paths)

    def test_selected_and_frozen_parameters_supply_all_matched_controls(self):
        old = self.formation
        new = self.transition
        frozen = {"drift": 0.}
        selected = {"drift": .005}
        p = replace(new.p, demand_sd=.008)
        basis = {"adaptive": {"external": {}}}
        with patch.object(replay.fit, "design", return_value=new.policy), \
                patch.object(replay.formation_fit, "design", return_value=old.policy), \
                patch.object(replay.fit, "config", return_value=p), \
                patch.object(replay.formation_fit, "config", return_value=old.p), \
                patch.object(replay.conditions, "signals", return_value=old.oil), \
                patch.object(replay.measurement, "path", return_value=old.labour):
            cases = replay.cases({}, {}, old.policy, basis, {}, {}, selected, frozen)
        self.assertEqual(cases["formation"], old)
        full = cases["transition"]
        self.assertEqual(cases["formation_same_parameters"], replace(old, p=p, labour=full.labour))
        self.assertNotEqual(full.labour, old.labour)
        self.assertEqual(cases["common_prior"], replace(full, common=True))
        flags = dict(prior_cash=dict(cash_method="revenue"),
                     payroll_cash=dict(cash_method="payroll"),
                     inherited_cash=dict(cash_method="inherited"),
                     no_switching=dict(switching=False), no_entry=dict(entry=False),
                     no_recovery=dict(switching=False, entry=False),
                     revenue_network=dict(cash_method="revenue", switching=False, entry=False),
                     revenue_switching=dict(cash_method="revenue", entry=False),
                     revenue_quarter_buffer=dict(cash_method="revenue", buffer_months=3),
                     revenue_entry=dict(cash_method="revenue", switching=False),
                     raw_prices=dict(pricing="raw"), slack_only=dict(pricing="slack_only"),
                     inventory_only=dict(pricing="inventory_only"), orthogonal=dict(pricing="orthogonal"),
                     common_capital=dict(separate_assets=False), no_mortgage=dict(mortgage=False),
                     inherited_context=dict(cash_method="revenue", switching=False, entry=False,
                                            pricing="raw", separate_assets=False, mortgage=False))
        self.assertEqual(set(cases), {*flags, "transition", "formation", "formation_same_parameters",
                                     "common_prior"})
        for name, choices in flags.items():
            with self.subTest(name=name):
                self.assertEqual(cases[name], replace(full, policy=replace(new.policy, **choices)))

    def test_study_windows_use_matched_draws_and_count_distinct_complete_paths(self):
        self.assertEqual(replay.TRAINING_WORLDS, range(132001, 132129))
        self.assertEqual(replay.DEVELOPMENT_WORLDS, range(133001, 133129))
        self.assertEqual(set(replay.TRAINING_CASES),
                         {"transition", "formation", "formation_same_parameters", "prior_cash", "raw_prices"})
        target = measures(self.formation.run(self.tape[:67])["F"].rows, detail=False)
        replay.tapes.cache_clear()
        self.addCleanup(replay.tapes.cache_clear)
        with patch.object(replay, "TRAINING_WORLDS", (132001,)), \
                patch.object(replay, "DEVELOPMENT_WORLDS", (133001, 133002)), \
                patch.object(replay, "innovations", side_effect=lambda w, n, **kw: self.tape[:n]) as draws:
            windows, _, archive = replay.replay(("downturn", "formation", self.formation, target, self.actual))
            replay.replay(("downturn", "formation_same_parameters", self.formation, target, self.actual))
        self.assertEqual([c.args for c in draws.call_args_list], [(132001, 67), (133001, 90), (133002, 90)])
        self.assertEqual([c.kwargs for c in draws.call_args_list],
                         [dict(study=1, law="downturn"), dict(study=2, law="downturn"),
                          dict(study=2, law="downturn")])
        self.assertEqual(set(windows), {"training", "development"})
        self.assertEqual({(r["window"], r["world"]) for r in archive},
                         {("training", 132001), ("development", 133001), ("development", 133002)})
        self.assertEqual(windows["development"]["distinct_gdp_paths"], {"F": 1, "B": 1, "K": 1})

    def test_incomplete_arm_suppresses_its_aggregates_and_preserves_failure(self):
        runs = self.formation_runs
        partial = replace(runs["B"], rows=runs["B"].rows[:3], states=runs["B"].states[:3],
                          failure="quarter 3: synthetic")
        tapes = {133001: self.tape, 133002: self.tape}
        with patch.object(replay.Case, "run", side_effect=[runs, dict(runs, B=partial, K=partial)]), \
                patch.object(replay.diagnostics, "extra", return_value={"world_probe": 9}):
            report, records, log = replay.evaluate(self.transition, tapes, self.actual)
        self.assertEqual(report["standalone_complete_arms"], ["F"])
        self.assertEqual(report["pair_worlds"]["B_minus_K"], 1)
        self.assertIsNone(report["B_minus_K"])
        self.assertEqual(records["F"][133001]["world_probe"], 9)
        self.assertEqual(report["dated_errors"]["F"]["Y"]["rmse"], 0.)
        self.assertEqual(replay.previous.contrast(records, records, 2)["F"]["world_probe"]["mean"], 0)
        self.assertIsNone(replay.previous.contrast(records, records, 2)["K"])
        failure = next(row for row in log if "failures" in row)
        self.assertEqual(failure["partial_paths"]["B"]["completed_quarters"], 2)
        with patch.object(replay.Case, "run", return_value=dict(runs, B=partial)):
            with self.assertRaisesRegex(ArithmeticError, "fixed-base label changed outcomes"):
                replay.evaluate(self.transition, {133001: self.tape}, self.actual)


class InputTests(TestCase):
    def test_frozen_hash_and_selected_eligibility_guard(self):
        def save(path, basis, label, selection):
            raw = json.dumps(dict(basis, fits={law: {label: selection} for law in replay.LAWS}))
            path.write_text(raw)
            return sha256(raw.encode()).hexdigest()

        with TemporaryDirectory() as temp:
            prior = Path(temp) / "formation.json"
            current = Path(temp) / "transition.json"
            basis = {"draws": asdict(replay.fit.DRAWS), "transition": {"source": "abc"},
                     "response": {"slope": .4}}
            prior_basis = {"draws": asdict(replay.formation_fit.DRAWS), "response": basis["response"]}
            selection = dict(parameters={"drift": 0.}, exposure=.4, selected_passes_search=True,
                             selected_passes_recheck=False, diagnostic_only=True, admissible=0)
            frozen_hash = save(prior, prior_basis, "formation", selection)
            current_hash = save(current, basis, "transition", selection)
            with patch.object(replay, "FORMATION_CALIBRATION", prior), \
                    patch.object(replay, "FORMATION_SHA256", frozen_hash):
                choices, checksum, baseline = replay.calibration_choices(current, basis)
                self.assertEqual((checksum, baseline), (current_hash, frozen_hash))
                self.assertEqual(choices["uniform"]["transition"], selection)
                with self.assertRaisesRegex(ValueError, "changed transition calibration data"):
                    replay.calibration_choices(current, dict(basis, transition={"source": "def"}))
                save(current, basis, "transition", dict(selection, diagnostic_only=False))
                with self.assertRaisesRegex(ValueError, "inconsistent transition selection label"):
                    replay.calibration_choices(current, basis)
                save(prior, prior_basis, "formation", dict(selection, parameters={"drift": .01}))
                with self.assertRaisesRegex(ValueError, "changed frozen formation calibration hash"):
                    replay.calibration_choices(current, basis)

    def test_private_exclusive_archive_at_command_entrypoint(self):
        names = ("labour", "external", "network", "wds", "cpi", "adaptive", "shares", "renewal",
                 "continuity", "formation", "transition")

        def emit(archive, **kwargs):
            self.assertEqual({k: kwargs[k] for k in names}, {k: Path(k) for k in names})
            self.assertEqual(kwargs["jobs"], 6)
            archive.write('{"world": 133001}\n')
            return {"worlds": 1}

        args = ["transition", *names, "--jobs", "6"]
        with TemporaryDirectory() as temp:
            path = Path(temp) / "archive.jsonl"
            output = StringIO()
            with patch("sys.argv", [*args, str(path)]), patch.object(__main__, "run", emit):
                with redirect_stdout(output):
                    __main__.main()
                    with self.assertRaises(FileExistsError):
                        __main__.main()
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(path.read_text(), '{"world": 133001}\n')
            self.assertEqual(json.loads(output.getvalue()), {"worlds": 1})
        with patch("sys.argv", [*args, "archive.jsonl"]), patch.object(__main__, "run") as run:
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                __main__.main()
        run.assert_not_called()
