"""RC 算力与付费规则专门说明页（CR-2026-12-24）：数值直接引用代码常量与运行时策略，不改任何计费。"""

from __future__ import annotations

from typing import Any

from flask import render_template

from . import membership, payments, rc_pricing


def _price_yuan(price_cents: int) -> str:
    return f"{price_cents / 100:.2f}".rstrip("0").rstrip(".")


def _runtime_policies(app, engine: Any, tiers: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    from .app import _get_policy

    out: dict[str, dict[str, Any]] = {}
    for t in tiers:
        if engine is None:
            out[t] = membership.default_policy(t)
            continue
        try:
            out[t] = _get_policy(app, engine, t)
        except Exception:
            # 策略表暂不可达时回退角色默认常量展示，公开说明页不因 DB 抖动不可用
            out[t] = membership.default_policy(t)
    return out


def build_context(app) -> dict[str, Any]:
    engine = None
    try:
        from .app import _get_engine
        engine = _get_engine(app)
    except Exception:
        # 纯模板测试或独立预览未配置数据库时允许用默认策略渲染公开说明页
        engine = None

    product_order = ("starter", "advanced", "diamond", "single_full")
    products = []
    for sku in product_order:
        p = payments.PRODUCTS[sku]
        products.append({
            "sku": sku, "name": p["name"], "price_yuan": _price_yuan(int(p["price_cents"])),
            "days": int(p.get("days") or 0), "available": bool(p.get("available", True)),
        })

    tier_keys = ("guest", "member", "starter", "advanced", "diamond")
    policies = _runtime_policies(app, engine, tier_keys)
    tiers = []
    for t in tier_keys:
        pol = policies[t]
        tiers.append({
            "tier": t,
            "label": membership.TIER_LABELS.get(t, t),
            "max_codes": int(pol.get("max_codes") or 0),
            "max_days": int(pol.get("max_days") or 0),
            "max_factor_fields": int(pol.get("max_factor_fields") or 0),
            "max_factor_tables": int(pol.get("max_factor_tables") or 0),
            "daily_full_limit": int(pol.get("daily_full_limit") or 0),
            "max_nav_trackings": int(pol.get("max_nav_trackings") or 0),
            "max_compare_jobs": int(pol.get("max_compare_jobs") or 0),
        })

    access = payments.payment_access(app, None)
    cfg_terms = app.config.get("QRE_PAYMENT_TERMS_VERSION", "2026-12-16")
    return {
        "products": products,
        "tiers": tiers,
        "s_ref": rc_pricing.S_REF,
        "rc_min": rc_pricing.RC_MIN,
        "rc_version": rc_pricing.PRICING_VERSION,
        "order_ttl": payments.ORDER_TTL_MINUTES,
        "max_random": membership.MAX_RANDOM_UNIVERSE,
        "terms_version": str(cfg_terms or "2026-12-16"),
        "access": {
            "enabled": bool(access["enabled"]),
            "native_configured": bool(access["native_configured"]),
            "manual_enabled": bool(access["manual_enabled"]),
            "manual_qr_configured": bool(access["manual_qr_configured"]),
        },
    }


def register_billing_help_routes(app) -> None:
    @app.get("/saas/billing-help")
    def billing_help_page():
        return render_template("billing_help.html", **build_context(app))
