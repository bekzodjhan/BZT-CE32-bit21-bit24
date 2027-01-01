"""Guards that must actually fire.

Ten of the fifteen findings in the 2027-01-01 audit were the same failure: a guard that
could not fail, or a constant that was correct for one format and applied to all of them.
The existing suites proved the *good* path; these tests assert the *bad* path is reachable.

Each test names the finding and says what the code did before the fix, so that a future
change that quietly reintroduces the defect fails here with an explanation rather than with
a bare assertion.
"""
import math

import pytest

from bzt_ce32 import FORMATS, correctly_rounded
from bzt_ce32.v14 import A21H14, A21H14_N9, sort_key


# --- F-A22b / F-A22c: specials must be derived from the format, not from a literal ---------

@pytest.mark.parametrize("fmt", [A21H14, A21H14_N9], ids=["a21h14", "a21h14_n9"])
def test_infinity_survives_arithmetic_in_every_format(fmt):
    """F-A22b: `correctly_rounded` built every special from the v1.3 literal 0x40000000.

    In v1.4 that code is the uniform ring with payload 0 and decodes to 0, so `INF + 0` and
    `INF * 2` returned 0 with no exception. Asserting `isinf` is the whole point: the old code
    returned a perfectly ordinary finite number.
    """
    inf = fmt.canon_inf
    assert math.isinf(fmt.decode_f64(inf))
    for op in ("add", "mul", "sub", "div"):
        out = correctly_rounded(fmt, op, inf, fmt.encode_frac(2.0))
        assert math.isinf(fmt.decode_f64(out)), (op, hex(out))
        assert (out >> 31) == 0, f"{op} lost the sign of +INF"


@pytest.mark.parametrize("fmt", [A21H14, A21H14_N9], ids=["a21h14", "a21h14_n9"])
def test_canonical_infinity_is_a_fixed_point(fmt):
    """F-A22c: `+INF` was `(BODY<<29)|(0xFF<<21)`, correct only for E=8, M=21.

    For a21h14_n9 (E=10, M=19) that literal decodes to 1.676e+126, so `encode(inf)` returned a
    finite number and the C parity suite reported canonical=263885 mismatches=1. The guard is
    that the canonical infinity must re-encode to itself -- a property, not a literal.
    """
    inf = fmt.canon_inf
    assert fmt.encode_frac(fmt.decode_f64(inf)) == inf


# --- F-A24: zero carries a sign ------------------------------------------------------------

@pytest.mark.parametrize("fmt_name", ["a21", "a22", "a23", "p24"])
def test_signed_zero_is_not_always_positive(fmt_name):
    """F-A24: every zero result was +0, because Fraction cannot carry a sign on zero and the
    `x / inf` branch had two identical arms. `(-0) + (-0)` must be -0, not +0.
    """
    fmt = FORMATS[fmt_name]
    neg0 = fmt.encode_frac(-0.0)
    got = correctly_rounded(fmt, "add", neg0, neg0)
    v = fmt.decode_f64(got)
    assert v == 0 and math.copysign(1.0, v) < 0, f"{fmt_name}: (-0)+(-0) came back {v!r}"


# --- F-A23 / F-A23b: the scale follows the format ------------------------------------------

def test_sort_key_handles_subnormals_in_the_wide_format():
    """F-A23: `sort_key` scaled by the module constant K_SCALE = 148, which is bias + M for
    E=8, M=21 only. a21h14_n9 needs 530, so every subnormal raised AssertionError. A
    subnormal is the only input that reaches that code path, so it has to be the input here.
    """
    from fractions import Fraction

    subnormals = list(range(0x00000001, 0x00020000, 97))[:512]
    for code in subnormals:
        sort_key(code, A21H14_N9)          # must not raise
    # ...and the key must be *right*, not merely non-raising. With the module constant the
    # value came out 2^382 too small, which a "does not raise" check cannot see.
    for code in subnormals[::37]:
        k = sort_key(code, A21H14_N9)
        v = Fraction(A21H14_N9.decode_frac(code))
        lo, hi = sort_key(0x00000000, A21H14_N9), sort_key(0x3FFFFFFF, A21H14_N9)
        assert lo < k < hi, (hex(code), v, k)
    a, b = subnormals[0], subnormals[-1]
    va, vb = Fraction(A21H14_N9.decode_frac(a)), Fraction(A21H14_N9.decode_frac(b))
    assert (sort_key(a, A21H14_N9) < sort_key(b, A21H14_N9)) == (va < vb)


def test_the_two_formats_do_not_share_a_scale():
    """The guard against F-A23 coming back: the scales must differ, so a single module
    constant can never be correct for both.
    """
    assert A21H14.k_scale == 148
    assert A21H14_N9.k_scale == 530
    assert A21H14.k_scale != A21H14_N9.k_scale


def test_sort_key_agrees_with_the_exact_value_in_both_formats():
    """F-A23 in its observable form: on a21h14_n9 the default-split key read 1.5 as 1.875 and
    inverted 336 of 2990 adjacent pairs. Compare the key order against exact arithmetic.
    """
    from fractions import Fraction

    for fmt in (A21H14, A21H14_N9):
        pairs = [(fmt.encode_frac(x), fmt.encode_frac(y))
                 for x, y in ((1.5, 1.875), (0.1, 0.2), (2.0, 3.0), (0.001, 0.002))]
        for ca, cb in pairs:
            va, vb = Fraction(fmt.decode_frac(ca)), Fraction(fmt.decode_frac(cb))
            ka, kb = sort_key(ca, fmt), sort_key(cb, fmt)
            assert (ka < kb) == (va < vb), (fmt.name, va, vb, ka, kb)
            assert (ka == kb) == (va == vb), (fmt.name, va, vb)


# --- F-A27 / F-A28 / F-A29 / F-A30: the exhaustive driver's own expectations ---------------

def test_the_driver_expects_different_values_for_the_two_families():
    """F-A29: `EXPECTED_REDUNDANT_ZERO = 2` was one constant -- right for v1.3, wrong for
    v1.4, where the canonical zero IS the BODY zero and there are none. And F-A30: the driver
    asserted `noncanonical == 0` for every format, with a comment admitting it is false for the
    v1.4 hybrids, so the v1.4 CSV could not be regenerated at all.
    """
    import importlib.util
    import pathlib

    path = pathlib.Path(__file__).resolve().parent.parent / "benchmarks" / "exhaustive.py"
    spec = importlib.util.spec_from_file_location("_exh_driver", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # per-format, not one constant
    assert mod.EXPECTED_REDUNDANT_ZERO["a21"] == 2
    assert mod.EXPECTED_REDUNDANT_ZERO["a21h14"] == 0
    assert mod.EXPECTED_NONCANONICAL["a21"] == 0
    assert mod.EXPECTED_NONCANONICAL["a21h14"] > 0
    # the counters that would catch a real defect must be in the schema, or DictWriter
    # silently drops them (F-A28)
    assert "value_lost" in mod.FIELDS
    assert "zero_sign_lost" in mod.FIELDS
    # every format the driver knows about must be described in both tables
    assert set(mod.EXPECTED_REDUNDANT_ZERO) == set(mod.EXPECTED_NONCANONICAL)


# --- F-A14: the package must import on a bare interpreter ---------------------------------

def test_package_imports_without_numpy():
    """F-A14: `import bzt_ce32` failed outright when numpy was absent, because codecs.py
    imported it at module level for a single call inside a default `quantize`. numpy is
    needed only by the vectorised path, so it belongs where that path is.

    The test runs a subprocess with numpy blocked, because numpy is installed here and a plain
    `import` would pass either way -- a guard that cannot fail.
    """
    import subprocess
    import sys
    import textwrap

    script = textwrap.dedent("""
        import sys
        # find_module/load_module were removed in 3.12; a finder must implement find_spec or
        # it silently does nothing and the test passes with numpy present.
        class Block:
            def find_spec(self, name, path=None, target=None):
                if name == 'numpy' or name.startswith('numpy.'):
                    raise ImportError('numpy blocked')
        sys.meta_path.insert(0, Block())
        sys.modules['numpy'] = None
        try:
            import numpy  # noqa: F401
            print('BLOCK-DID-NOT-WORK'); sys.exit(3)
        except ImportError:
            pass
        import bzt_ce32
        from bzt_ce32.v14 import sort_key, A21H14_N9
        assert len(bzt_ce32.FORMATS) >= 13
        from fractions import Fraction
        assert bzt_ce32.roundtrip('a21', 1.5) == Fraction(3, 2)
        assert sort_key(0x20000000, A21H14_N9) is not None
        print('OK')
    """)
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    run = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                         cwd=str(root), env={"PYTHONPATH": str(root), "PATH": "/usr/bin:/bin"})
    assert "OK" in run.stdout, (run.stdout, run.stderr[-2000:])
