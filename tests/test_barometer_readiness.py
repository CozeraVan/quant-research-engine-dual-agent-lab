"""barometer 行情就绪等待、写入红线与读取层有效日回退测试。"""

from __future__ import annotations

import datetime as dt

import pytest

from quant_research_engine.gui import market_risk as mr
from quant_research_engine.risk import barometer_job as bj


def _row(d: str, *, n: int | None = 5500, med: float | None = 0.03, score: float | None = 60.0):
    return {
        "trade_date": dt.date.fromisoformat(d),
        "scope": "market",
        "n_stocks": n,
        "indicators": {"median_sigma": med},
        "scores": {"total_score": score, "warmup": score is None},
        "alert": {"alert": "green"},
    }


def test_assert_market_rows_complete_rejects_missing_panel_date():
    rows = [_row("2026-12-22"), _row("2026-12-23", n=None, med=None, score=None)]
    with pytest.raises(RuntimeError, match="2026-12-23"):
        bj.assert_market_rows_complete(rows)


def test_assert_market_rows_complete_allows_historical_warmup_score_none():
    rows = [_row("2010-01-05", n=1600, med=0.03, score=None)]
    bj.assert_market_rows_complete(rows)  # 不抛异常


def test_run_range_refuses_to_upsert_incomplete_market(monkeypatch):
    monkeypatch.setattr(bj, "ensure_storage", lambda e: None)
    monkeypatch.setattr(bj, "fetch_trade_dates", lambda e, a, b: [dt.date(2026, 12, 23)])
    monkeypatch.setattr(bj, "fetch_industry_groups", lambda e: {})
    monkeypatch.setattr(bj, "buffer_start", lambda e, d: d - dt.timedelta(days=400))
    monkeypatch.setattr(bj, "fetch_returns_panel", lambda e, a, b: __import__("pandas").DataFrame())
    monkeypatch.setattr(bj, "fetch_market_cap_panel", lambda e, a, b: __import__("pandas").DataFrame())
    monkeypatch.setattr(bj, "compute_chunk", lambda *a, **k: [_row("2026-12-23", n=None, med=None)])
    called = []
    monkeypatch.setattr(bj, "upsert_daily", lambda e, rows: called.append(len(rows)))
    with pytest.raises(RuntimeError, match="拒绝写入 NULL 行"):
        bj.run_range(object(), dt.date(2026, 12, 23), dt.date(2026, 12, 23), chunk="all", write_json=False, fetch_cluster=False)
    assert called == []  # 空值行绝不落库


def test_wait_until_market_ready_retries_then_succeeds(monkeypatch):
    seq = iter([(0, 0), (800, 5575), (5575, 5575)])
    monkeypatch.setattr(bj, "market_date_row_count", lambda e, d: next(seq))
    sleeps: list[float] = []
    res = bj.wait_until_market_ready(object(), dt.date(2026, 12, 23), 10, 5, sleep_fn=sleeps.append)
    assert res["ready"] is True and res["stock_daily_rows"] == 5575
    assert sleeps == [5, 5]


def test_wait_until_market_ready_timeout(monkeypatch):
    monkeypatch.setattr(bj, "market_date_row_count", lambda e, d: (0, 0))
    with pytest.raises(TimeoutError, match="拒绝写空值行"):
        bj.wait_until_market_ready(object(), dt.date(2026, 12, 23), 0.000001, 1, sleep_fn=lambda s: None)


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def scalar(self):
        return self._rows

    def fetchall(self):
        return self._rows


class _FakeConn:
    def __init__(self, latest_overall, latest_valid, market_rows, board_rows):
        self.calls: list[tuple[str, dict]] = []
        self._latest_overall = latest_overall
        self._latest_valid = latest_valid
        self._market_rows = market_rows
        self._board_rows = board_rows

    def execute(self, clause, params=None):
        sql = str(clause)
        self.calls.append((sql, params or {}))
        if "WHERE scope = 'market' AND n_stocks IS NOT NULL" in sql and "max(trade_date)" in sql:
            return _FakeResult(self._latest_valid)
        if "SELECT max(trade_date)" in sql:
            return _FakeResult(self._latest_overall)
        if "scope <> 'market'" in sql:
            assert params["d"] == self._latest_valid  # 板块表必须对齐有效日期
            return _FakeResult(self._board_rows)
        return _FakeResult(self._market_rows)


class _FakeBegin:
    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, *a):
        return False


def test_market_risk_overview_falls_back_to_last_complete_date(monkeypatch):
    raw = [
        (dt.date(2026, 12, 22), 5575, {"median_sigma": 0.031}, {"total_score": 63.0}, {"alert": "green"}),
    ]
    conn = _FakeConn(dt.date(2026, 12, 23), dt.date(2026, 12, 22), raw, [])
    store = type("S", (), {
        "market_engine": type("E", (), {"begin": lambda self: _FakeBegin(conn)})(),
        "close": lambda self: None,
    })()
    monkeypatch.setattr(mr, "_store", lambda url: store)
    monkeypatch.setattr(mr, "_cached", lambda key, fn: fn())
    out = mr.market_risk_overview("postgresql://fake")
    assert out["ok"] is True and out["empty"] is False
    assert out["latest_date"] == "2026-12-22"
    assert out["latest_overall_date"] == "2026-12-23"
    assert out["partial_latest_ignored"] is True
    assert out["market"]["total_score"] == 63.0
    assert out["series"]["dates"] == ["2026-12-22"]


def test_market_risk_sse_close_aligned_by_date_not_position(monkeypatch):
    # 3 个有效风险日，但基准指数只提供第 1、3 天收盘（第 2 天缺失）：必须 [c1, None, c3] 而非错位
    dates = [dt.date(2026, 12, 21), dt.date(2026, 12, 22), dt.date(2026, 12, 23)]
    mrows = [(d, 5575, {"median_sigma": 0.03}, {"total_score": 60.0 + i}, {"alert": "green"})
             for i, d in enumerate(dates)]
    sse_rows = [(dt.date(2026, 12, 21), 3900.5), (dt.date(2026, 12, 23), 3925.25)]

    class C:
        def execute(self, clause, params=None):
            q = str(clause)
            if "reference.index_daily" in q:
                assert params["d0"] <= params["d1"], f"起止日期倒置: {params}"
                return _FakeResult(sse_rows)
            if "WHERE scope = 'market' AND n_stocks IS NOT NULL" in q and "max(trade_date)" in q:
                return _FakeResult(dates[-1])
            if "SELECT max(trade_date)" in q:
                return _FakeResult(dates[-1])
            if "scope <> 'market'" in q:
                return _FakeResult([])
            return _FakeResult(list(reversed(mrows)))  # SQL DESC 顺序

    store = type("S", (), {
        "market_engine": type("E", (), {"begin": lambda self: _FakeBegin(C())})(),
        "close": lambda self: None,
    })()
    monkeypatch.setattr(mr, "_store", lambda url: store)
    monkeypatch.setattr(mr, "_cached", lambda key, fn: fn())
    out = mr.market_risk_overview("postgresql://fake")
    assert out["ok"] is True
    assert out["series"]["sse_close"] == [3900.5, None, 3925.25]
    assert len(out["series"]["sse_close"]) == len(out["series"]["dates"]) == 3
