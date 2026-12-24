"""指标速查库与详情页（CR-2026-12-24）：基于注册表与 metadata 的只读字段标注、消歧与经典策略双向关联。"""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import quote

from flask import jsonify, redirect, render_template, request

from quant_research_engine.gui.factor_registry import (
    PRICE_BASIS_ZH,
    is_price_scaled,
    load_registry,
)

_CACHE_TTL = 300
_TOKEN_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_MARKET_META: dict[str, tuple[str, str]] = {
    "open": ("元/股（原始价存储，非复权）", "当日开盘价；数据库原始表存未复权价，回测时引擎按所选复权口径换算。"),
    "high": ("元/股（原始价存储，非复权）", "当日最高价；与 open/low/close 配合判断日内振幅与上下影线。"),
    "low": ("元/股（原始价存储，非复权）", "当日最低价；策略中常用于止损位或支撑价条件判断。"),
    "close": ("元/股（原始价存储，非复权）", "当日收盘价；A 股日线信号最常用基准价。原始表含 adj_factor 复权因子，回测信号价格口径以任务设定为准。"),
    "pre_close": ("元/股（原始价存储，非复权）", "前一交易日收盘价（除权除息参考价口径），常用于计算当日涨跌幅 pct_chg。"),
    "vol": ("手（1 手 = 100 股，Tushare 原生口径）", "当日成交量。注意 Tushare 原生 vol 单位为手而非股；换手率等衍生比率已单独作为流动性/换手因子提供。"),
    "amount": ("千元（Tushare 原生口径）", "当日成交金额。Tushare 原生 amount 单位为千元（不是元），做成交额阈值比较时务必按千元换算。"),
}


def _view_from_meta(it: dict[str, Any], group: str, group_label: str, registry: Any) -> dict[str, Any]:
    canonical = str(it.get("canonical") or "")
    column = str(it.get("column") or "")
    table = str(it.get("table") or "")
    re_ = registry.entry(canonical)
    params = dict(re_.params) if re_ is not None and re_.params else {}
    param_text = ", ".join(f"{k}={v}" for k, v in params.items())
    family = re_.family if re_ is not None else None
    fam_obj = (registry._families or {}).get(family) if family else None
    family_zh = getattr(fam_obj, "zh_base", None) if fam_obj is not None else None
    price_basis = (it.get("price_basis") or (re_.price_basis if re_ is not None else None))
    price_basis_zh = PRICE_BASIS_ZH.get(price_basis or "", "") if price_basis else ""
    aliases = []
    for a in (it.get("aliases") or (list(re_.aliases) if re_ is not None else [])):
        s = str(a).strip()
        if s and s != column and s != (it.get("zh") or "") and s not in aliases:
            aliases.append(s)
    display = it.get("display") or {}
    precision = display.get("precision")
    axis = display.get("axis")
    core = bool(getattr(re_, "core", True if not family else False)) if re_ is not None else False
    common = bool(getattr(re_, "common", True)) if re_ is not None else True

    if group == "market" and column in _MARKET_META:
        unit_label, desc = _MARKET_META[column]
        price_basis_zh = "原始行情价（复权因子另存于 adj_factor）" if column in ("open", "high", "low", "close", "pre_close") else "数量/金额字段"
    else:
        pb_note = price_basis_zh or "不适用（非价格输入序列或比值口径）"
        if family and is_price_scaled(family, column):
            unit_label = "价格尺度（与输入价格基准同量纲）"
        else:
            unit_label = "数值/比率指标（非统一货币单位）"
        head = f"{it.get('zh') or column}。所属分类：{group_label}"
        bits = [head]
        if family or family_zh:
            bits.append(f"指标族：{family_zh or family}")
        bits.append(f"输入价格基准：{pb_note}")
        if param_text:
            bits.append(f"计算参数：{param_text}")
        desc = "；".join(bits) + "。"
        if group in ("alpha101", "alpha191"):
            desc += "量价合成因子，具体截面/时序算子由因子计算库统一实现；策略回测与自然语言入口直接引用其列名或中文名。"
        elif group in ("pit_financial", "value", "growth", "quality", "size"):
            desc += "基本面/财务估值类字段；其中财务面板字段在回测中按披露时点（PIT）对齐，避免使用当时尚未公布的前视数据。"
        elif param_text:
            desc += "括号内数字为计算窗口或阈值参数，单位通常为交易日。"

    yaml_example = f'entry: "{column} > {column}.shift(5)"  # 示例：当前值高于 5 个交易日前，可按策略逻辑改写'
    return {
        "key": canonical,
        "canonical": canonical,
        "url": "/saas/factors/" + quote(canonical, safe=""),
        "column": column,
        "table": table,
        "zh": str(it.get("zh") or column),
        "group": group,
        "group_label": group_label,
        "category": it.get("category") or (re_.category if re_ is not None else None) or group,
        "price_basis": price_basis,
        "price_basis_zh": price_basis_zh or ("原始行情字段" if group == "market" else "非价格输入/比值口径"),
        "unit_label": unit_label,
        "precision": precision,
        "axis": axis,
        "params": params,
        "param_text": param_text or "无显式窗口参数",
        "family": family,
        "family_zh": family_zh,
        "description": desc,
        "yaml_example": yaml_example,
        "aliases": aliases[:12],
        "alias_text": "、".join(aliases[:8]) if aliases else "—",
        "common": common,
        "core": core,
        "search_text": " ".join([str(it.get("zh") or column), column, canonical] + [str(a) for a in aliases]).lower(),
        "variants": [],
    }


def build_catalog(app) -> dict[str, Any]:
    cache = app.extensions.get("indicator_catalog_cache")
    now = time.time()
    if cache and now - cache[0] < _CACHE_TTL:
        return cache[1]
    from .app import _load_saas_metadata

    metadata = _load_saas_metadata(app) or {}
    registry = load_registry()
    groups_meta = metadata.get("factors") or []
    items: list[dict[str, Any]] = []
    by_canonical: dict[str, dict[str, Any]] = {}
    by_column: dict[str, list[dict[str, Any]]] = {}
    categories: list[dict[str, Any]] = []

    for g in groups_meta:
        glabel = str(g.get("label") or g.get("group") or "其他")
        for it in (g.get("items") or []):
            v = _view_from_meta(it, str(g.get("group") or ""), glabel, registry)
            if v["key"] in by_canonical:
                continue
            by_canonical[v["key"]] = v
            by_column.setdefault(v["column"], []).append(v)
            items.append(v)
        categories.append({"group": str(g.get("group") or ""), "label": glabel, "count": len(g.get("items") or [])})

    # 若 metadata 文件缺失，回退注册表全集（不含行情分组标签时走 category）
    if not items:
        for e in list(registry.entries.values()) + list(getattr(registry, "_market_fields", {}).values()):
            v = _view_from_meta({
                "canonical": e.canonical, "column": e.column, "table": e.table,
                "zh": e.zh, "price_basis": e.price_basis, "aliases": list(e.aliases),
            }, e.category or "factor", e.category or "其他因子", registry)
            by_canonical[v["key"]] = v
            by_column.setdefault(v["column"], []).append(v)
            items.append(v)

    # 同名变体互链
    for col, views in by_column.items():
        for v in views:
            v["variants"] = [
                {"url": o["url"], "zh": o["zh"], "price_basis_zh": o["price_basis_zh"], "canonical": o["canonical"]}
                for o in views if o["key"] != v["key"]
            ]

    # 默认 token 映射：同一 column 多变体优先 close（或 None）核心/常用口径
    def _pref(v: dict[str, Any]):
        pb_rank = 0 if v["price_basis"] in (None, "close") else (2 if v["price_basis"] == "average_price" else 3)
        return (0 if v["core"] else 1, pb_rank, 0 if v["common"] else 1, v["canonical"])

    token_to_canonical: dict[str, str] = {}
    for col, views in sorted(by_column.items()):
        ordered = sorted(views, key=_pref)
        token_to_canonical[col] = ordered[0]["key"]
        for v in ordered:
            for al in v["aliases"]:
                if _IDENT_RE.fullmatch(al) and len(al) >= 2 and al not in token_to_canonical:
                    token_to_canonical[al] = v["key"]

    items.sort(key=lambda v: (0 if v["core"] else (1 if v["common"] else 2), v["group_label"], v["column"], v["canonical"]))
    cat = {
        "items": items,
        "by_canonical": by_canonical,
        "by_column": by_column,
        "token_to_canonical": token_to_canonical,
        "categories": categories,
    }
    app.extensions["indicator_catalog_cache"] = (now, cat)
    return cat


def canonicals_from_yaml(yaml_text: str, token_to_canonical: dict[str, str]) -> list[str]:
    """精确标识符 token 提取与目录映射交集（不误配 ema_500 之类前缀子串）。"""
    toks = set(_TOKEN_RE.findall(yaml_text or ""))
    canons = {token_to_canonical[t] for t in toks if t in token_to_canonical}
    return sorted(canons)


def indicator_sitemap_urls(app) -> list[str]:
    cat = build_catalog(app)
    return ["https://www.aguhuice.com/saas/factors/" + quote(v["key"], safe="") for v in cat["items"]]


def register_indicator_routes(app) -> None:
    def _classic_refs(cat: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        cache = app.extensions.get("indicator_strategy_cache")
        now = time.time()
        if cache and now - cache[0] < _CACHE_TTL:
            return cache[1]
        refs: dict[str, list[dict[str, Any]]] = {}
        loader = app.extensions.get("showcase_items_loader")
        if loader is not None:
            try:
                items = loader() or []
            except Exception:
                # DB 不可用时页面主体目录仍可渲染，关联区降级为空列表
                items = []
            fmap = app.extensions.get("showcase_strategy_canonicals") or {}
            for it in items:
                jid = int(it["job_id"])
                for can in fmap.get(jid, []) or []:
                    refs.setdefault(can, []).append({
                        "job_id": jid,
                        "title": it.get("title") or f"任务 {jid}",
                        "total_return": it.get("total_return"),
                        "excess_return": it.get("excess_return"),
                    })
        app.extensions["indicator_strategy_cache"] = (now, refs)
        return refs

    @app.get("/api/saas/indicators/peek")
    def api_indicator_peek():
        """供指标速查页悬浮预览窗使用的只读 JSON（正文与 SSR 独立详情页同源）。"""
        cat = build_catalog(app)
        key = (request.args.get("key") or "").strip()
        if not key or len(key) > 180:
            return jsonify({"ok": False, "error": "缺少或非法的指标 key"}), 400
        v = cat["by_canonical"].get(key)
        if v is None and key in cat["by_column"] and len(cat["by_column"][key]) == 1:
            v = cat["by_column"][key][0]
        if v is not None:
            refs = _classic_refs(cat).get(v["key"], [])
            related = [
                {"zh": o["zh"], "column": o["column"], "key": o["key"], "url": o["url"]}
                for o in cat["items"] if o["group"] == v["group"] and o["key"] != v["key"]
            ][:8]
            return jsonify({
                "ok": True, "kind": "detail", "item": v, "refs": refs, "related": related,
            })
        variants = cat["by_column"].get(key)
        if variants:
            return jsonify({
                "ok": True, "kind": "ambiguous", "column": variants[0]["column"],
                "variants": [
                    {"key": o["key"], "url": o["url"], "zh": o["zh"],
                     "price_basis_zh": o["price_basis_zh"], "canonical": o["canonical"]}
                    for o in variants
                ],
            })
        return jsonify({"ok": False, "error": "未找到该指标"}), 404

    @app.get("/saas/factors")
    def indicator_library_page():
        cat = build_catalog(app)
        return render_template(
            "indicator_library.html",
            items=cat["items"],
            categories=cat["categories"],
            total=len(cat["items"]),
        )

    @app.get("/saas/factors/<path:key>")
    def indicator_detail_page(key: str):
        cat = build_catalog(app)
        key = key.strip()
        if not key or len(key) > 180:
            return render_template("indicator_detail.html", v=None, ambiguous=None, refs=[], not_found=True), 404
        v = cat["by_canonical"].get(key)
        if v is not None:
            all_refs = _classic_refs(cat)
            related = [o for o in cat["items"] if o["group"] == v["group"] and o["key"] != v["key"]][:8]
            return render_template(
                "indicator_detail.html",
                v=v, ambiguous=None, not_found=False,
                refs=all_refs.get(v["key"], []), related=related,
            )
        variants = cat["by_column"].get(key)
        if variants:
            if len(variants) == 1:
                return redirect(variants[0]["url"], code=301)
            return render_template(
                "indicator_detail.html",
                v=None, ambiguous=variants, not_found=False, refs=[], related=[],
            ), 200
        return render_template("indicator_detail.html", v=None, ambiguous=None, refs=[], related=[], not_found=True), 404
