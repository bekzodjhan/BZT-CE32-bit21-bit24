#!/usr/bin/env python3
"""BZT-CE32 v1.4 speed harness driver.

    python3 benchmarks/v1_speed.py

Builds nothing: it runs `csrc/build/bench_v14 --csv` (build it with `make -C csrc`) and writes
    results/ce32_v1/speed.csv
    results/ce32_v1/speed_env.txt

Every row is ns per operation, median of 7 passes over 2^20 values, one -O2 build, the same
data arrays for every format. `encode`, `decode`, `add`, `sub`, `mul`, `div`, `dot` and
`accumulate` are measured separately; `dot_exact_*` rows are the exact accumulators.
"""
from __future__ import annotations

import csv
import os
import pathlib
import platform
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "results" / "v1.4"
BIN = ROOT / "csrc" / "build" / "bench_v14"


def env_text() -> str:
    lines = [f"os: {platform.platform()}", f"python: {platform.python_version()}",
             f"machine: {platform.machine()}"]
    cpuinfo = pathlib.Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                lines.append("cpu: " + line.split(":", 1)[1].strip())
                break
            if line.startswith("Processor"):
                lines.append("cpu: " + line.split(":", 1)[1].strip())
                break
        n = sum(1 for ln in cpuinfo.read_text().splitlines() if ln.startswith("processor"))
        lines.append(f"cpus: {n}")
    gcc = shutil.which("gcc")
    if gcc:
        try:
            v = subprocess.run([gcc, "--version"], capture_output=True, text=True).stdout
            lines.append("compiler: " + v.splitlines()[0])
        except OSError:
            pass
    lines.append("flags: -O2 -std=c11 (no -ffast-math, no -march=native)")
    return "\n".join(lines) + "\n"


def main() -> int:
    if not BIN.exists():
        print(f"missing {BIN}; run `make -C csrc` first", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    res = subprocess.run([str(BIN), "--csv"], capture_output=True, text=True, check=True)
    rows = [line.split(",") for line in res.stdout.strip().splitlines() if line]
    with (OUT / "speed.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["format", "op", "ns_per_op"])
        for r in rows:
            w.writerow(r)
    (OUT / "speed_env.txt").write_text(env_text())
    print(f"wrote {OUT / 'speed.csv'} ({len(rows)} rows)")
    print(env_text(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
