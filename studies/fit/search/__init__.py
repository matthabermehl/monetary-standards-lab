"""Deterministic simulated-moment calibration using training worlds only."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from math import isclose, isfinite, sqrt

import numpy as np


@dataclass(frozen=True)
class Moment:
    name: str
    domain: str
    unit: str
    observed: float | None
    tolerance: float
    max_mcse: float
    mandatory: bool = True


@dataclass(frozen=True)
class Parameter:
    name: str
    lower: float
    upper: float


@dataclass(frozen=True)
class Structure:
    name: str
    parameters: tuple[Parameter, ...]


@dataclass(frozen=True)
class Draws:
    search: tuple[int, ...]
    replay: tuple[int, ...]


@dataclass(frozen=True)
class SearchConfig:
    starts: int = 3
    search_steps: tuple[float, ...] = (0.25, 0.125, 0.0625, 0.03125, 0.015625)
    profile_steps: tuple[float, ...] = (0.25, 0.125, 0.0625, 0.03125)
    profile_grid: tuple[float, ...] = (0, 0.25, 0.5, 0.75, 1)
    jacobian_steps: tuple[float, ...] = (0.04, 0.02, 0.01)
    minimum_singular_value: float = 0.05
    maximum_profile_width: float = 0.25
    jacobian_mcse_multiplier: float = 2.0


@dataclass(frozen=True)
class MomentScore:
    status: str
    simulated: float | None
    residual: float | None
    mcse: float | None
    missing_worlds: tuple[int, ...]
    passes: bool | None


@dataclass(frozen=True)
class BatchScore:
    by_moment: dict[str, MomentScore]
    domain_losses: dict[str, float | None]
    domain_equal: float | None
    alternate: float | None
    admissible: bool


@dataclass(frozen=True)
class SearchOrigin:
    phase: str
    weighting: str
    start: int
    is_start: bool
    fixed_parameter: str | None = None
    fixed_value: float | None = None


@dataclass(frozen=True)
class Candidate:
    structure: str
    parameters: dict[str, float]
    search: BatchScore
    replay: BatchScore | None
    origins: tuple[SearchOrigin, ...]


@dataclass(frozen=True)
class ProfilePoint:
    value: float
    parameters: dict[str, float]
    search_loss: float | None
    replay_loss: float | None
    permissible: bool


@dataclass(frozen=True)
class Profile:
    parameter: str
    points: tuple[ProfilePoint, ...]


@dataclass(frozen=True)
class JacobianCheck:
    step: float
    singular_values: tuple[float, ...]
    derivative_mcse_norm: float | None
    rank_threshold: float | None
    rank: int | None


@dataclass(frozen=True)
class Diagnostics:
    structure: str
    weighting: str
    profile_anchor: dict[str, float]
    profiles: tuple[Profile, ...]
    jacobian_anchor: dict[str, float]
    jacobian_anchor_kind: str
    jacobian: tuple[JacobianCheck, ...]


@dataclass(frozen=True)
class Budget:
    structure: str
    search_slots: int
    profile_slots: int
    search_panels: int
    profile_panels: int
    replay_panels: int
    jacobian_panels: int


@dataclass(frozen=True)
class Report:
    structures: tuple[Structure, ...]
    moments: tuple[Moment, ...]
    draws: Draws
    config: SearchConfig
    alternate_domain_weights: dict[str, float]
    candidates: tuple[Candidate, ...]
    diagnostics: tuple[Diagnostics, ...]
    budgets: tuple[Budget, ...]
    unobserved_domains: tuple[str, ...]
    status: str
    identification_limits: tuple[str, ...]

    @property
    def retained(self) -> tuple[Candidate, ...]:
        return tuple(candidate for candidate in self.candidates
                     if candidate.replay is not None and candidate.replay.admissible)


Runner = Callable[[str, Mapping[str, float], int], Mapping[str, float | None]]
WEIGHTINGS = ("domain_equal", "alternate")
PROFILE_FLAT_TOLERANCE = 1e-12
Point = tuple[float, ...]


def _distinct(names, role):
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError(f"{role} names must be nonempty")
    if len(set(names)) != len(names):
        raise ValueError(f"{role} names must be unique")


def _validate(structures, moments, draws, weights, cfg):
    if not structures or not moments:
        raise ValueError("supply at least one structure and moment")
    _distinct([row.name for row in structures], "structure")
    _distinct([row.name for row in moments], "moment")
    for structure in structures:
        _distinct([row.name for row in structure.parameters], "parameter")
        if any(not isfinite(row.upper - row.lower) or row.upper <= row.lower
               for row in structure.parameters):
            raise ValueError("parameter bounds must be finite and increasing")
    for row in moments:
        if not row.domain.strip() or not row.unit.strip():
            raise ValueError("moment domains and units must be nonempty")
        if row.observed is not None and not isfinite(row.observed):
            raise ValueError("observations must be finite or explicitly unavailable")
        if not isfinite(row.tolerance) or row.tolerance <= 0 or not isfinite(row.max_mcse) or row.max_mcse < 0:
            raise ValueError("supply positive residual tolerances and nonnegative MC error limits")
    if set(weights) != {row.domain for row in moments} or any(
        not isfinite(weight) or weight <= 0 for weight in weights.values()
    ):
        raise ValueError("supply a positive alternate weight for each declared domain")
    for worlds in (draws.search, draws.replay):
        if len(worlds) < 2 or len(set(worlds)) != len(worlds) or any(
            type(world) is not int or world < 0 for world in worlds
        ):
            raise ValueError("each batch requires at least two unique nonnegative world IDs")
    if set(draws.search) & set(draws.replay):
        raise ValueError("search and replay worlds must be disjoint")
    if type(cfg.starts) is not int or cfg.starts < 3:
        raise ValueError("use at least three dispersed starts")
    for steps in (cfg.search_steps, cfg.profile_steps, cfg.jacobian_steps):
        if not steps or any(not 0 < step <= 0.5 for step in steps) or any(
            first <= second for first, second in zip(steps, steps[1:])
        ):
            raise ValueError("steps must be strictly decreasing fractions between zero and one half")
    if len(cfg.jacobian_steps) < 2:
        raise ValueError("use at least two Jacobian step sizes")
    grid = cfg.profile_grid
    if len(grid) < 3 or grid[0] != 0 or grid[-1] != 1 or any(
        not first < second for first, second in zip(grid, grid[1:])
    ):
        raise ValueError("profile grid must strictly increase from zero to one with an interior point")
    if (not 0 < cfg.maximum_profile_width < 1
        or not isfinite(cfg.minimum_singular_value) or cfg.minimum_singular_value <= 0
        or not isfinite(cfg.jacobian_mcse_multiplier) or cfg.jacobian_mcse_multiplier < 0):
        raise ValueError("invalid identification thresholds")


def _physical(structure: Structure, point: Point) -> dict[str, float]:
    return {row.name: row.upper if value == 1 else row.lower + value * (row.upper - row.lower)
            for row, value in zip(structure.parameters, point)}


def _loss_value(score, weighting):
    value = getattr(score, weighting)
    return float("inf") if value is None else value


def _dispersed(dimension, count):
    # Centre and stratified, deterministically permuted starts away from the centre.
    permutation = np.random.default_rng(0)
    strata = (np.arange(count - 1) + 0.25) / (count - 1)
    columns = [permutation.permutation(strata) for _ in range(dimension)]
    return ((0.5,) * dimension, *(tuple(float(column[i]) for column in columns)
                                  for i in range(count - 1)))


def _poll(start, steps, active, axis_slots, score):
    """Coordinate search with a fixed proposal budget and strict descent."""
    point, value = start, score(start, True)
    if not active:
        return
    for step in steps:
        for slot in range(axis_slots):
            axis = active[slot % len(active)]
            options = []
            for direction in (-1, 1):
                moved = min(1.0, max(0.0, point[axis] + direction * step))
                neighbour = point[:axis] + (moved,) + point[axis + 1:]
                options.append((score(neighbour, False), neighbour))
            best_value, best_point = min(options)
            if best_value < value:
                point, value = best_point, best_value


class _Panels:
    def __init__(self, structure, moments, runner, weights):
        self.structure = structure
        self.moments = moments
        self.observed = tuple(row for row in moments if row.observed is not None)
        self.required = tuple(row for row in moments if row.mandatory)
        self.runner = runner
        self.weights = weights
        self.domains = dict.fromkeys(row.domain for row in moments)
        self.calls = dict.fromkeys(("search", "profile", "replay", "jacobian"), 0)

    def sample(self, point, worlds, phase):
        if not self.observed:
            return np.empty((len(worlds), 0))
        self.calls[phase] += 1
        parameters = _physical(self.structure, point)
        samples = []
        for world in worlds:
            row = self.runner(self.structure.name, parameters.copy(), world)
            samples.append([row.get(moment.name) for moment in self.observed])
        return np.array(samples, dtype=float)

    def score(self, point, worlds, phase):
        panels = self.sample(point, worlds, phase)
        scores = {row.name: MomentScore("unobserved", None, None, None, (),
                                       False if row.mandatory else None)
                  for row in self.moments if row.observed is None}
        domains = {domain: [] for domain in self.domains}
        complete = bool(self.observed)
        for moment, samples in zip(self.observed, panels.T):
            missing = tuple(world for world, sample in zip(worlds, samples) if not isfinite(sample))
            if missing:
                complete = False
                scores[moment.name] = MomentScore("simulation_unavailable", None, None, None, missing, False)
                continue
            deviations = samples - samples[0]
            simulated = float(samples[0] + deviations.mean())
            residual = simulated - moment.observed
            mcse = float(deviations.std(ddof=1)) / sqrt(len(worlds))
            squared_error = (residual / moment.tolerance) ** 2
            domains[moment.domain].append(squared_error)
            passes = abs(residual) <= moment.tolerance and mcse <= moment.max_mcse
            scores[moment.name] = MomentScore("available", simulated, residual, mcse, (), passes)
        invalid = {row.domain for row in self.observed if scores[row.name].missing_worlds}
        losses = {domain: sum(values) / len(values) if values and domain not in invalid else None
                  for domain, values in domains.items()}
        covered = {domain: value for domain, value in losses.items() if value is not None}
        objective, alternate = None, None
        if complete:
            objective = sum(covered.values()) / len(covered)
            total = sum(self.weights[domain] for domain in covered)
            alternate = sum(value * (self.weights[domain] / total) for domain, value in covered.items())
        admissible = complete and bool(self.required) and all(scores[row.name].passes for row in self.required)
        return BatchScore(scores, losses, objective, alternate, admissible)


def _jacobians(panels, point, draws, cfg):
    dimension = len(point)
    if not dimension:
        return ()
    tolerances = np.array([row.tolerance for row in panels.observed])
    samples = {}

    def sample(vector):
        if vector not in samples:
            samples[vector] = panels.sample(vector, draws, "jacobian")
        return samples[vector]

    checks = []
    for step in cfg.jacobian_steps:
        derivatives = []
        for axis, value in enumerate(point):
            low, high = max(0.0, value - step), min(1.0, value + step)
            before = point[:axis] + (low,) + point[axis + 1:]
            after = point[:axis] + (high,) + point[axis + 1:]
            derivatives.append((sample(after) - sample(before)) / (high - low) / tolerances)
        paired = np.stack(derivatives, axis=-1)
        if not np.isfinite(paired).all():
            checks.append(JacobianCheck(step, (), None, None, None))
            continue
        matrix = paired.mean(axis=0)
        errors = paired.std(axis=0, ddof=1) / sqrt(len(draws))
        noise = float(np.linalg.norm(errors))
        threshold = max(cfg.minimum_singular_value, cfg.jacobian_mcse_multiplier * noise)
        values = tuple(float(v) for v in np.linalg.svd(matrix, compute_uv=False))
        checks.append(JacobianCheck(step, values, noise, threshold, sum(v >= threshold for v in values)))
    return tuple(checks)


class _Search:
    def __init__(self, panels, draws, cfg, axis_slots):
        self.panels = panels
        self.draws = draws
        self.cfg = cfg
        self.axis_slots = axis_slots
        self.structure = panels.structure
        self.dimension = len(self.structure.parameters)
        self.starts = _dispersed(self.dimension, cfg.starts)
        self.search = {}
        self.replay = {}
        self.origins = {}

    def follow(self, origin, start, steps, axes, slots):
        def score(point, is_start):
            if point not in self.search:
                self.search[point] = self.panels.score(point, self.draws.search, origin.phase)
                self.origins[point] = {}
            self.origins[point][replace(origin, is_start=is_start)] = None
            return _loss_value(self.search[point], origin.weighting)

        _poll(start, steps, axes, slots, score)

    def explore(self):
        for weight in WEIGHTINGS:
            for index, start in enumerate(self.starts):
                origin = SearchOrigin("search", weight, index, True)
                self.follow(origin, start, self.cfg.search_steps, tuple(range(self.dimension)), self.axis_slots)
        # Choose both anchors before any profile has added a proposal.
        anchors = {weight: min(self.search, key=lambda point: _loss_value(self.search[point], weight))
                   for weight in WEIGHTINGS}
        return {weight: (anchor, self._profiles(weight, anchor)) for weight, anchor in anchors.items()}

    def _profiles(self, weight, anchor):
        profiles = []
        for axis, parameter in enumerate(self.structure.parameters):
            grid = sorted(set(self.cfg.profile_grid) | {anchor[axis]})
            active = tuple(index for index in range(self.dimension) if index != axis)
            fixed_values = []
            for value in grid:
                centre = anchor[:axis] + (value,) + anchor[axis + 1:]
                fixed = _physical(self.structure, centre)[parameter.name]
                origin = SearchOrigin("profile", weight, 0, True, parameter.name, fixed)
                self.follow(origin, centre, self.cfg.profile_steps, active, self.axis_slots - 1)
                other = self.starts[1][:axis] + (value,) + self.starts[1][axis + 1:]
                self.follow(replace(origin, start=1), other, self.cfg.profile_steps, active, self.axis_slots - 1)
                fixed_values.append(fixed)
            profiles.append((parameter.name, tuple(dict.fromkeys(fixed_values))))
        return profiles

    def recheck(self):
        for point, score in self.search.items():
            if score.domain_equal is not None:
                self.replay[point] = self.panels.score(point, self.draws.replay, "replay")

    def diagnostics(self, designs):
        admissible = {point for point, score in self.replay.items() if score.admissible}
        by_coordinate = {parameter.name: {} for parameter in self.structure.parameters}
        for point in self.search:
            for name, value in _physical(self.structure, point).items():
                by_coordinate[name].setdefault(value, []).append(point)
        jacobians = {}
        for weight, (anchor, design) in designs.items():
            profiles = []
            for parameter, values in design:
                results = []
                for value in values:
                    candidates = by_coordinate[parameter][value]
                    point = min(candidates, key=lambda point: (_loss_value(self.search[point], weight), point))
                    replay = self.replay.get(point)
                    results.append(ProfilePoint(
                        value, _physical(self.structure, point), getattr(self.search[point], weight),
                        None if replay is None else getattr(replay, weight),
                        any(candidate in admissible for candidate in candidates),
                    ))
                profiles.append(Profile(parameter, tuple(results)))
            # Choose by initial loss; the fresh batch only controls admissibility.
            representative = min(admissible,
                                 key=lambda point: (_loss_value(self.search[point], weight), point),
                                 default=anchor)
            anchor_kind = "replay_admissible" if admissible else "search_loss"
            if representative not in jacobians:
                jacobians[representative] = _jacobians(self.panels, representative, self.draws.search, self.cfg)
            yield Diagnostics(self.structure.name, weight, _physical(self.structure, anchor), tuple(profiles),
                              _physical(self.structure, representative), anchor_kind, jacobians[representative])

    def budget(self):
        maximum_profile_slots = 4 * self.axis_slots * (len(self.cfg.profile_grid) + 1) * (
            1 + 2 * max(0, self.axis_slots - 1) * len(self.cfg.profile_steps)
        )
        return Budget(self.structure.name,
                      2 * self.cfg.starts * (1 + 2 * self.axis_slots * len(self.cfg.search_steps)),
                      maximum_profile_slots, **{phase + "_panels": count
                                                for phase, count in self.panels.calls.items()})

    def candidates(self):
        for point, score in self.search.items():
            yield Candidate(self.structure.name, _physical(self.structure, point), score,
                            self.replay.get(point), tuple(self.origins[point]))


def _flat_profile_batches(profile):
    batches = []
    for batch in ("search", "replay"):
        losses = [loss for point in profile.points
                  if (loss := getattr(point, batch + "_loss")) is not None and isfinite(loss)]
        if len(losses) >= 2 and isclose(min(losses), max(losses),
                                       rel_tol=PROFILE_FLAT_TOLERANCE, abs_tol=PROFILE_FLAT_TOLERANCE):
            batches.append(batch)
    return batches


def _identification(searches, diagnostics, absent, cfg):
    feasible = tuple(search for search in searches if any(score.admissible for score in search.replay.values()))
    if not feasible:
        return "no_admissible_fit", ()
    limits = []
    if len(feasible) > 1:
        limits.append("multiple admissible structures")
    if absent:
        limits.append("unobserved domains: " + ", ".join(absent))
    for search in feasible:
        retained = [point for point, score in search.replay.items() if score.admissible]
        for axis, parameter in enumerate(search.structure.parameters):
            span = max(point[axis] for point in retained) - min(point[axis] for point in retained)
            if span > cfg.maximum_profile_width:
                limits.append(f"{search.structure.name}: admissible {parameter.name} span {span:.6g}")
        for check in diagnostics:
            if check.structure != search.structure.name:
                continue
            if any(row.rank != search.dimension for row in check.jacobian):
                limits.append(f"{check.structure}: weak or unavailable Jacobian for {check.weighting}")
            for profile in check.profiles:
                if batches := _flat_profile_batches(profile):
                    limits.append(f"{check.structure}: flat {profile.parameter} profile for {check.weighting}"
                                  f" on {' and '.join(batches)}")
    return ("underidentified" if limits else "identified_in_search"), tuple(limits)


def calibrate(
    structures: Sequence[Structure],
    moments: Sequence[Moment],
    runner: Runner,
    draws: Draws,
    *,
    alternate_domain_weights: Mapping[str, float],
    config: SearchConfig = SearchConfig(),
) -> Report:
    """Archive every proposal, recheck comparable candidates, and report identification limits."""
    structures, moments = tuple(structures), tuple(moments)
    weights = dict(alternate_domain_weights)
    _validate(structures, moments, draws, weights, config)
    axis_slots = max(len(structure.parameters) for structure in structures)
    searches = tuple(_Search(_Panels(structure, moments, runner, weights), draws, config, axis_slots)
                     for structure in structures)
    # No fresh draw can influence the proposal set, including nuisance refits.
    designs = tuple(search.explore() for search in searches)
    for search in searches:
        search.recheck()
    diagnostics = tuple(row for search, design in zip(searches, designs) for row in search.diagnostics(design))
    observed = {row.domain for row in moments if row.observed is not None}
    absent = tuple(sorted(set(weights) - observed))
    status, limits = _identification(searches, diagnostics, absent, config)
    return Report(structures, moments, draws, config, weights,
                  tuple(row for search in searches for row in search.candidates()),
                  diagnostics, tuple(search.budget() for search in searches), absent, status, limits)
