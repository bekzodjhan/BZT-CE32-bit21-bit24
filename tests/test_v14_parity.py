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
import os
import random
import subprocess
import sys

import pytest

from bzt_ce32.v14 import A21H14, A21H14_N9, sort_key

ROOT = pathlib.Path(__file__).resolve().parents[1]
CSRC = ROOT / "csrc"
SELFTEST = CSRC / "build" / "selftest_v14"
GEN = CSRC / "gen_vectors_v14.py"


def _need():
    """Require the v1.4 selftest binary.

    `BZT_REQUIRE_NATIVE=1` turns the skip into a failure; CI's C job builds the binary and sets
    it, so the C<->Python parity claim is gated by a job that actually runs it (F-A15).
    """
    if not SELFTEST.exists():
        if os.environ.get("BZT_REQUIRE_NATIVE"):
            pytest.fail("csrc/build/selftest_v14 missing while BZT_REQUIRE_NATIVE=1: "
                        "run `make -C csrc` first")
        pytest.skip("csrc/build/selftest_v14 is not built (run `make -C csrc`)")


def test_c_encoder_and_decoder_match_python():
    _need()
    # sys.executable, not PATH's python3: the generator imports numpy, and a system interpreter
    # without it used to fail this test for a reason that had nothing to do with the codec.
    gen = subprocess.run([sys.executable, str(GEN)], capture_output=True, text=True, check=True)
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


@pytest.mark.parametrize("flag,fmt", [("--cmp", A21H14), ("--cmp-n9", A21H14_N9)])
def test_c_comparator_matches_python_sort_key_for_both_formats(flag, fmt):
    """F-A23b: the C comparator carried `K_SCALE = 148`, which is bias+M for A21H14 only.

    A21H14_N9 needs 530. Every n9 magnitude came out 2^382 too small, and five 64-bit limbs
    (320 bits) could not have held it anyway. The old test only ever ran `--cmp`, i.e. only
    the one format whose scale matched the constant, which is why the defect survived.
    """
    _need()
    rng = random.Random(20261230)
    lines = []
    for _ in range(20000):
        a, b = rng.getrandbits(32), rng.getrandbits(32)
        ka, kb = sort_key(a, fmt), sort_key(b, fmt)
        want = 0 if ka == kb else (-1 if ka < kb else 1)
        lines.append(f"P {a:08x} {b:08x} {want}")
    run = subprocess.run([str(SELFTEST), flag], input="\n".join(lines) + "\n",
                         capture_output=True, text=True)
    assert "mismatches=0" in run.stdout, (flag, run.stdout, run.stderr[:2000])
    assert run.returncode == 0, run.stderr


def test_python_encoder_is_deterministic():
    rng = random.Random(20261231)
    xs = [rng.uniform(-200, 200) for _ in range(2000)]
    first = [A21H14.encode_frac(x) for x in xs]
    second = [A21H14.encode_frac(x) for x in xs]
    assert first == second
