"""The table recompute scripts pass on the committed data and fail on a wrong value."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("recompute_table4_confusion", "recompute_table5_mixed",
           "recompute_table7_e3", "recompute_table9_stale")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "verify" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", SCRIPTS)
def test_script_matches_manuscript(name, capsys):
    assert _load(name).main() == 0
    assert capsys.readouterr().out.strip().endswith("OK")


def test_table4_detects_mismatch(monkeypatch, capsys):
    module = _load("recompute_table4_confusion")
    monkeypatch.setitem(module.EXPECTED_TABLE4, "A2", {**module.EXPECTED_TABLE4["A2"], "TP": 3999})
    assert module.main() == 1


def test_table5_detects_mismatch(monkeypatch, capsys):
    module = _load("recompute_table5_mixed")
    monkeypatch.setitem(module.EXPECTED, ("A1", "all"), (0.5, 0.0))
    assert module.main() == 1


def test_table7_detects_mismatch(monkeypatch, capsys):
    module = _load("recompute_table7_e3")
    monkeypatch.setitem(module.EXPECTED, "stress", {**module.EXPECTED["stress"], "exact": 7})
    assert module.main() == 1


def test_table9_detects_mismatch(monkeypatch, capsys):
    module = _load("recompute_table9_stale")
    monkeypatch.setitem(module.EXPECTED, 100, (91, 100))
    assert module.main() == 1
