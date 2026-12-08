from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "migrate_initial_capital_curve.py"
SPEC = importlib.util.spec_from_file_location("migrate_initial_capital_curve", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_shared_mode_aliases():
    assert module.is_shared_mode({"mode": "shared"}) is True
    assert module.is_shared_mode({"mode": "shared_cash"}) is True
    assert module.is_shared_mode({"mode": "batch"}) is False


def test_nonfinite_metrics_become_null():
    cleaned = module.clean_nonfinite({
        "sharpe": float("nan"),
        "nested": {"value": float("inf"), "ok": 1.0},
        "items": [float("-inf"), 2.0],
    })
    assert cleaned == {"sharpe": None, "nested": {"value": None, "ok": 1.0}, "items": [None, 2.0]}
