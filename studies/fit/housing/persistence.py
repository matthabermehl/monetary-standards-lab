"""How much depends on extrapolating the fitted efficiency drift past 2013?"""
from dataclasses import replace

from studies.fit.formation.replay import contrast
from studies.fit.renewal import measurement
from . import fit, replay, supplement


def stop_drift(case, measured):
    if len(case.labour) != len(measured) or len(measured) != replay.HORIZON+1:
        raise ValueError("efficiency paths must cover the entire study")
    labour = tuple(row if i <= fit.END else replace(row, growth=measured[i].growth)
                   for i, row in enumerate(case.labour))
    return replace(case, labour=labour)


def scenarios(data, cases):
    full = cases["housing"]
    changed = stop_drift(full, measurement.path(data, full.p, horizon=replay.HORIZON))
    return dict(housing=full, stop_drift=changed)


def run(**kwargs):
    checksum, samples, records = supplement.evaluate(scenarios, **kwargs)
    return dict(
        scope="Additional diagnostic. Remove only fitted efficiency drift after 2013 Q4.",
        calibration_sha256=checksum, worlds=list(replay.DEVELOPMENT_WORLDS),
        samples=samples,
        stop_minus_housing={law: contrast(x["stop_drift"], x["housing"], len(replay.DEVELOPMENT_WORLDS))
                            for law, x in records.items()},
    )


if __name__ == "__main__":
    supplement.main(__doc__, run)
