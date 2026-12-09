"""任意注册canonical因子的固定池赚钱效应评估。"""

from __future__ import annotations

import gc

from quant_research_engine.data.assembler import ResearchFrameAssembler
from quant_research_engine.data.catalog import FactorFieldRequest
from quant_research_engine.evaluation.alpha191 import (
    QUANTILES,
    AlphaEvalConfig,
    summarize_factor_result,
)
from quant_research_engine.evaluation.engine import EvaluationEngine
from quant_research_engine.evaluation.models import EvaluationRequest

_SIGNAL_EXPRESSION = "close > 0"
_HORIZONS = [1, 3, 5, 10, 20]


def evaluate_registered_factors(
    store,
    factors: dict[str, str],
    config: AlphaEvalConfig,
    engine: EvaluationEngine | None = None,
) -> list[dict[str, object]]:
    """分批读取注册因子；只评估，不计算或写入上游指标。"""
    engine = engine or EvaluationEngine()
    assembler = ResearchFrameAssembler(store)
    items = list(factors.items())
    rows: list[dict[str, object]] = []
    for offset in range(0, len(items), config.batch_size):
        batch = items[offset:offset + config.batch_size]
        requests = [FactorFieldRequest.from_target(name, canonical) for name, canonical in batch]
        frame = assembler.build(
            ts_codes=config.ts_codes,
            start=config.start,
            end=config.end,
            market_fields=[config.price_column],
            factor_fields=requests,
        )
        for factor, canonical in batch:
            try:
                sub = frame[["ts_code", "trade_date", config.price_column, factor]].copy()
                request = EvaluationRequest(
                    signal_expression=_SIGNAL_EXPRESSION,
                    forward_horizons=list(_HORIZONS),
                    price_column=config.price_column,
                    factor_columns=[factor],
                    quantiles=QUANTILES,
                )
                result = engine.evaluate(sub, request)
                row = summarize_factor_result(factor, sub, result, config)
                row["canonical"] = canonical
                q20, q50, q80 = sub[factor].quantile([0.2, 0.5, 0.8]).tolist()
                row["signal_thresholds"] = {
                    "method": "train_pooled_q20_q50_q80",
                    "high": {"entry": float(q80), "exit": float(q50)},
                    "low": {"entry": float(q20), "exit": float(q50)},
                }
                rows.append(row)
            except Exception as exc:  # noqa: BLE001 — 单因子失败不阻断同批其他候选
                print(f"  [warn] {factor} 评估失败：{exc}")
                rows.append({
                    "factor": factor, "canonical": canonical, "mean_rank_ic": None,
                    "icir": None, "ic_win_rate": None, "top_minus_bottom": None,
                    "observation_dates": 0, "significant": "", "rank_ic_by_horizon": {},
                })
        del frame
        gc.collect()
        print(f"  [batch] {min(offset + config.batch_size, len(items))}/{len(items)} factors evaluated")
    return rows
