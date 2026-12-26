"""Run or resume the public B04 replay fixture."""
import argparse
import sys

from lab.state import Period

from . import Clock, InjectedCrash
from .checkpoint import Checkpoints
from .fixture import example


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--crash-quarter", type=int, choices=(0, 1))
    parser.add_argument("--crash-stage", default="after-allocation",
                        choices=("after-allocation", "after-posting", "during-trace", "after-trace",
                                 "before-pointer", "after-pointer"))
    options = parser.parse_args()
    plan = example()
    try:
        clock = Clock(plan)
        checkpoints = Checkpoints(options.run_directory, plan)
        if options.resume:
            checkpoints.restore(clock)
        else:
            checkpoints.start(clock)
        for quarter in range(clock.next_quarter, len(plan.quarters)):
            crash_stage = options.crash_stage if quarter == options.crash_quarter else None
            clock.run_quarter(Period(quarter), crash_stage=crash_stage)
            checkpoints.publish(clock, crash_stage=crash_stage)
    except InjectedCrash as failure:
        print(failure, file=sys.stderr)
        return 75
    except (OSError, ValueError, KeyError, TypeError) as failure:
        print(f"B04 run failed: {failure}", file=sys.stderr)
        return 1
    print(f"Closed {clock.next_quarter} quarters.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
