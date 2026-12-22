"""持久化净值滚动内核：分段推进必须与一次性连续推进完全一致。"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "src"))

import showcase_roller as sr  # noqa: E402


YAML = """
experiment:
  name: nav-test
data:
  market_fields: [open, high, low, close, pre_close, vol, amount, mom]
signal:
  entry: "(mom > mom.shift(1))"
  exit: "(mom < mom.shift(1))"
evaluation:
  forward_return_horizons: [1, 3]
holding:
  max_holding_days: 3
"""


def _build_fixtures():
    dates = pd.bdate_range("2025-01-06", periods=6)
    patterns = {
        "000001.SZ": [10, 11, 12, 10, 11, 13],
        "000002.SZ": [20, 19, 21, 22, 20, 23],
    }
    frames = {}
    for symbol, vals in patterns.items():
        frames[symbol] = pd.DataFrame({
            "ts_code": symbol, "trade_date": dates, "open": vals,
            "high": [v * 1.01 for v in vals], "low": [v * 0.99 for v in vals],
            "close": vals, "pre_close": [vals[0]] + vals[:-1],
            "vol": 10000.0, "amount": 100000.0, "mom": vals,
            "is_st": False, "is_suspended": False,
        })
    initial_states = {}
    for symbol, frame in frames.items():
        first = frame.iloc[0]
        initial_states[symbol] = sr.SymbolState(
            symbol=symbol, state_date=pd.Timestamp(first["trade_date"]),
            cash=100000.0, quantity=0, total_equity=100000.0,
            entry_date=None, entry_price=None, bars_held=0, pending_sell=False,
        )
    freeze = sr.FreezeState(
        freeze_date=pd.Timestamp(dates[0]), states=initial_states,
        equity_at_freeze={}, symbols=set(frames), portfolio_total_equity=200000.0,
    )
    job = {"job_id": 123, "yaml": YAML, "params": {"mode": "batch", "initial_cash": 100000}}
    return freeze, job, frames


class _FakeStore:
    def __init__(self, frames):
        self.frames = frames

    def load_security_metadata(self, ts_codes=None):
        rows = [(s, False, False) for s in self.frames]
        return pd.DataFrame(rows, columns=["ts_code", "is_st", "is_suspended"])


def test_chunked_persisted_roll_equals_continuous(monkeypatch):
    freeze, job, frames = _build_fixtures()

    class _Assembler:
        def __init__(self, store):
            pass

        def build(self, ts_codes, start, end, **kwargs):
            frame = frames[ts_codes[0]]
            out = frame.loc[(frame["trade_date"] >= pd.Timestamp(start)) &
                            (frame["trade_date"] <= pd.Timestamp(end))]
            return out.copy()

    monkeypatch.setattr("quant_research_engine.data.assembler.ResearchFrameAssembler", _Assembler)
    store = _FakeStore(frames)

    codes = sorted(freeze.symbols)
    direct_rows, direct_state, _ = sr.advance_freeze_state(
        job, store, freeze, pd.Timestamp("2025-01-13").date(), symbols=codes)

    part1, state1, _ = sr.advance_freeze_state(
        job, store, freeze, pd.Timestamp("2025-01-08").date(), symbols=codes)
    restored = sr.freeze_state_from_dict(sr.freeze_state_to_dict(state1))
    part2, state2, _ = sr.advance_freeze_state(
        job, store, restored, pd.Timestamp("2025-01-13").date(), symbols=codes)

    assert part1 + part2 == direct_rows
    assert sr.freeze_state_to_dict(state2) == sr.freeze_state_to_dict(direct_state)
    assert any(row["events"] for row in direct_rows), "合成行情应产生实际买卖事件"


def test_advance_same_or_earlier_date_is_noop():
    freeze, job, _ = _build_fixtures()
    rows, new_state, diag = sr.advance_freeze_state(job, None, freeze, freeze.freeze_date.date())
    assert rows == []
    assert sr.freeze_state_to_dict(new_state) == sr.freeze_state_to_dict(freeze)
    assert "无需推进" in diag["note"]
