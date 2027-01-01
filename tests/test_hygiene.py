"""Hygiene gates from AUDIT.md P0-2 / P0-3 (F-A13, F-A14, F-A17, F-A21)."""
import pathlib
import subprocess
import sys

import pytest

from bzt_ce32 import CANDIDATES, FORMATS

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_registry_candidates_include_v14():
    assert {"a21h14", "a21h14_n9", "a21h_n9"} <= set(CANDIDATES)
    for name in CANDIDATES:
        assert name in FORMATS, name
        assert FORMATS[name].bits == 32


def test_core_imports_without_numpy():
    code = ("import sys; sys.modules['numpy'] = None; import bzt_ce32; "
            "assert bzt_ce32.A21H14.decode_f64(bzt_ce32.A21H14.encode_frac(1)) == 1.0; "
            "assert 'a21h14' in bzt_ce32.FORMATS")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr


def test_packaging_files_present():
    assert (ROOT / "pyproject.toml").exists()
    assert (ROOT / "bzt_ce32" / "py.typed").exists()
    text = (ROOT / "pyproject.toml").read_text()
    assert 'version = "1.4.0"' in text
    import bzt_ce32
    assert bzt_ce32.__version__ == "1.4.0"


def test_exhaustive_driver_fields_and_defaults():
    sys.path.insert(0, str(ROOT / "benchmarks"))
    import exhaustive
    assert "value_lost" in exhaustive.FIELDS
    assert exhaustive.DEFAULT_FORMATS == "a21h14,a21h14_n9"
    assert exhaustive.DEFAULT_OUT == ROOT / "results" / "v1.4" / "exhaustive_v14.csv"


def test_exhaustive_expectations_reject_bad_totals():
    sys.path.insert(0, str(ROOT / "benchmarks"))
    import exhaustive
    good = {"codes": 2 ** 32, "value_lost": 0, "zero_sign_lost": 0,
            "noncanonical": 205_783_040, "redundant_zero": 0, "ring_zero": 16_777_216}
    exhaustive.check_totals("a21h14", good, stride=1)
    with pytest.raises(AssertionError):
        exhaustive.check_totals("a21h14", {**good, "value_lost": 1}, stride=1)
    with pytest.raises(AssertionError):
        exhaustive.check_totals("a21h14", {**good, "noncanonical": 0}, stride=1)
    # stride > 1 samples only a subset of codes: no canonicality assertion
    exhaustive.check_totals("a21h14", {**good, "noncanonical": 123}, stride=61)
