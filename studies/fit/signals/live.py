"""Fetch the latest completed Canadian quarter, preserve inputs and record the call."""
import argparse
from datetime import datetime, timezone
from fcntl import LOCK_EX, flock
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

from studies.fit.labour import wds
from studies.fit.rolling.bank import period, quarter_end
from studies.fit.yearahead.issue import parse
from . import acquire, monitor


def completed(today):
    """Use the same Toronto civil-date cutoff as the forecast monitor."""
    current = 4 * today.year + (today.month - 1) // 3
    return period(current if today == quarter_end(period(current)) else current - 1)


def _identity(folder):
    # Only the retrieval clocks and the hash covering those clocks vary on a
    # byte-identical download. Keep all request, response and snapshot hashes.
    manifest = parse((folder / "manifest.json").read_bytes())
    requests = parse((folder / "wds/capture.json").read_bytes())
    clocks = {name: row.pop("retrieved_utc") for name, row in requests.items()}
    manifest.pop("requests_sha256")
    raw = json.dumps([manifest, requests], sort_keys=True).encode()
    return sha256(raw).hexdigest(), clocks


def _inputs(root, stage, issue, prices, replay):
    if replay is None:
        data = acquire.capture(issue, stage, prices=prices)
    else:
        replay = Path(replay)
        wds.outside_repository(replay)
        if parse((replay / "manifest.json").read_bytes())["issue"] != issue:
            raise ValueError("capture differs from requested issue")
        (stage / "wds").mkdir(parents=True)
        for name in ("manifest", "snapshot", "monthly_dates", "wds/capture",
                     "wds/cubes", "wds/metadata", "wds/volumes", "wds/cpi"):
            copyfile(replay / f"{name}.json", stage / f"{name}.json")
        data = acquire.replay(stage, prices=prices)
    if data["issue"] != issue:
        raise ValueError("unexpected issue")
    key, clocks = _identity(stage)
    saved = root / "captures" / key
    if saved.exists():
        if acquire.replay(saved) != data or _identity(saved)[0] != key:
            raise ValueError("stored capture differs from fresh input")
    else:
        saved.parent.mkdir(mode=0o700, exist_ok=True)
        stage.rename(saved)
    return data, dict(capture=str(saved), retrieved_utc=clocks)


def _publication_utc(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        # WDS local time. An unmarked repeated hour denotes its first occurrence.
        stamp = stamp.replace(tzinfo=acquire.TORONTO, fold=0)
    return stamp.astimezone(timezone.utc)


def _source_times(folder):
    # Compare publication versions, never the clock of the downloading machine.
    def rows(name):
        return wds._objects((folder / "wds" / f"{name}.json").read_bytes())

    manifest = parse((folder / "manifest.json").read_bytes())
    stamps = {"accounts release": _publication_utc(manifest["accounts_release"])}
    for cube in rows("cubes"):
        stamps[int(cube["productId"])] = _publication_utc(cube["releaseTime"])
    for name in ("volumes", "cpi"):
        for series in rows(name):
            for point in series["vectorDataPoint"]:
                # A new accounts vintage has its own release coordinate.
                key = (series["productId"], series["coordinate"], point["refPer"])
                stamps[key] = _publication_utc(point["releaseTime"])
    return stamps


def _check_freshness(root, issue, capture):
    now = _source_times(capture)
    for path in sorted((root / "checks").glob("*.json"), reverse=True):
        prior = parse(path.read_bytes())
        if prior["status"] == "failed":
            continue
        previous = root / "captures" / Path(prior["capture"]).name
        if prior["issue"] != issue or previous == capture:
            return
        acquire.replay(previous)
        if _identity(previous)[0] != previous.name:
            raise ValueError("previous source evidence changed")
        before = _source_times(previous)
        for key in before.keys() & now.keys():
            if now[key] < before[key]:
                raise ValueError(f"older source timestamp for {key}, check the publication")
        return


def check(root, *, issue=None, prices=None, replay=None):
    root = Path(root).resolve()
    wds.outside_repository(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / ".lock").open("a") as lock, TemporaryDirectory(dir=root) as tmp:
        flock(lock, LOCK_EX)
        if issue is None:
            issue = completed(acquire._today())
        now = datetime.now(timezone.utc)
        receipt = dict(issue=issue, mode="fetch" if replay is None else "replay",
                       started_at=now.isoformat(), status="checking")

        def publish(*, final=False):
            path = Path(tmp) / "check.json"
            path.write_text(json.dumps(receipt, allow_nan=False, indent=2) + "\n")
            if final:
                # Keep every check's clocks, including repeated downloads.
                checks = root / "checks"
                checks.mkdir(mode=0o700, exist_ok=True)
                (checks / now.strftime("%Y%m%dT%H%M%S%fZ.json")).hardlink_to(path)
            path.replace(root / "latest-check.json")

        publish()
        try:
            data, evidence = _inputs(root, Path(tmp) / "input", issue, prices, replay)
            receipt.update(evidence)
            _check_freshness(root, issue, Path(evidence["capture"]))
            result = monitor.record(data, root / "calls")
            if result.get("duplicate_of", result["path"]) != result["path"]:
                raise ValueError("input matches a superseded call, check the source")
            receipt.update(result)
        except Exception as exc:
            receipt.update(status="failed", error=str(exc))
            raise
        finally:
            publish(final=True)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="private stream directory outside the checkout")
    parser.add_argument("--issue", help="select a historical quarter such as 2019Q3")
    parser.add_argument("--prices", type=Path, help="cross-check the dated CPI archive")
    parser.add_argument("--replay", type=Path, help="use an existing full capture offline")
    args = parser.parse_args()
    try:
        print(json.dumps(check(**vars(args)), allow_nan=False, indent=2))
    except (OSError, ArithmeticError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
