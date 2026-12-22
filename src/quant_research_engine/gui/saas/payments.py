"""会员订单与模拟支付 HTTP；真实渠道在后续接入。"""

from __future__ import annotations

import base64
import io
import secrets
from typing import Any

from flask import current_app, jsonify, request
from sqlalchemy import text

PRODUCTS = {
    "starter": {"tier": "starter", "name": "初级会员", "price_cents": 2990, "days": 30},
    "advanced": {"tier": "advanced", "name": "高级会员", "price_cents": 6990, "days": 30},
    "diamond": {"tier": "diamond", "name": "钻石会员", "price_cents": 19900, "days": 30},
    "single_full": {"tier": "single_full", "name": "单次全期全量回测",
                    "price_cents": 990, "days": 0, "available": True},
}


def _engine():
    from .app import _get_engine
    return _get_engine(current_app)


ORDER_TTL_MINUTES = 30


def _allowed_user_ids(app) -> set[int] | None:
    from .app import _cfg
    raw = str(_cfg(app, "QRE_PAYMENT_ALLOWED_USER_IDS", "") or "").strip()
    if raw == "*":
        return None
    result = set()
    for part in raw.split(","):
        try:
            result.add(int(part.strip()))
        except (TypeError, ValueError):
            continue
    return result


def _manual_qr_url(app) -> str:
    from .app import _cfg
    url = str(_cfg(app, "QRE_MANUAL_PAYMENT_QR_URL", "") or "").strip()
    low = url.lower()
    if low.startswith(("javascript:", "vbscript:", "data:text/html")):
        return ""
    return url


def _manual_pay_view(order, qr_url: str) -> dict[str, Any]:
    return {
        "qr_url": qr_url or None,
        "reference_hint": str(order["id"])[-8:],
        "review_submitted": order.get("review_submitted_at") is not None if hasattr(order, "get") else False,
        "payer_ref": order["payer_ref"] if "payer_ref" in order else None,
        "payer_note": order["payer_note"] if "payer_note" in order else None,
    }


def payment_access(app, uid: int | None) -> dict[str, Any]:
    """支付唯一灰度口径；默认关闭，显式 * 才代表全部登录用户。"""
    from .app import _cfg
    from .wechat_native import NativeConfig
    enabled = str(_cfg(app, "QRE_PAYMENT_ENABLED", "0") or "0") == "1"
    allowed_ids = _allowed_user_ids(app)
    allowed = uid is not None and (allowed_ids is None or uid in allowed_ids)
    return {
        "enabled": enabled,
        "allowed": allowed,
        "can_purchase": enabled and allowed,
        "native_configured": NativeConfig.from_env() is not None,
        "manual_enabled": str(_cfg(app, "QRE_MANUAL_PAYMENT_ENABLED", "0") or "0") == "1",
        "manual_qr_configured": bool(_manual_qr_url(app)),
        "scope": "all" if allowed_ids is None else "allowlist",
        "allowed_users": len(allowed_ids or set()),
    }


def payment_console_view(app) -> dict[str, Any]:
    access = payment_access(app, None)
    return {key: access[key] for key in ("enabled", "allowed_users", "scope", "native_configured")}


def make_qr_code_data_uri(code_url: str) -> str:
    import qrcode
    import qrcode.image.svg
    image = qrcode.make(code_url, image_factory=qrcode.image.svg.SvgPathImage)
    buffer = io.BytesIO()
    image.save(buffer)
    return "data:image/svg+xml;base64," + base64.b64encode(buffer.getvalue()).decode()


_PAYMENT_TABLES_READY: set[int] = set()


def ensure_payment_tables(engine) -> None:
    key = id(engine)
    if key in _PAYMENT_TABLES_READY:
        return
    with engine.begin() as conn:
        required = conn.execute(text(
            "SELECT count(*) FROM information_schema.tables WHERE table_name IN "
            "('membership_orders','membership_entitlements','payment_events','refunds')"
        )).scalar_one()
        if required == 4:
            _PAYMENT_TABLES_READY.add(key)
            return
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS membership_orders (
                id TEXT PRIMARY KEY,user_id BIGINT NOT NULL REFERENCES users(id),
                sku TEXT NOT NULL,price_cents INT NOT NULL,days INT NOT NULL,
                status TEXT NOT NULL,channel TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                paid_at TIMESTAMPTZ,fulfilled_at TIMESTAMPTZ,expires_at TIMESTAMPTZ,
                closed_at TIMESTAMPTZ)
        """))
        conn.execute(text("ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS closed_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS terms_version TEXT"))
        conn.execute(text("ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS accepted_terms_at TIMESTAMPTZ"))
        conn.execute(text("ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS payment_code_url TEXT"))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS payment_events (
                id BIGSERIAL PRIMARY KEY,order_id TEXT NOT NULL REFERENCES membership_orders(id),
                event_type TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                channel_event_id TEXT,UNIQUE(order_id,event_type))
        """))
        conn.execute(text("ALTER TABLE payment_events ADD COLUMN IF NOT EXISTS channel_event_id TEXT"))
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_payment_events_channel_event "
            "ON payment_events(channel_event_id) WHERE channel_event_id IS NOT NULL"
        ))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS payment_reconciliation_issues (
                id BIGSERIAL PRIMARY KEY,order_id TEXT NOT NULL REFERENCES membership_orders(id),
                issue_type TEXT NOT NULL,detail TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                resolved_at TIMESTAMPTZ,UNIQUE(order_id,issue_type))
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS refunds (
                id TEXT PRIMARY KEY,order_id TEXT NOT NULL UNIQUE REFERENCES membership_orders(id),
                channel_refund_id TEXT,amount_cents INT NOT NULL,status TEXT NOT NULL,
                reason TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                completed_at TIMESTAMPTZ)
        """))
        ensure_single_run_schema(conn)
        _PAYMENT_TABLES_READY.add(key)


def ensure_single_run_schema(conn) -> None:
    """仅在列缺失时 ALTER，避免生产应用账号重复触碰 postgres 自有表。"""
    rows = conn.execute(text(
        "SELECT table_name,column_name,is_nullable FROM information_schema.columns "
        "WHERE table_name IN ('membership_entitlements','jobs') AND column_name IN "
        "('ends_at','consumed_at','consumed_job_id','entitlement_order_id')"
    )).all()
    existing = {(row.table_name, row.column_name): row.is_nullable for row in rows}
    if existing.get(("membership_entitlements", "ends_at")) == "NO":
        conn.execute(text("ALTER TABLE membership_entitlements ALTER COLUMN ends_at DROP NOT NULL"))
    for table, column, definition in (
        ("membership_entitlements", "consumed_at", "TIMESTAMPTZ"),
        ("membership_entitlements", "consumed_job_id", "BIGINT"),
        ("jobs", "entitlement_order_id", "TEXT"),
    ):
        if (table, column) not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))


def single_run_balance(conn, uid: int) -> dict[str, int]:
    row = conn.execute(text(
        "SELECT count(*) FILTER (WHERE status='active') AS remaining,"
        "count(*) FILTER (WHERE status='consumed') AS consumed "
        "FROM membership_entitlements WHERE user_id=:uid AND tier='single_full'"
    ), {"uid": uid}).mappings().one()
    return {"remaining": int(row["remaining"]), "consumed": int(row["consumed"])}


def expire_due_orders(engine) -> int:
    """将超过支付时限的 pending 订单置为 expired；重复执行不新增事件。"""
    with engine.begin() as conn:
        rows = conn.execute(text(
            "SELECT id FROM membership_orders WHERE status='pending' "
            "AND NOT (channel='manual' AND review_submitted_at IS NOT NULL) "
            "AND COALESCE(expires_at,created_at + make_interval(mins=>:ttl))<=now() FOR UPDATE"
        ), {"ttl": ORDER_TTL_MINUTES}).all()
        if not rows:
            return 0
        ids = [row[0] for row in rows]
        conn.execute(text(
            "UPDATE membership_orders SET status='expired' WHERE id=ANY(:ids)"
        ), {"ids": ids})
        conn.execute(text(
            "INSERT INTO payment_events (order_id,event_type) "
            "SELECT id,'expired' FROM membership_orders WHERE id=ANY(:ids) ON CONFLICT DO NOTHING"
        ), {"ids": ids})
        return len(ids)


def _record_reconciliation_issue(engine, order_id: str, issue_type: str) -> None:
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO payment_reconciliation_issues (order_id,issue_type,detail) "
            "VALUES (:id,:kind,:detail) ON CONFLICT (order_id,issue_type) DO UPDATE SET "
            "detail=EXCLUDED.detail,created_at=now(),resolved_at=NULL"
        ), {"id": order_id, "kind": issue_type, "detail": issue_type})


def reconcile_native_orders(engine, client, *, limit: int = 100) -> dict[str, Any]:
    """管理员主动查单对账；仅真实 SUCCESS 且商户/金额匹配才履约。"""
    with engine.connect() as conn:
        orders = conn.execute(text(
            "SELECT * FROM membership_orders WHERE channel='native' "
            "AND status IN ('pending','paid','fulfilled') "
            "ORDER BY created_at DESC LIMIT :limit"
        ), {"limit": limit}).mappings().all()
    recovered = 0
    issues = 0
    for row in orders:
        order = dict(row)
        try:
            paid = client.query_order(order["id"])
        except Exception:
            # 渠道异常只进入异常队列，不改变本地订单或权益。
            _record_reconciliation_issue(engine, order["id"], "channel_error")
            issues += 1
            continue
        if paid.get("trade_state") != "SUCCESS":
            continue
        if paid.get("mchid") != client.config.mchid or (paid.get("amount") or {}).get("total") != order["price_cents"]:
            _record_reconciliation_issue(engine, order["id"], "amount_or_mchid_mismatch")
            issues += 1
            continue
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE payment_reconciliation_issues SET resolved_at=now() "
                "WHERE order_id=:id AND resolved_at IS NULL"
            ), {"id": order["id"]})
        if order["status"] in ("pending", "paid"):
            fulfill_order(engine, order["id"])
            recovered += 1
    return {"ok": True, "checked": len(orders), "recovered": recovered, "issues": issues}


def fulfill_order(engine, order_id: str, uid: int | None = None, *, connection=None) -> dict[str, Any] | None:
    """支付成功后的幂等履约；可复用外层事务保证人工建单与发权益原子性。"""
    from contextlib import nullcontext

    context = nullcontext(connection) if connection is not None else engine.begin()
    with context as conn:
        condition = "id=:id" + (" AND user_id=:uid" if uid is not None else "")
        params = {"id": order_id}
        if uid is not None:
            params["uid"] = uid
        order = conn.execute(text(
            f"SELECT * FROM membership_orders WHERE {condition} FOR UPDATE"
        ), params).mappings().first()
        if order is None:
            return None
        if order["status"] == "fulfilled":
            return dict(order)
        if order["status"] not in {"paid", "pending"}:
            raise ValueError("订单当前不可履约")
        product = PRODUCTS[order["sku"]]
        expiry = None
        if order["sku"] != "single_full":
            current = conn.execute(text(
                "SELECT tier,member_expire_at FROM users WHERE id=:uid FOR UPDATE"
            ), {"uid": order["user_id"]}).mappings().one()
            ranks = {"member": 0, "paid": 1, "starter": 2, "advanced": 3, "diamond": 4}
            active_paid = current["member_expire_at"] is not None and conn.execute(
                text("SELECT :expiry > now()"), {"expiry": current["member_expire_at"]}
            ).scalar_one()
            if active_paid and ranks.get(current["tier"], 0) > ranks[product["tier"]]:
                raise ValueError("当前高档会员尚未到期，不能购买低档会员覆盖")
            expiry = conn.execute(text(
                "SELECT (CASE WHEN :same_tier AND member_expire_at>now() "
                "THEN member_expire_at ELSE now() END + make_interval(days=>:days)) "
                "FROM users WHERE id=:uid"
            ), {"same_tier": current["tier"] == product["tier"],
                "days": product["days"], "uid": order["user_id"]}).scalar_one()
            conn.execute(text(
                "UPDATE users SET tier=:tier,member_since=CASE WHEN tier IN "
                "('starter','advanced','diamond') AND member_expire_at>now() "
                "THEN member_since ELSE now() END,member_expire_at=:expiry WHERE id=:uid"
            ), {"tier": product["tier"], "expiry": expiry, "uid": order["user_id"]})
        conn.execute(text(
            "UPDATE membership_orders SET status='fulfilled',paid_at=COALESCE(paid_at,now()),"
            "fulfilled_at=now() WHERE id=:id"
        ), {"id": order_id})
        conn.execute(text(
            "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'paid'),(:id,'fulfilled') "
            "ON CONFLICT DO NOTHING"
        ), {"id": order_id})
        conn.execute(text(
            "INSERT INTO membership_entitlements (order_id,user_id,tier,starts_at,ends_at,status) "
            "VALUES (:id,:uid,:tier,now(),:expiry,'active') ON CONFLICT (order_id) DO NOTHING"
        ), {"id": order_id, "uid": order["user_id"], "tier": product["tier"], "expiry": expiry})
        return dict(conn.execute(text(
            "SELECT * FROM membership_orders WHERE id=:id"
        ), {"id": order_id}).mappings().one())


def _reject_refund_after_usage(conn, order) -> bool:
    if order["sku"] == "single_full":
        return False
    return conn.execute(text(
        "SELECT 1 FROM jobs j JOIN membership_entitlements e ON e.order_id=:oid "
        "WHERE j.user_id=:uid AND j.kind='full' AND j.created_at>=e.starts_at LIMIT 1"
    ), {"oid": order["id"], "uid": order["user_id"]}).first() is not None


def _revoke_entitlement_and_restore_membership(conn, order) -> None:
    """撤销本单后按其他仍有效的会员权益恢复，不错误截断续费订单。"""
    conn.execute(text(
        "UPDATE membership_entitlements SET status='revoked',revoked_at=now(),revoke_reason='refunded' "
        "WHERE order_id=:id AND status IN ('active','refund_pending')"
    ), {"id": order["id"]})
    if order["sku"] == "single_full":
        return
    remaining = conn.execute(text(
        "SELECT tier,ends_at FROM membership_entitlements "
        "WHERE user_id=:uid AND status='active' AND tier<>'single_full' "
        "AND ends_at>now() ORDER BY ends_at DESC,id DESC LIMIT 1"
    ), {"uid": order["user_id"]}).mappings().first()
    if remaining is None:
        conn.execute(text(
            "UPDATE users SET tier='member',member_expire_at=now() WHERE id=:uid"
        ), {"uid": order["user_id"]})
    else:
        conn.execute(text(
            "UPDATE users SET tier=:tier,member_expire_at=:expiry WHERE id=:uid"
        ), {"uid": order["user_id"], "tier": remaining["tier"], "expiry": remaining["ends_at"]})


def register_payment_routes(app) -> None:
    @app.get("/api/saas/membership/products")
    def membership_products():
        from .app import _current_user_id
        uid = _current_user_id(app, _engine())
        access = payment_access(app, uid)
        products = [{"sku": sku, **value,
                     "can_purchase": access["can_purchase"] and value.get("available", True)}
                    for sku, value in PRODUCTS.items()]
        public_access = {key: access[key] for key in (
            "enabled", "can_purchase", "native_configured", "manual_enabled", "manual_qr_configured")}
        return jsonify({"ok": True, "products": products, "payment": public_access})

    @app.post("/api/saas/membership/orders")
    def create_order():
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        access = payment_access(app, uid)
        if not access["can_purchase"]:
            code = "payment_disabled" if not access["enabled"] else "payment_not_allowed"
            message = "支付尚未开放" if not access["enabled"] else "当前账号不在付费内测范围"
            return jsonify({"ok": False, "error": message, "code": code}), 403
        from .app import _cfg
        payload = request.get_json(silent=True) or {}
        sku = str(payload.get("sku") or "")
        product = PRODUCTS.get(sku)
        if product is None:
            return jsonify({"ok": False, "error": "会员商品不存在"}), 400
        if not product.get("available", True):
            return jsonify({"ok": False, "error": "该单次项目尚未开放购买"}), 403
        terms_version = str(_cfg(app, "QRE_PAYMENT_TERMS_VERSION", "2026-12-16") or "")
        if terms_version and payload.get("accepted_terms") is not True:
            return jsonify({"ok": False, "error": "请先阅读并同意服务协议与退款规则",
                            "code": "terms_required", "terms_version": terms_version}), 400
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        order_id = "qre_" + secrets.token_urlsafe(18)
        from .wechat_native import NativeClient, NativeConfig
        native_config = NativeConfig.from_env()
        manual_enabled = str(_cfg(app, "QRE_MANUAL_PAYMENT_ENABLED", "0") or "0") == "1"
        manual_qr = _manual_qr_url(app)
        want_manual = str(payload.get("channel") or "") == "manual" or (
            native_config is None and manual_enabled)
        if want_manual and not manual_enabled:
            return jsonify({"ok": False, "error": "人工收款渠道尚未开放",
                            "code": "manual_payment_disabled"}), 503
        if want_manual and not manual_qr:
            return jsonify({"ok": False, "error": "人工收款码尚未配置，请稍后或联系管理员",
                            "code": "manual_qr_unconfigured"}), 503
        if native_config is None and not want_manual and not app.config.get("SAAS_PAYMENT_SIMULATOR"):
            return jsonify({"ok": False, "error": "支付渠道未配置，请使用人工收款履约",
                            "code": "payment_channel_unavailable"}), 503
        channel = "manual" if want_manual else ("native" if native_config is not None else "simulator")
        if channel == "manual":
            with engine.connect() as conn:
                pending_row = conn.execute(text(
                    "SELECT * FROM membership_orders WHERE user_id=:uid AND sku=:sku "
                    "AND channel='manual' AND status='pending' "
                    "AND COALESCE(expires_at, created_at + interval '30 minutes') > now() "
                    "ORDER BY created_at DESC LIMIT 1"
                ), {"uid": uid, "sku": sku}).mappings().first()
            if pending_row is not None:
                return jsonify({"ok": True, "order": dict(pending_row), "channel": "manual",
                                "manual_pay": _manual_pay_view(pending_row, manual_qr),
                                "code_url": None, "qr_code_data_uri": None, "deduped": True})
        created_row = None
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO membership_orders (id,user_id,sku,price_cents,days,status,channel,expires_at,"
                "terms_version,accepted_terms_at) "
                "VALUES (:id,:uid,:sku,:price,:days,'pending',:channel,"
                "now()+make_interval(mins=>:ttl),:terms,CASE WHEN :accepted THEN now() ELSE NULL END)"),
                {"id": order_id, "uid": uid, "sku": sku, "channel": channel,
                 "price": product["price_cents"], "days": product["days"], "ttl": ORDER_TTL_MINUTES,
                 "terms": terms_version or None, "accepted": bool(terms_version)})
        if channel == "manual":
            with engine.connect() as conn:
                created_row = conn.execute(text(
                    "SELECT * FROM membership_orders WHERE id=:id"
                ), {"id": order_id}).mappings().one()
            return jsonify({"ok": True, "order": dict(created_row), "channel": "manual",
                            "manual_pay": _manual_pay_view(created_row, manual_qr),
                            "code_url": None, "qr_code_data_uri": None}), 201
        code_url = None
        if native_config is not None:
            try:
                code_url = NativeClient(native_config).create_order(
                    order_id=order_id, description=product["name"], price_cents=product["price_cents"],
                )
            except Exception:
                # 渠道下单失败：关闭本地 pending，避免留下可继续支付的孤儿单。
                with engine.begin() as conn:
                    conn.execute(text(
                        "UPDATE membership_orders SET status='closed',closed_at=now() "
                        "WHERE id=:id AND status='pending'"
                    ), {"id": order_id})
                    conn.execute(text(
                        "INSERT INTO payment_events (order_id,event_type) "
                        "VALUES (:id,'channel_order_failed') ON CONFLICT DO NOTHING"
                    ), {"id": order_id})
                return jsonify({"ok": False, "error": "支付渠道下单失败，请稍后重新创建订单"}), 502
        qr_code_data_uri = None
        if code_url:
            with engine.begin() as conn:
                conn.execute(text(
                    "UPDATE membership_orders SET payment_code_url=:url WHERE id=:id"
                ), {"url": code_url, "id": order_id})
            qr_code_data_uri = make_qr_code_data_uri(code_url)
        return jsonify({"ok": True, "order": {"id": order_id, "status": "pending", **product},
                        "channel": channel, "code_url": code_url,
                        "qr_code_data_uri": qr_code_data_uri}), 201

    def load_order(conn, order_id: str, uid: int):
        return conn.execute(text(
            "SELECT * FROM membership_orders WHERE id=:id AND user_id=:uid"
        ), {"id": order_id, "uid": uid}).mappings().first()

    @app.get("/api/saas/membership/orders")
    def order_list():
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        with engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT o.*,EXISTS (SELECT 1 FROM membership_entitlements e "
                "JOIN jobs j ON j.id=e.consumed_job_id AND j.user_id=o.user_id "
                "WHERE e.order_id=o.id AND e.status='consumed' "
                "AND j.status IN ('failed','canceled','expired')) AS can_restore_single "
                "FROM membership_orders o WHERE o.user_id=:uid ORDER BY o.created_at DESC LIMIT 50"
            ), {"uid": uid}).mappings().all()
        return jsonify({"ok": True, "orders": [dict(row) for row in rows]})

    @app.get("/api/saas/membership/orders/<order_id>")
    def order_detail(order_id: str):
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        with engine.connect() as conn:
            order = load_order(conn, order_id, uid)
        if order is None:
            return jsonify({"ok": False, "error": "订单不存在"}), 404
        qr = None
        if order["status"] == "pending" and order.get("payment_code_url"):
            qr = make_qr_code_data_uri(order["payment_code_url"])
        manual_pay = (_manual_pay_view(order, _manual_qr_url(app))
                      if order["channel"] == "manual" else None)
        return jsonify({"ok": True, "order": dict(order), "qr_code_data_uri": qr, "manual_pay": manual_pay})

    @app.post("/api/saas/membership/orders/<order_id>/simulate-pay")
    def simulate_pay(order_id: str):
        from .app import _current_user_id
        if not app.config.get("SAAS_PAYMENT_SIMULATOR"):
            return jsonify({"ok": False, "error": "模拟支付未启用"}), 404
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        with engine.connect() as conn:
            existing = load_order(conn, order_id, uid)
        if existing is None:
            return jsonify({"ok": False, "error": "订单不存在"}), 404
        if existing["channel"] == "manual":
            return jsonify({"ok": False, "error": "人工收款订单必须由管理员核对后确认，不支持模拟支付"}), 403
        if existing["status"] == "fulfilled":
            return jsonify({"ok": True, "order": dict(existing), "deduped": True})
        if existing["status"] != "pending":
            return jsonify({"ok": False, "error": "订单当前不可支付"}), 409
        order = fulfill_order(engine, order_id, uid)
        return jsonify({"ok": True, "order": order, "simulated": True})

    @app.post("/api/saas/membership/payments/wechat/notify")
    def wechat_notify():
        from .wechat_native import NativeClient, NativeConfig
        config = NativeConfig.from_env()
        if config is None:
            return jsonify({"ok": False, "error": "支付渠道未配置"}), 404
        engine = _engine()
        ensure_payment_tables(engine)
        try:
            paid = NativeClient(config).verify_callback(request.get_data(), request.headers)
        except Exception:
            return jsonify({"ok": False, "error": "支付通知验签失败"}), 400
        order_id = str(paid.get("out_trade_no") or "")
        with engine.connect() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id"
            ), {"id": order_id}).mappings().first()
        if order is None or paid.get("trade_state") != "SUCCESS":
            return jsonify({"ok": False, "error": "订单或支付状态无效"}), 400
        if paid.get("mchid") != config.mchid or (paid.get("amount") or {}).get("total") != order["price_cents"]:
            return jsonify({"ok": False, "error": "支付金额或商户不匹配"}), 400
        if order["status"] == "refunded":
            return jsonify({"ok": True, "status": "refunded", "deduped": True})
        fulfilled = fulfill_order(engine, order_id)
        if paid.get("_event_id"):
            with engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO payment_events (order_id,event_type,channel_event_id) "
                    "VALUES (:id,'notification',:event_id) ON CONFLICT DO NOTHING"
                ), {"id": order_id, "event_id": str(paid["_event_id"])})
        return jsonify({"ok": True, "status": fulfilled["status"]})

    @app.post("/api/saas/membership/orders/<order_id>/query-payment")
    def query_payment(order_id: str):
        from .app import _current_user_id
        from .wechat_native import NativeClient, NativeConfig
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        config = NativeConfig.from_env()
        if config is None:
            return jsonify({"ok": False, "error": "支付渠道未配置"}), 404
        ensure_payment_tables(engine)
        with engine.connect() as conn:
            order = load_order(conn, order_id, uid)
        if order is None:
            return jsonify({"ok": False, "error": "订单不存在"}), 404
        paid = NativeClient(config).query_order(order_id)
        if paid.get("trade_state") == "SUCCESS":
            if paid.get("mchid") != config.mchid or (paid.get("amount") or {}).get("total") != order["price_cents"]:
                return jsonify({"ok": False, "error": "支付金额或商户不匹配"}), 400
            order = fulfill_order(engine, order_id, uid)
        return jsonify({"ok": True, "order": order, "trade_state": paid.get("trade_state")})

    @app.post("/api/saas/membership/orders/<order_id>/close")
    def close_order(order_id: str):
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id AND user_id=:uid FOR UPDATE"
            ), {"id": order_id, "uid": uid}).mappings().first()
            if order is None:
                return jsonify({"ok": False, "error": "订单不存在"}), 404
            if order["status"] == "closed":
                return jsonify({"ok": True, "order": dict(order), "deduped": True})
            if order["status"] != "pending":
                return jsonify({"ok": False, "error": "仅待支付订单可关闭"}), 409
            conn.execute(text(
                "UPDATE membership_orders SET status='closed',closed_at=now() "
                "WHERE id=:id AND status='pending'"
            ), {"id": order_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'closed') ON CONFLICT DO NOTHING"
            ), {"id": order_id})
            order = load_order(conn, order_id, uid)
        return jsonify({"ok": True, "order": dict(order)})

    @app.post("/api/saas/membership/orders/<order_id>/retry-fulfillment")
    def retry_fulfillment(order_id: str):
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        with engine.connect() as conn:
            order = load_order(conn, order_id, uid)
        if order is None:
            return jsonify({"ok": False, "error": "订单不存在"}), 404
        if order["status"] == "fulfilled":
            return jsonify({"ok": True, "order": dict(order), "deduped": True})
        if order["status"] != "paid":
            return jsonify({"ok": False, "error": "仅已支付未履约订单可重试"}), 409
        order = fulfill_order(engine, order_id, uid)
        return jsonify({"ok": True, "order": order, "recovered": True})

    @app.get("/api/saas/console/payments/orders")
    def console_payment_orders():
        from .app import _require_admin
        engine = _engine()
        _, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        ensure_payment_tables(engine)
        with engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT o.*,u.phone,e.tier AS entitlement_tier,e.status AS entitlement_status "
                "FROM membership_orders o JOIN users u ON u.id=o.user_id "
                "LEFT JOIN membership_entitlements e ON e.order_id=o.id "
                "ORDER BY o.created_at DESC LIMIT 100"
            )).mappings().all()
        return jsonify({"ok": True, "orders": [dict(row) for row in rows]})

    @app.post("/api/saas/membership/orders/<order_id>/manual-proof")
    def submit_manual_proof(order_id: str):
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        payload = request.get_json(silent=True) or {}
        payer_ref = str(payload.get("payer_ref") or "").strip()
        payer_note = str(payload.get("payer_note") or "").strip()[:500]
        if len(payer_ref) < 4 or len(payer_ref) > 128:
            return jsonify({"ok": False, "error": "转账单号或参考号需为 4～128 个字符"}), 400
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id AND user_id=:uid FOR UPDATE"
            ), {"id": order_id, "uid": uid}).mappings().first()
            if order is None:
                return jsonify({"ok": False, "error": "订单不存在"}), 404
            if order["channel"] != "manual" or order["status"] != "pending":
                return jsonify({"ok": False, "error": "仅待支付的人工收款订单可提交付款信息"}), 409
            conn.execute(text(
                "UPDATE membership_orders SET payer_ref=:ref, payer_note=:note, "
                "review_submitted_at=now(), "
                "expires_at=GREATEST(COALESCE(expires_at, now()), now() + interval '72 hours') "
                "WHERE id=:id AND status='pending'"
            ), {"ref": payer_ref, "note": payer_note, "id": order_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'manual_proof_submitted') "
                "ON CONFLICT DO NOTHING"
            ), {"id": order_id})
            fresh = load_order(conn, order_id, uid)
        return jsonify({"ok": True, "order": dict(fresh), "manual_pay": _manual_pay_view(fresh, _manual_qr_url(app))})

    @app.get("/api/saas/console/payments/manual-review")
    def console_manual_review_queue():
        from .app import _require_admin
        engine = _engine()
        _, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        ensure_payment_tables(engine)
        expire_due_orders(engine)
        access = payment_access(app, None)
        with engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT o.*, u.phone AS user_phone FROM membership_orders o "
                "JOIN users u ON u.id=o.user_id "
                "WHERE o.channel='manual' AND o.status='pending' "
                "ORDER BY (o.review_submitted_at IS NULL) ASC, o.review_submitted_at ASC NULLS LAST, "
                "o.created_at DESC LIMIT 100"
            )).mappings().all()
        cfg_view = {
            "payment_enabled": access["enabled"], "manual_enabled": access["manual_enabled"],
            "manual_qr_configured": access["manual_qr_configured"], "scope": access["scope"],
            "allowed_users": access["allowed_users"],
        }
        return jsonify({"ok": True, "orders": [dict(r) for r in rows], "config": cfg_view})

    @app.post("/api/saas/console/payments/orders/<order_id>/manual-confirm")
    def console_manual_confirm(order_id: str):
        from sqlalchemy.exc import IntegrityError
        from .app import _require_admin
        engine = _engine()
        admin_id, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        payload = request.get_json(silent=True) or {}
        try:
            paid_amount = int(payload.get("paid_amount_cents"))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "实付金额须为整数（单位：分）"}), 400
        external_ref = str(payload.get("external_ref") or "").strip()
        note = str(payload.get("note") or "个人收款自助核对确认").strip()[:1000]
        if not external_ref or len(external_ref) > 128:
            return jsonify({"ok": False, "error": "收款参考号须为 1～128 个字符"}), 400
        ensure_payment_tables(engine)
        try:
            with engine.begin() as conn:
                order = conn.execute(text(
                    "SELECT * FROM membership_orders WHERE id=:id FOR UPDATE"
                ), {"id": order_id}).mappings().first()
                if order is None or order["channel"] != "manual":
                    return jsonify({"ok": False, "error": "人工收款订单不存在"}), 404
                if order["status"] in ("paid", "fulfilled"):
                    return jsonify({"ok": True, "order": dict(order), "deduped": True})
                if order["status"] != "pending":
                    return jsonify({"ok": False, "error": "仅待支付状态的人工订单可确认到账"}), 409
                if paid_amount != order["price_cents"]:
                    return jsonify({"ok": False, "error": "实付金额必须与订单价格一致"}), 400
                dup_ref = conn.execute(text(
                    "SELECT id FROM membership_orders WHERE channel='manual' "
                    "AND external_ref=:ref AND id<>:id LIMIT 1"
                ), {"ref": external_ref, "id": order_id}).first()
                if dup_ref is not None:
                    return jsonify({"ok": False, "error": "该收款参考号已关联其他订单，不能重复入账"}), 409
                conn.execute(text(
                    "UPDATE membership_orders SET status='paid', paid_at=now(), confirmed_by=:admin, "
                    "external_ref=:ref, paid_amount_cents=:paid, note=:note WHERE id=:id AND status='pending'"
                ), {"admin": admin_id, "ref": external_ref, "paid": paid_amount, "note": note, "id": order_id})
                conn.execute(text(
                    "INSERT INTO payment_events (order_id,event_type,channel_event_id) "
                    "VALUES (:id,'manual_confirmed',:ref) ON CONFLICT DO NOTHING"
                ), {"id": order_id, "ref": external_ref})
                fulfilled = fulfill_order(engine, order_id, connection=conn)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 409
        except IntegrityError:
            return jsonify({"ok": False, "error": "收款参考号已被占用，请核对后重试"}), 409
        return jsonify({"ok": True, "order": fulfilled})

    @app.post("/api/saas/console/payments/orders/<order_id>/manual-reject")
    def console_manual_reject(order_id: str):
        from .app import _require_admin
        engine = _engine()
        admin_id, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        reason = str((request.get_json(silent=True) or {}).get("note") or "管理员核对未通过").strip()[:500]
        ensure_payment_tables(engine)
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id FOR UPDATE"
            ), {"id": order_id}).mappings().first()
            if order is None or order["channel"] != "manual":
                return jsonify({"ok": False, "error": "人工收款订单不存在"}), 404
            if order["status"] == "closed":
                return jsonify({"ok": True, "order": dict(order), "deduped": True})
            if order["status"] != "pending":
                return jsonify({"ok": False, "error": "仅待支付状态的人工订单可驳回关闭"}), 409
            conn.execute(text(
                "UPDATE membership_orders SET status='closed', closed_at=now(), "
                "note=LEFT(COALESCE(note,'') || :suffix, 1000) WHERE id=:id AND status='pending'"
            ), {"suffix": "\n[驳回] " + reason, "id": order_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'manual_rejected') "
                "ON CONFLICT DO NOTHING"
            ), {"id": order_id})
            fresh = conn.execute(text("SELECT * FROM membership_orders WHERE id=:id"),
                                 {"id": order_id}).mappings().one()
        return jsonify({"ok": True, "order": dict(fresh)})

    @app.post("/api/saas/console/payments/manual")
    def console_manual_payment():
        from .app import _require_admin
        engine = _engine()
        admin_id, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        ensure_payment_tables(engine)
        payload = request.get_json(silent=True) or {}
        product = PRODUCTS.get(str(payload.get("sku") or ""))
        external_ref = str(payload.get("external_ref") or "").strip()
        note = str(payload.get("note") or "").strip()[:1000]
        try:
            user_id = int(payload.get("user_id"))
            paid_amount = int(payload.get("paid_amount_cents"))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "用户、金额参数无效"}), 400
        if product is None or not external_ref or len(external_ref) > 128:
            return jsonify({"ok": False, "error": "商品或收款参考号无效"}), 400
        if paid_amount != product["price_cents"]:
            return jsonify({"ok": False, "error": "实付金额必须与订单价格一致"}), 400
        order_id = "qre_manual_" + secrets.token_urlsafe(18)
        with engine.begin() as conn:
            existing = conn.execute(text(
                "SELECT * FROM membership_orders WHERE channel='manual' AND external_ref=:ref FOR UPDATE"
            ), {"ref": external_ref}).mappings().first()
            if existing is not None:
                return jsonify({"ok": True, "order": dict(existing), "deduped": True})
            user_exists = conn.execute(text("SELECT 1 FROM users WHERE id=:uid"), {"uid": user_id}).first()
            if user_exists is None:
                return jsonify({"ok": False, "error": "用户不存在"}), 404
            conn.execute(text(
                "INSERT INTO membership_orders (id,user_id,sku,price_cents,days,status,channel,"
                "paid_at,confirmed_by,external_ref,paid_amount_cents,note) VALUES "
                "(:id,:uid,:sku,:price,:days,'paid','manual',now(),:admin,:ref,:paid,:note)"
            ), {"id": order_id, "uid": user_id, "sku": payload["sku"],
                "price": product["price_cents"], "days": product["days"],
                "admin": admin_id, "ref": external_ref, "paid": paid_amount, "note": note})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type,channel_event_id) "
                "VALUES (:id,'manual_confirmed',:ref) ON CONFLICT DO NOTHING"
            ), {"id": order_id, "ref": external_ref})
            order = fulfill_order(engine, order_id, connection=conn)
        return jsonify({"ok": True, "order": order}), 201

    @app.post("/api/saas/console/payments/orders/<order_id>/refund")
    def console_manual_refund(order_id: str):
        from .app import _require_admin
        engine = _engine()
        admin_id, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        ensure_payment_tables(engine)
        note = str((request.get_json(silent=True) or {}).get("note") or "").strip()[:1000]
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id AND channel='manual' FOR UPDATE"
            ), {"id": order_id}).mappings().first()
            if order is None:
                return jsonify({"ok": False, "error": "人工订单不存在"}), 404
            if order["status"] == "refunded":
                return jsonify({"ok": True, "order": dict(order), "deduped": True})
            if order["status"] != "fulfilled":
                return jsonify({"ok": False, "error": "仅已履约订单可撤销"}), 409
            entitlement = conn.execute(text(
                "SELECT * FROM membership_entitlements WHERE order_id=:id FOR UPDATE"
            ), {"id": order_id}).mappings().first()
            if entitlement is not None and entitlement["status"] == "consumed":
                return jsonify({"ok": False, "error": "权益已核销，不可撤销退款"}), 409
            if _reject_refund_after_usage(conn, order):
                return jsonify({"ok": False, "error": "会员权益已用于正式回测，不可撤销退款"}), 409
            refund_id = "qre_manual_refund_" + secrets.token_urlsafe(16)
            conn.execute(text(
                "INSERT INTO refunds (id,order_id,amount_cents,status,reason,completed_at) "
                "VALUES (:id,:oid,:amount,'SUCCESS',:note,now())"
            ), {"id": refund_id, "oid": order_id, "amount": order["price_cents"],
                "note": note or "管理员人工退款/撤销"})
            conn.execute(text(
                "UPDATE membership_orders SET status='refunded',refunded_by=:admin,refund_note=:note WHERE id=:id"
            ), {"admin": admin_id, "note": note, "id": order_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'manual_refunded') "
                "ON CONFLICT DO NOTHING"
            ), {"id": order_id})
            _revoke_entitlement_and_restore_membership(conn, order)
            order = conn.execute(text("SELECT * FROM membership_orders WHERE id=:id"),
                                 {"id": order_id}).mappings().one()
        return jsonify({"ok": True, "order": dict(order)})

    @app.post("/api/saas/console/payments/reconcile")
    def reconcile_payments():
        from .app import _require_admin
        from .wechat_native import NativeClient, NativeConfig
        engine = _engine()
        _, denied = _require_admin(app, engine)
        if denied is not None:
            return denied
        config = NativeConfig.from_env()
        if config is None:
            return jsonify({"ok": False, "error": "支付渠道未配置"}), 404
        ensure_payment_tables(engine)
        return jsonify(reconcile_native_orders(engine, NativeClient(config)))

    @app.post("/api/saas/membership/orders/<order_id>/restore-single-run")
    def restore_single_run(order_id: str):
        from .app import _current_user_id
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id AND user_id=:uid FOR UPDATE"
            ), {"id": order_id, "uid": uid}).mappings().first()
            if order is None:
                return jsonify({"ok": False, "error": "订单不存在"}), 404
            entitlement = conn.execute(text(
                "SELECT * FROM membership_entitlements WHERE order_id=:id AND user_id=:uid "
                "AND tier='single_full' FOR UPDATE"
            ), {"id": order_id, "uid": uid}).mappings().first()
            if entitlement is None:
                return jsonify({"ok": False, "error": "订单不存在"}), 404
            if entitlement["status"] == "active":
                return jsonify({"ok": True, "order": dict(order), "deduped": True})
            if entitlement["status"] != "consumed":
                return jsonify({"ok": False, "error": "当前权益不可恢复"}), 409
            job_status = conn.execute(text(
                "SELECT status FROM jobs WHERE id=:jid AND user_id=:uid"
            ), {"jid": entitlement["consumed_job_id"], "uid": uid}).scalar_one_or_none()
            if job_status not in {"failed", "canceled", "expired"}:
                return jsonify({"ok": False, "error": "仅失败、取消或过期任务可恢复单次权益"}), 409
            conn.execute(text(
                "UPDATE membership_entitlements SET status='active',consumed_at=NULL,consumed_job_id=NULL "
                "WHERE order_id=:id AND status='consumed'"
            ), {"id": order_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'single_run_restored') "
                "ON CONFLICT DO NOTHING"
            ), {"id": order_id})
        return jsonify({"ok": True, "order": dict(order), "restored": True})

    @app.post("/api/saas/membership/orders/<order_id>/refund")
    def request_native_refund(order_id: str):
        from .app import _current_user_id
        from .wechat_native import NativeClient, NativeConfig
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        config = NativeConfig.from_env()
        if config is None:
            return jsonify({"ok": False, "error": "支付渠道未配置"}), 404
        ensure_payment_tables(engine)
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id AND user_id=:uid FOR UPDATE"
            ), {"id": order_id, "uid": uid}).mappings().first()
            if order is None:
                return jsonify({"ok": False, "error": "订单不存在"}), 404
            if order["status"] == "refunded":
                return jsonify({"ok": True, "order": dict(order), "deduped": True})
            if order["channel"] != "native":
                return jsonify({"ok": False, "error": "模拟订单请使用模拟退款"}), 409
            if order["status"] not in {"fulfilled", "refund_pending"}:
                return jsonify({"ok": False, "error": "仅已生效订单可退款"}), 409
            entitlement = conn.execute(text(
                "SELECT * FROM membership_entitlements WHERE order_id=:id FOR UPDATE"
            ), {"id": order_id}).mappings().first()
            if order["sku"] == "single_full" and entitlement and entitlement["status"] == "consumed":
                return jsonify({"ok": False, "error": "单次回测权益已使用，不可退款"}), 409
            if _reject_refund_after_usage(conn, order):
                return jsonify({"ok": False, "error": "会员权益已用于正式回测，不可全额退款"}), 409
            existing = conn.execute(text(
                "SELECT * FROM refunds WHERE order_id=:id FOR UPDATE"
            ), {"id": order_id}).mappings().first()
            if existing is not None and existing["status"] != "ERROR":
                return jsonify({"ok": True, "order": dict(order), "refund": dict(existing)})
            refund_id = existing["id"] if existing is not None else "qre_refund_" + secrets.token_urlsafe(18)
            conn.execute(text(
                "UPDATE membership_orders SET status='refund_pending' WHERE id=:id"
            ), {"id": order_id})
            conn.execute(text(
                "UPDATE membership_entitlements SET status='refund_pending' "
                "WHERE order_id=:id AND status='active'"
            ), {"id": order_id})
            if existing is None:
                conn.execute(text(
                    "INSERT INTO refunds (id,order_id,amount_cents,status,reason) "
                    "VALUES (:id,:oid,:amount,'PROCESSING','用户申请全额退款')"
                ), {"id": refund_id, "oid": order_id, "amount": order["price_cents"]})
        try:
            result = NativeClient(config).create_refund(
                order_id=order_id, refund_id=refund_id,
                amount=order["price_cents"], total=order["price_cents"],
            )
        except Exception:
            # 渠道结果未知：保留同一 out_refund_no 供安全重试，订单权益不变。
            with engine.begin() as conn:
                conn.execute(text("UPDATE refunds SET status='ERROR' WHERE id=:id"), {"id": refund_id})
                conn.execute(text("UPDATE membership_orders SET status='fulfilled' "
                                  "WHERE id=:id AND status='refund_pending'"), {"id": order_id})
                conn.execute(text("UPDATE membership_entitlements SET status='active' "
                                  "WHERE order_id=:id AND status='refund_pending'"), {"id": order_id})
            _record_reconciliation_issue(engine, order_id, "refund_request_error")
            return jsonify({"ok": False, "error": "退款渠道申请失败，请稍后查询或联系管理员"}), 502
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE refunds SET channel_refund_id=:cid,status=:status WHERE id=:id"
            ), {"cid": result.get("refund_id"), "status": str(result.get("status") or "PROCESSING"),
                "id": refund_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'refund_requested') "
                "ON CONFLICT DO NOTHING"
            ), {"id": order_id})
            refund = conn.execute(text("SELECT * FROM refunds WHERE id=:id"), {"id": refund_id}).mappings().one()
        return jsonify({"ok": True, "order": dict(order), "refund": dict(refund)})

    @app.post("/api/saas/membership/orders/<order_id>/refund/query")
    def query_native_refund(order_id: str):
        from .app import _current_user_id
        from .wechat_native import NativeClient, NativeConfig
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        with engine.connect() as conn:
            order = load_order(conn, order_id, uid)
            refund = conn.execute(text(
                "SELECT * FROM refunds WHERE order_id=:id"
            ), {"id": order_id}).mappings().first()
        if order is None or refund is None:
            return jsonify({"ok": False, "error": "退款单不存在"}), 404
        if order["status"] == "refunded":
            return jsonify({"ok": True, "order": dict(order), "refund": dict(refund), "deduped": True})
        config = NativeConfig.from_env()
        if config is None:
            return jsonify({"ok": False, "error": "支付渠道未配置"}), 404
        result = NativeClient(config).query_refund(refund["id"])
        amount = result.get("amount") or {}
        if (result.get("out_trade_no") != order_id or amount.get("refund") != order["price_cents"]
                or amount.get("total") != order["price_cents"]):
            _record_reconciliation_issue(engine, order_id, "refund_amount_or_order_mismatch")
            return jsonify({"ok": False, "error": "退款订单或金额不匹配"}), 400
        if result.get("status") != "SUCCESS":
            return jsonify({"ok": True, "order": dict(order), "refund": {**dict(refund), **result}})
        with engine.begin() as conn:
            conn.execute(text(
                "UPDATE refunds SET status='SUCCESS',completed_at=now(),channel_refund_id=:cid WHERE id=:id"
            ), {"cid": result.get("refund_id"), "id": refund["id"]})
            conn.execute(text("UPDATE membership_orders SET status='refunded' WHERE id=:id"), {"id": order_id})
            conn.execute(text(
                "INSERT INTO payment_events (order_id,event_type) VALUES (:id,'refunded') ON CONFLICT DO NOTHING"
            ), {"id": order_id})
            conn.execute(text(
                "UPDATE membership_entitlements SET status='revoked',revoked_at=now(),revoke_reason='refunded' "
                "WHERE order_id=:id AND status='active'"
            ), {"id": order_id})
            _revoke_entitlement_and_restore_membership(conn, order)
            order = load_order(conn, order_id, uid)
            refund = conn.execute(text("SELECT * FROM refunds WHERE id=:id"), {"id": refund["id"]}).mappings().one()
        return jsonify({"ok": True, "order": dict(order), "refund": dict(refund)})

    @app.post("/api/saas/membership/orders/<order_id>/simulate-refund")
    def simulate_refund(order_id: str):
        from .app import _current_user_id
        if not app.config.get("SAAS_PAYMENT_SIMULATOR"):
            return jsonify({"ok": False, "error": "模拟退款未启用"}), 404
        engine = _engine()
        uid = _current_user_id(app, engine)
        if uid is None:
            return jsonify({"ok": False, "error": "未登录"}), 401
        ensure_payment_tables(engine)
        with engine.begin() as conn:
            order = conn.execute(text(
                "SELECT * FROM membership_orders WHERE id=:id AND user_id=:uid FOR UPDATE"
            ), {"id": order_id, "uid": uid}).mappings().first()
            if order is None:
                return jsonify({"ok": False, "error": "订单不存在"}), 404
            if order["channel"] == "manual":
                return jsonify({"ok": False, "error": "人工收款订单请由管理员在后台撤销退款，不支持模拟退款"}), 403
            if order["status"] == "refunded":
                return jsonify({"ok": True, "order": dict(order), "deduped": True})
            if order["status"] != "fulfilled":
                return jsonify({"ok": False, "error": "仅已生效订单可退款"}), 409
            entitlement_status = conn.execute(text(
                "SELECT status FROM membership_entitlements WHERE order_id=:id FOR UPDATE"
            ), {"id": order_id}).scalar_one_or_none()
            if order["sku"] == "single_full" and entitlement_status == "consumed":
                return jsonify({"ok": False, "error": "单次回测权益已使用，不可退款"}), 409
            if _reject_refund_after_usage(conn, order):
                return jsonify({"ok": False, "error": "会员权益已用于正式回测，不可全额退款"}), 409
            conn.execute(text("UPDATE membership_orders SET status='refunded' WHERE id=:id"), {"id": order_id})
            conn.execute(text("INSERT INTO payment_events (order_id,event_type) VALUES (:id,'refunded') ON CONFLICT DO NOTHING"), {"id": order_id})
            _revoke_entitlement_and_restore_membership(conn, order)
            order = load_order(conn, order_id, uid)
        return jsonify({"ok": True, "order": dict(order), "simulated": True})
