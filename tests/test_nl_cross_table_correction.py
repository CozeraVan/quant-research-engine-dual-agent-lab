"""NL 注册表唯一解析跨表自动纠错测试（解决 macds 放到非空表需人工改）。"""

from __future__ import annotations

from quant_research_engine.gui.factor_correction import correct_factor_fields, factor_existence_issues


def _mapping(target: str) -> dict:
    return {"data": {"factor_fields": {"dea": target}}}


def test_macds_unique_registry_cross_table_rewritten_when_source_table_nonempty():
    mapping = _mapping("factors.stock_daily_trend_close.macds_12_26_9")

    def lookup(table: str) -> set[str]:
        if table.endswith("trend_close"):
            return {"adx_14", "ema_20"}  # 非空但没有 macds 列
        if table.endswith("momentum_close"):
            return {"macd_12_26_9", "macds_12_26_9", "macdh_12_26_9"}
        return set()

    report = correct_factor_fields(mapping, lookup)
    assert report["unresolved"] == [], report
    assert report["corrections"][0]["via"] == "registry_cross_table"
    assert mapping["data"]["factor_fields"]["dea"] == "factors.stock_daily_momentum_close.macds_12_26_9"

    # validate 侧（只报告不改写）同步给出正确全限定 auto_fix
    issues = factor_existence_issues(_mapping("factors.stock_daily_trend_close.macds_12_26_9"), lookup)
    assert len(issues) == 1 and issues[0]["auto_fix"] == "factors.stock_daily_momentum_close.macds_12_26_9"


def test_cross_table_not_rewritten_if_target_missing_in_lookup():
    mapping = _mapping("factors.stock_daily_trend_close.macds_12_26_9")

    def lookup(table: str) -> set[str]:
        if table.endswith("trend_close"):
            return {"adx_14"}
        return {"macd_12_26_9"}  # momentum_close 里查不到 macds_12_26_9，不能凭猜跨表

    report = correct_factor_fields(mapping, lookup)
    assert report["corrections"] == []
    assert len(report["unresolved"]) == 1


def test_cross_table_ambiguous_candidates_not_auto_rewritten():
    # 编辑距离/非唯一解析场景：macds_99_99_99 在 momentum 也不存在，保持 unresolved
    mapping = _mapping("factors.stock_daily_trend_close.macds_99_99_99")

    def lookup(table: str) -> set[str]:
        if table.endswith("trend_close"):
            return {"adx_14"}
        if table.endswith("momentum_close"):
            return {"macd_12_26_9", "macds_12_26_9"}
        return set()

    report = correct_factor_fields(mapping, lookup)
    assert report["corrections"] == []
    assert len(report["unresolved"]) == 1
