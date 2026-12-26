"""Run the frozen BeforeIT benchmarks with an already prepared Julia depot."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import time
import tomllib

HERE = Path(__file__).resolve().parent
AUSTRIA_CHECKS = 54
REVISION = "f1fea1d4e6ab02f9240074895557207392f2a470"
INPUTS = {
    "data/austria/parameters/2010Q1.jld2": "137b9b6c9968b902704026751390cbb93666768bf5b8a92dcb8782e465c257a2",
    "data/austria/initial_conditions/2010Q1.jld2": "b47bdcb8cd36e2b57869f25a85bc6ab730feeccb3cd8dac236bf6807545fd087",
    "data/italy/parameters/2010Q1.jld2": "e687fe848061f0c1847faadb723a0f370e45f7a555eba95e11b85dc58af93113",
    "data/italy/initial_conditions/2010Q1.jld2": "45660c8d3fcc2443cd510dbfcbc395b7f5a0607b4f5e1b75d5b35f820dd911f9",

    "test/deterministic/make_model_deterministic.jl": "706667c03b26c9d2f4e7920d32c369f05dd2fbb2dbc736171e96388b09fa26f3",
    "test/deterministic/deterministic_ouput_t1_t5.jl": "95445ebf46c8fb3a00eb9f7d0c7ca18968921bfa1b434ae1f0dbf22f18de445d",
    "test/matlab_code/output_t1.mat": "49c3ab8ace62338423f427c1e45190a4eb0d79900b70bbc091d134106bacf668",
    "test/matlab_code/output_t5.mat": "c36be3b3b47973c3ef1a46b79d9d11c2392b6ffc1ac462457908a126ae49388c",
}
EXPENDITURE = ("household_consumption", "government_consumption", "capitalformation", "exports")
COLUMNS = (
    "quarter",
    *(f"{basis}_{field}" for basis in ("nominal", "real")
      for field in ("gdp", *EXPENDITURE, "imports")),
    "nominal_gva", "compensation_employees", "operating_surplus", "taxes_production",
    "central_bank_equity", "foreign_deposits", "government_debt", "bank_position",
    "firm_deposits", "household_deposits", "bank_equity", "firm_loans",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_fixture(path, expected_digest):
    if not path.is_file():
        raise ValueError(f"Missing benchmark fixture {path.name}")
    if digest(path) != expected_digest:
        raise ValueError(f"Changed benchmark fixture {path.name}")


def check_accounts(path):
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError("Invalid quarterly account columns")
        rows = list(reader)
    if len(rows) != 50:
        raise ValueError(f"Expected 50 added observations, found {len(rows)}")
    for quarter, row in enumerate(rows, 1):
        if row["quarter"] != str(quarter):
            raise ValueError(f"Missing or out-of-order observation at quarter {quarter}")
        accounts = {name: float(row[name]) for name in COLUMNS[1:]}
        if not all(map(math.isfinite, accounts.values())):
            raise ValueError(f"Non-finite account at quarter {quarter}")

        def total(*names):
            return math.fsum(accounts[name] for name in names)

        def reconcile(identity, reported, independent):
            if not math.isclose(reported, independent, rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError(f"{identity} mismatch at quarter {quarter}: {reported} vs {independent}")

        for basis in ("nominal", "real"):
            expenditure = math.fsum([
                *(accounts[f"{basis}_{field}"] for field in EXPENDITURE),
                -accounts[f"{basis}_imports"],
            ])
            reconcile(f"{basis} GDP", accounts[f"{basis}_gdp"], expenditure)
        reconcile(
            "nominal GVA", accounts["nominal_gva"],
            total("compensation_employees", "operating_surplus", "taxes_production"),
        )
        reconcile(
            "central bank balance", accounts["government_debt"],
            total("central_bank_equity", "foreign_deposits", "bank_position"),
        )
        reconcile(
            "commercial bank balance", total("firm_loans", "bank_position"),
            total("firm_deposits", "household_deposits", "bank_equity"),
        )


def check_austria(path):
    receipt = f"Austria t1 and t5 passed {AUSTRIA_CHECKS} MATLAB comparisons"
    if receipt not in path.read_text().splitlines():
        raise ValueError("Missing successful Austria t1 and t5 fixture results")


def replay(output):
    julia = shutil.which("julia")
    if not julia:
        raise ValueError("Julia 1.10.11 must be on PATH")
    manifest = HERE / "Manifest.toml"
    with manifest.open("rb") as stream:
        lock = tomllib.load(stream)
    beforeit, = lock["deps"]["BeforeIT"]
    if lock["julia_version"] != "1.10.11" or beforeit.get("repo-rev") != REVISION:
        raise ValueError("Unexpected Julia or BeforeIT revision in Manifest.toml")
    if not os.environ.get("JULIA_DEPOT_PATH"):
        raise ValueError("Set JULIA_DEPOT_PATH to the separately prepared benchmark depot")
    output.mkdir(parents=True)
    environment = os.environ | {
        "JULIA_LOAD_PATH": "@:@stdlib",
        "JULIA_PKG_OFFLINE": "true",
        "OPENBLAS_NUM_THREADS": "1",
    }
    command = [julia, "--startup-file=no", "--threads=1", f"--project={HERE}"]

    package = subprocess.run(
        command + ["-e", """
            @assert VERSION == v"1.10.11"
            source = Base.find_package("BeforeIT")
            source === nothing && error("Prepare the locked depot before running the replay")
            print(dirname(dirname(source)))
        """],
        check=True, text=True, capture_output=True, env=environment, timeout=30,
    )
    inputs = Path(package.stdout)
    for relative_path, expected in INPUTS.items():
        check_fixture(inputs / relative_path, expected)

    def run(name, script, suffix):
        started = time.monotonic()
        path = output / f"{name}.{suffix}"
        with path.open("w") as result, (output / f"{name}.stderr.log").open("w") as errors:
            subprocess.run(
                command + [str(HERE / script)], check=True, stdout=result, stderr=errors,
                env=environment, timeout=180,
            )
        return path, round(time.monotonic() - started, 3)

    first, first_seconds = run("italy-1", "italy.jl", "csv")
    check_accounts(first)
    second, second_seconds = run("italy-2", "italy.jl", "csv")
    check_accounts(second)
    if first.read_bytes() != second.read_bytes():
        raise ValueError("Independent Italy serial replays diverged")
    austria, austria_seconds = run("austria", "austria.jl", "log")
    check_austria(austria)
    (output / "run.json").write_text(json.dumps({
        "beforeit_revision": REVISION,
        "julia_version": lock["julia_version"],
        "manifest_sha256": digest(manifest),
        "platform": f"{platform.system()} {platform.machine()}",
        "iterations": 2,
        "agents": 29916,
        "seed": 1729,
        "input_sha256": INPUTS,
        "threads": 1,
        "added_quarters_per_run": 50,
        "austria_matlab_horizons": [1, 5],
        "austria_matlab_comparisons": AUSTRIA_CHECKS,
        "stdout_sha256": {path.name: digest(path) for path in (first, second, austria)},
        "wall_seconds": dict(zip(
            [first.name, second.name, austria.name], [first_seconds, second_seconds, austria_seconds],
        )),
    }, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory for accounts and logs")
    args = parser.parse_args()
    try:
        replay(args.output)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        message = f"BeforeIT replay failed. {exc}"
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            message += f"\n{exc.stderr}"
        parser.exit(1, f"{message}\nCheck output logs in {args.output} if present.\n")


if __name__ == "__main__":
    main()
