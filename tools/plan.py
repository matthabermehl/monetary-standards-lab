"""Offline task graph and review register. Does not launch or approve experiments."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, f"duplicate JSON key {key}")
            obj[key] = value
        return obj
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def safe(path):
    p = Path(path)
    return (bool(p.parts) and not p.is_absolute() and ".." not in p.parts
            and (ROOT / p).resolve().is_relative_to(ROOT))


def index(work):
    tasks = {}
    areas = set()
    for t in work["tasks"]:
        for key in ("id", "title", "area", "test", "deliver", "accept", "reject", "review"):
            require(isinstance(t[key], str) and t[key].strip(), f"missing {key}")
        i = t["id"]
        require(re.fullmatch("[A-Z][0-9]{2}", i) and i not in tasks, f"invalid/duplicate {i}")
        require(isinstance(t["requires"], list) and len(set(t["requires"])) == len(t["requires"]),
                f"{i} invalid dependencies")
        require(isinstance(t["read"], list) and t["read"], f"{i} missing input")
        for source in t["read"]:
            require(safe(source) and (ROOT / source).is_file(), f"{i} missing or unsafe {source}")
        area = Path(t["area"])
        require(safe(area) and area.parts[0] in {"protocol", "studies", "evidence", "benchmarks",
                "lab", "release"} and len(area.parts) >= 2, f"{i} unsafe area")
        require(all(area != a and area not in a.parents and a not in area.parents for a in areas),
                f"{i} write area overlaps")
        areas.add(area)
        require(t["test"] == f"checks/test_{i}.py" and safe(t["test"]), f"{i} test path")
        tasks[i] = t
    require(tasks, "empty graph")
    for i, t in tasks.items():
        require(set(t["requires"]) <= tasks.keys(), f"{i} unknown prerequisite")
    done = set()
    while len(done) < len(tasks):
        new = ready(tasks, done)
        require(new, "dependency cycle")
        done.update(new)
    return tasks


def ready(tasks, done):
    return [i for i, t in tasks.items() if i not in done and set(t["requires"]) <= done]


def reviewed(tasks, receipts):
    require(isinstance(receipts, dict), "expected an object of receipts")
    for key, receipt in receipts.items():
        require(key in tasks, f"unknown receipt {key}")
        require(set(tasks[key]["requires"]) <= receipts.keys(), f"{key} unreviewed prerequisite")
        for name in ("builder", "reviewer", "evidence", "revision"):
            require(isinstance(receipt.get(name), str) and receipt[name].strip(), f"{key} {name}")
        require(receipt["builder"].strip().casefold() != receipt["reviewer"].strip().casefold(),
                f"{key} self-review")
        require(receipt.get("decision") == "pass", f"{key} not passed")
    return set(receipts)


def study_check(obj):
    f = obj["inference"]
    n = len(obj["standards"]) * len(obj["endpoints"])
    require(n == f["tests"] == 8 and abs(n * f["tail"] - f["family_alpha"]) < 1e-12,
            "error allocation")
    require(set(obj["endpoints"]) == {"S", "A", "V", "I"}, "endpoint drift")
    require(obj["endpoints"]["V"]["statistic"] ==
            "net_of_custody_X / (eligible_households * L_star)", "subtract custody exactly once")
    require(f["require_voluntary_subscription"] is True, "missing voluntary subscription gate")
    require(obj["contracts"]["X"]["expiry"] == obj["horizon"][1] == 60, "horizon drift")
    periods = [obj["calendar"][k] for k in ("train", "development", "stress", "evaluation")]
    require(all(a <= b for a, b in periods) and
            all(p[1] < q[0] for p, q in zip(periods, periods[1:])), "overlapping splits")
    if obj["status"] == "draft":
        require(not obj["registered"] and f["confirmation_worlds"] is None, "premature registration")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["check", "next", "list", "show", "verify"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--receipts", type=Path, default=ROOT / "protocol" / "reviewed.json")
    args = ap.parse_args()
    tasks = index(read(ROOT / "protocol" / "work.json"))
    study_check(read(ROOT / "protocol" / "study.json"))
    done = reviewed(tasks, read(args.receipts))
    if args.action in {"show", "verify"}:
        require(args.id in tasks, "give a valid task ID")
        t = tasks[args.id]
        if args.action == "show":
            print(json.dumps(t, indent=2, ensure_ascii=False))
            print("Acceptance command: python3 -B tools/plan.py verify", args.id)
        else:
            require((ROOT / t["test"]).is_file(), "acceptance test not implemented")
            require((ROOT / t["area"]).is_dir(), "delivery directory not implemented")
            # A separate interpreter runs local project tests only upon explicit verify.
            code = """import sys, unittest
suite = unittest.defaultTestLoader.discover('checks', pattern=sys.argv[1])
if not suite.countTestCases():
    sys.exit("no tests discovered")
result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(0 if result.wasSuccessful() and not result.skipped and not result.expectedFailures else 1)"""
            return subprocess.run([sys.executable, "-B", "-c", code, Path(t["test"]).name],
                                  cwd=ROOT, check=False).returncode
    else:
        require(not args.id, "unexpected ID")
        if args.action == "check":
            print(f"Valid graph. {len(tasks)} tasks, {len(done)} reviewed, {len(ready(tasks, done))} ready.")
        else:
            available = ready(tasks, done)
            for i, t in tasks.items():
                label = "reviewed" if i in done else "ready" if i in available else "waiting"
                if args.action == "list" or label == "ready":
                    print(i, label, t["title"], "->", t["area"])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        sys.exit(f"Invalid plan or incomplete delivery: {exc}")
