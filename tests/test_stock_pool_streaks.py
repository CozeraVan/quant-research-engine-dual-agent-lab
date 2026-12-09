from __future__ import annotations


def _stock(code: str, name: str = "") -> dict:
    return {"ts_code": code, "name": name or code}


def test_consecutive_hit_leaders_counts_latest_run_and_resets_after_removal():
    from quant_research_engine.stock_pool import consecutive_hit_leaders

    history = [
        {"trade_date": "2026-12-09", "stocks": [_stock("A"), _stock("B")]},
        {"trade_date": "2026-12-08", "stocks": [_stock("A"), _stock("C")]},
        {"trade_date": "2026-12-07", "stocks": [_stock("A"), _stock("B")]},
        {"trade_date": "2026-12-06", "stocks": [_stock("A"), _stock("B")]},
    ]

    leaders = consecutive_hit_leaders(history)

    assert [(item["ts_code"], item["consecutive_snapshots"]) for item in leaders] == [("A", 4), ("B", 1)]
    assert all(item["consecutive_snapshots"] > 0 for item in leaders)


def test_consecutive_hit_leaders_empty_and_limit():
    from quant_research_engine.stock_pool import consecutive_hit_leaders

    assert consecutive_hit_leaders([]) == []
    history = [{"stocks": [_stock("B"), _stock("A"), _stock("C")]}]
    leaders = consecutive_hit_leaders(history, limit=2)
    assert [item["ts_code"] for item in leaders] == ["A", "B"]


def test_saved_pool_csv_exports_consecutive_snapshot_count():
    from quant_research_engine.stock_pool import saved_pool_csv

    text = saved_pool_csv({"indicators": [], "stocks": [{
        "ts_code": "000001.SZ", "name": "平安银行", "close": 12.5,
        "consecutive_snapshots": 3,
    }]})

    lines = text.lstrip("\ufeff").splitlines()
    assert lines[0] == "股票代码,股票名称,收盘价,连续命中快照数"
    assert lines[1].endswith(",3")


def test_saved_pool_page_contains_streak_leaderboard():
    from quant_research_engine.gui.saas import create_saas_app

    html = create_saas_app().test_client().get("/saas/stock-pool").get_data(as_text=True)
    assert "连续命中榜" in html
    assert "consecutive_snapshots" in html
