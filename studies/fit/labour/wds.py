"""Capture and verify bounded Statistics Canada Web Data Service requests."""
from contextlib import ExitStack
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from evidence.ingest.metadata import wds_objects


def outside_repository(folder):
    if folder.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise ValueError("choose a cache outside the repository")


def _identity(request, raw):
    url, body = request
    return {
        "url": url,
        "body": body,
        "sha256": sha256(raw).hexdigest(),
    }


def _objects(raw):
    rows = json.loads(raw, parse_float=Decimal)
    return list(wds_objects(rows if isinstance(rows, list) else [rows]))


def capture(folder, requests, read, *, allow_existing=False, receipt=None):
    """Verify all responses before writing the original bytes and their manifest."""
    outside_repository(folder)
    if folder.exists() and (not allow_existing or any(
            (folder / f"{name}.json").exists() for name in (*requests, "capture"))):
        raise ValueError("choose a new capture folder")

    responses = {}
    manifest = {}

    def get(name):
        url, body = requests[name]
        command = ["curl", "--fail", "--silent", "--show-error", "--retry", "2",
                   "--max-time", "45", "--max-filesize", "5000000", url]
        if body is not None:
            command.extend(["--header", "Content-Type: application/json", "--data", json.dumps(body)])
        raw = subprocess.check_output(command)
        responses[name] = raw
        manifest[name] = _identity(requests[name], raw) | {
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        }
        return _objects(raw)

    result = read(get)
    manifest = manifest if receipt is None else receipt(manifest, result)
    # Create exclusively. If writing or closing fails, undo only entries
    # created by this attempt. The manifest is always the last file written.
    with ExitStack() as rollback:
        if not (allow_existing and folder.is_dir()):
            folder.mkdir(mode=0o700, parents=True)
            rollback.callback(folder.rmdir)
        for name, raw in responses.items():
            path = folder / f"{name}.json"
            with path.open("xb") as target:
                rollback.callback(path.unlink, missing_ok=True)
                target.write(raw)
        path = folder / "capture.json"
        with path.open("x") as target:
            rollback.callback(path.unlink, missing_ok=True)
            json.dump(manifest, target, indent=2)
            target.write("\n")
        rollback.pop_all()
    return result


def replay(folder, requests, read, *, request_key=None, require_timezone=False):
    """Check the request and content fingerprint for each parsed response."""
    manifest = json.loads((folder / "capture.json").read_text())
    if request_key is not None:
        manifest = manifest[request_key]

    def get(name):
        raw = (folder / f"{name}.json").read_bytes()
        entry = manifest[name]
        if any(entry.get(key) != value for key, value in _identity(requests[name], raw).items()):
            raise ValueError(f"changed input or request fingerprint for {name}")
        if require_timezone and datetime.fromisoformat(entry["retrieved_utc"]).utcoffset() is None:
            raise ValueError(f"missing retrieval time zone for {name}")
        return _objects(raw)

    return read(get)
