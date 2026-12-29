"""Python/C parity for v1.4 (audit F-A1 + Python/C question in the audit checklist).

Two directions:

* `csrc/gen_vectors_v14.py` emits encode/decode vectors from the normative Python module and
  `csrc/build/selftest_v14` replays them against the C encoder/decoder, re-encoding every
  emitted code to prove it is canonical.
* `--cmp` replays random code pairs and checks `bf_cmp_v14` against `bzt_ce32.v14.sort_key`.

Both binaries are built by `make -C csrc`; the tests skip (not fail) when the build is absent so
that a Python-only checkout still runs.
"""
import pathlib
import random
import shutil
import subprocess

import pytest

from bzt_ce32.v14 import A21H14, sort_key

ROOT = pathlib.Path(__file__).resolve().parents[1]
CSRC = ROOT / "csrc"
SELFTEST = CSRC / "build" / "selftest_v14"
GEN = CSRC / "gen_vectors_v14.py"


def _need():
    if not SELFTEST.exists():
        pytest.skip("csrc/build/selftest_v14 is not built (run `make -C csrc`)")
    if not shutil.which("python3"):
        pytest.skip("python3 not on PATH")


def test_c_encoder_and_decoder_match_python():
    _need()
    gen = subprocess.run(["python3", str(GEN)], capture_output=True, text=True, check=True)
    assert len(gen.stdout.splitlines()) > 200000
    run = subprocess.run([str(SELFTEST)], input=gen.stdout, capture_output=True, text=True)
    assert "mismatches=0" in run.stdout, run.stdout + run.stderr
    assert run.returncode == 0, run.stderr


def test_c_comparator_matches_python_sort_key():
    _need()
    rng = random.Random(20261230)
    lines = []
    for _ in range(20000):
        a, b = rng.getrandbits(32), rng.getrandbits(32)
        ka, kb = sort_key(a), sort_key(b)
        want = 0 if ka == kb else (-1 if ka < kb else 1)
        lines.append(f"P {a:08x} {b:08x} {want}")
    run = subprocess.run([str(SELFTEST), "--cmp"], input="\n".join(lines) + "\n",
                         capture_output=True, text=True)
    assert "mismatches=0" in run.stdout, (run.stdout, run.stderr[:2000])
    assert run.returncode == 0, run.stderr


def test_c_comparator_agrees_on_specials():
    _need()
    specials = [0x00000000, 0x80000000, 0x20000000, 0xA0000000, 0x40000000, 0xC0000000,
                0x3FE00000, 0xBFE00000, 0x7FFFFFFF, 0xFFFFFFFF, 0x20000001, 0x3FDFFFFF]
    lines = []
    for a in specials:
        for b in specials:
            ka, kb = sort_key(a), sort_key(b)
            want = 0 if ka == kb else (-1 if ka < kb else 1)
            lines.append(f"P {a:08x} {b:08x} {want}")
    run = subprocess.run([str(SELFTEST), "--cmp"], input="\n".join(lines) + "\n",
                         capture_output=True, text=True)
    assert "mismatches=0" in run.stdout, (run.stdout, run.stderr[:2000])


def test_python_encoder_is_deterministic():
    rng = random.Random(20261231)
    xs = [rng.uniform(-200, 200) for _ in range(2000)]
    first = [A21H14.encode_frac(x) for x in xs]
    second = [A21H14.encode_frac(x) for x in xs]
    assert first == second
