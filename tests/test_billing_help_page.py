"""RC 与付费规则专门说明页测试（CR-2026-12-24）。"""

from __future__ import annotations

from xml.etree import ElementTree as ET

from quant_research_engine.gui.saas import create_saas_app, membership, payments, rc_pricing


def test_billing_help_ssr_values_from_code_and_rules():
    app = create_saas_app()
    app.config.update(SAAS_DB_URL="", QRE_PAYMENT_ENABLED="0", QRE_MANUAL_PAYMENT_ENABLED="0")
    with app.test_client() as c:
        r = c.get("/saas/billing-help")
        assert r.status_code == 200
        h = r.get_data(as_text=True)
        # 核心说明锚点与公式常量（来自代码）
        assert "RC 算力与付费规则说明" in h
        assert str(rc_pricing.S_REF) in h and str(rc_pricing.RC_MIN) in h
        assert rc_pricing.PRICING_VERSION in h
        for el_id in ('id="rc-t"', 'id="rc-m"', 'id="rc-io"', 'id="rc-tr"', 'id="rc-out"'):
            assert el_id in h
        # 四个商品价格与 PRODUCTS 常量一致
        for sku in ("starter", "advanced", "diamond", "single_full"):
            p = payments.PRODUCTS[sku]
            yuan = f"{p['price_cents'] / 100:.2f}".rstrip("0").rstrip(".")
            assert f"<b>{yuan} 元</b>" in h, sku
        # 关键防误解规则文案
        for kw in (
            "模拟未扣费", "不会扣除 RC 余额", f"{payments.ORDER_TTL_MINUTES} 分钟", "72 小时",
            str(membership.MAX_RANDOM_UNIVERSE), "恢复回测权益", "因子字段数", "不叠加",
            "高档会员尚未到期", "正式全量回测", "联系管理员", "去会员中心核对本人订单与剩余权益",
        ):
            assert kw in h, kw
        # R-UI-001：无灰色小字备注类
        assert 'class="opt"' not in h and "<p class=\"opt\"" not in h


def test_billing_help_entries_and_help_10_sections_intact():
    app = create_saas_app()
    app.config.update(SAAS_DB_URL="", QRE_PAYMENT_ENABLED="0", QRE_MANUAL_PAYMENT_ENABLED="0")
    with app.test_client() as c:
        mem = c.get("/saas/membership").get_data(as_text=True)
        assert 'href="/saas/billing-help"' in mem
        help_h = c.get("/saas/help").get_data(as_text=True)
        assert 'href="/saas/billing-help"' in help_h
        assert help_h.count('class="card help-sec"') == 10  # 原 help 10 节契约不破坏
        board = c.get("/saas/market-boards").get_data(as_text=True)
        assert 'href="/saas/billing-help"' in board  # 更多功能下拉入口
        sm = c.get("/sitemap.xml").get_data(as_text=True)
        ET.fromstring(sm)
        assert "https://www.aguhuice.com/saas/billing-help" in sm


def test_unslop_stylesheet_loaded_after_card_class_contract():
    from pathlib import Path
    base = Path("src/quant_research_engine/gui/saas/templates/base.html").read_text(encoding="utf-8")
    assert base.index("card-class.css") < base.index("saas-unslop.css")
    css = Path("src/quant_research_engine/gui/static/saas-unslop.css").read_text(encoding="utf-8")
    assert ".tbl thead .seg-btn" in css and ".sc-toolbar" in css
    # 不覆盖卡片 24px 圆角与 card-class 冻结合同
    assert "--card-radius" not in css

