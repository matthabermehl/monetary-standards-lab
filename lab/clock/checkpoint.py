"""Publish a local POSIX checkpoint only after the quarter closes."""
from dataclasses import asdict
from fcntl import LOCK_EX, flock
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

from lab.draws import ADDRESS_VERSION, CHANNELS

from lab.state import Period

from . import InjectedCrash, require


ROOT = Path(__file__).resolve().parents[2]
FORMAT_VERSION = 1


def encode(value):
    return (json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def digest(contents):
    return hashlib.sha256(contents).hexdigest()


def git(*args):
    return subprocess.run(("git", "-C", str(ROOT), *args), capture_output=True, text=True, check=False)


def configuration(plan, input_contents):
    revision = git("rev-parse", "HEAD")
    patch = git("diff", "--binary", "HEAD", "--", "lab")
    dependencies = ROOT / "lab/draws/requirements.txt"
    source = {
        path.relative_to(ROOT).as_posix(): digest(path.read_bytes())
        for package in ("clock", "state", "ledger", "draws")
        for path in sorted((ROOT / "lab" / package).glob("*.py"))
    }
    lock = dependencies.read_bytes()
    return {
        "address_version": ADDRESS_VERSION,
        "channels": dict(CHANNELS),
        "input": {"file": "input.json", "sha256": digest(input_contents)},
        "dependencies": {"requirements_sha256": digest(lock), "numpy": version("numpy")},
        "input_role": "public_synthetic",
        "numeric_mode": "integer settlement ticks; Philox uniforms recorded as binary64 hex",
        "planned": {"study": plan.study, "world": plan.world, "branch": plan.branch,
                    "quarters": len(plan.quarters)},
        "source": {"revision": revision.stdout.strip() if revision.returncode == 0 else None,
                   "lab_patch_sha256": digest(patch.stdout.encode()) if patch.returncode == 0 else None,
                   "files": source},
        "environment": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                        "platform": platform.system(), "machine": platform.machine()},
        "units": [asdict(unit) for unit in plan.units],
    }


def trace_bytes(clock):
    plan = clock.plan
    return encode({"study": plan.study, "world": plan.world, "branch": plan.branch,
                   "quarters": [asdict(row) for row in clock.trace]})


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_new(path, contents, *, torn=False):
    with path.open("xb") as output:
        output.write(contents[:len(contents) // 2] if torn else contents)
        output.flush()
        os.fsync(output.fileno())
        if torn:
            raise InjectedCrash("stopped during checkpoint trace write")


class Checkpoints:
    def __init__(self, folder, plan):
        self.folder = Path(folder)
        self._plan = plan
        self._input = encode(asdict(plan))
        self.configuration = configuration(plan, self._input)
        self._latest = None

    def start(self, clock):
        self._check_plan(clock)
        require(clock.next_quarter == 0, "new run must begin at quarter zero")
        self.folder.mkdir()
        write_new(self.folder / "input.json", self._input)
        sync_directory(self.folder)
        sync_directory(self.folder.parent)
        self.publish(clock)

    def publish(self, clock, *, crash_stage=None):
        self._check_plan(clock)
        next_quarter = clock.next_quarter
        expected = 0 if self._latest is None else self._latest["next_quarter"] + 1
        require(next_quarter == expected, "duplicate or out-of-order checkpoint commit")
        with (self.folder / ".writer.lock").open("a+b") as writer:
            flock(writer, LOCK_EX)
            pointer = self.folder / "manifest.json"
            current = pointer.read_bytes() if pointer.exists() else None
            expected_pointer = None if self._latest is None else encode(self._latest)
            require(current == expected_pointer, "checkpoint already advanced by another writer")
            self._publish(clock, pointer, crash_stage)

    def _publish(self, clock, pointer, crash_stage):
        next_quarter = clock.next_quarter
        generation = Path(tempfile.mkdtemp(prefix=f"close-{next_quarter:04d}-", dir=self.folder))
        contents = trace_bytes(clock)
        path = generation / "trace.json"
        write_new(path, contents, torn=crash_stage == "during-trace")
        if crash_stage == "after-trace":
            raise InjectedCrash("stopped after writing the checkpoint trace")
        manifest = {
            "format_version": FORMAT_VERSION,
            "configuration": self.configuration,
            "checkpoint": {"file": path.relative_to(self.folder).as_posix(), "sha256": digest(contents)},
            "previous": None if self._latest is None else self._latest["checkpoint"],
            "next_quarter": next_quarter,
        }
        write_new(generation / "generation.json", encode(manifest))
        staged = generation / "manifest.next"
        write_new(staged, encode(manifest))
        sync_directory(generation)
        sync_directory(self.folder)
        if crash_stage == "before-pointer":
            raise InjectedCrash("stopped before replacing the checkpoint pointer")
        os.replace(staged, pointer)
        sync_directory(self.folder)
        if crash_stage == "after-pointer":
            raise InjectedCrash("stopped after publishing the checkpoint pointer")
        self._latest = manifest

    def restore(self, clock):
        self._check_plan(clock)
        require(clock.next_quarter == 0, "recovery requires a fresh clock")
        manifest_path = self.folder / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        require(manifest["format_version"] == FORMAT_VERSION, "unknown manifest format")
        require(manifest["configuration"] == self.configuration, "run configuration or environment differs")
        require((self.folder / "input.json").read_bytes() == self._input, "run input checksum mismatch")
        next_quarter = manifest["next_quarter"]
        require(type(next_quarter) is int and 0 <= next_quarter <= len(clock.plan.quarters),
                "invalid checkpoint quarter")
        relative = Path(manifest["checkpoint"]["file"])
        require(not relative.is_absolute() and len(relative.parts) == 2
                and relative.parts[0].startswith(f"close-{next_quarter:04d}-")
                and relative.name == "trace.json", "invalid checkpoint path")
        contents = (self.folder / relative).read_bytes()
        require(manifest["checkpoint"]["sha256"] == digest(contents), "checkpoint checksum mismatch")
        for quarter in range(next_quarter):
            clock.run_quarter(Period(quarter))
        require(trace_bytes(clock) == contents, "checkpoint replay differs from committed trace")
        self._latest = manifest

    def _check_plan(self, clock):
        require(clock.plan == self._plan, "clock plan differs from checkpoint configuration")
