from quant_research_engine.gui.saas import create_saas_app


def test_membership_center_page_and_navigation():
    client = create_saas_app().test_client()
    response = client.get('/saas/membership')
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    for marker in ('会员中心', '当前权益', '订单记录', '尚未开放购买', '每支付周期30次'):
        assert marker in text
    from pathlib import Path
    base = Path('src/quant_research_engine/gui/saas/templates/base.html').read_text(encoding='utf-8')
    assert 'href="/saas/membership"' in base


def test_membership_center_has_scoped_purchase_and_payment_flow():
    client = create_saas_app().test_client()
    text = client.get('/saas/membership').get_data(as_text=True)
    for marker in (
        'data-sku="starter"', 'data-sku="single_full"', 'id="purchase-dialog"',
        'id="payment-qr"', 'id="payment-countdown"', 'id="accept-terms"',
        '/query-payment', '/close', '开始回测', '服务协议', '退款规则',
    ):
        assert marker in text
    assert 'qr_code_data_uri' in text
    assert 'can_purchase' in text


def test_simulated_success_uses_same_completion_path_as_native_poll():
    from pathlib import Path
    text = Path('src/quant_research_engine/gui/saas/templates/membership.html').read_text()
    assert 'function completePaymentOrder()' in text
    simulate = text.split("document.getElementById('btn-simulate-pay')", 1)[1]
    assert 'completePaymentOrder()' in simulate


def test_paid_beta_schema_is_rebuildable():
    from pathlib import Path
    schema = Path('deploy/saas/cloud_schema.sql').read_text()
    for marker in (
        'CREATE TABLE IF NOT EXISTS refunds', 'channel_refund_id TEXT',
        'ADD COLUMN IF NOT EXISTS terms_version TEXT',
        'ADD COLUMN IF NOT EXISTS accepted_terms_at TIMESTAMPTZ',
        'ADD COLUMN IF NOT EXISTS payment_code_url TEXT',
        'GRANT SELECT,INSERT,UPDATE,DELETE ON refunds',
    ):
        assert marker in schema


def test_guest_copy_matches_one_symbol_five_year_policy():
    from pathlib import Path
    root = Path('src/quant_research_engine/gui/saas/templates')
    for name in ('base.html', 'login.html', 'new.html', 'feedback.html', '_membership_benefits.html'):
        text = (root / name).read_text()
        assert '回测次数与历史区间不限' not in text, name
        assert '注册会员可解锁：全部功能' not in text, name
    assert '最多 1 只股票、近 5 年' in (root / 'base.html').read_text()


def test_order_history_supports_resume_refund_and_restore_actions():
    from pathlib import Path
    text = Path('src/quant_research_engine/gui/saas/templates/membership.html').read_text()
    for marker in (
        'data-order-action="resume"', 'data-order-action="refund"',
        'data-order-action="restore"', 'function resumePendingOrder',
        'function runOrderAction', "'/restore-single-run'", "'/simulate-refund'",
    ):
        assert marker in text


def test_membership_unauthorized_state_is_human_readable():
    from pathlib import Path
    text = Path('src/quant_research_engine/gui/saas/templates/membership.html').read_text()
    assert 'function membershipError' in text
    assert "e.message==='unauthorized'?'请先登录'" in text
