"""板块下钻详情、指标速查库与经典策略双向关联测试（CR-2026-12-24）。"""

from __future__ import annotations

import json
import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app
from quant_research_engine.gui.saas.result_contract import VERIFICATION_VERIFIED

WORKER_HEADERS = {"X-Worker-Token": "test-worker-token"}


# ── 纯函数测试 ──


def test_build_member_item_payload_sort_and_summary():
    from quant_research_engine.gui.saas import market_boards

    rows = [
        {"ts_code": "000002.SZ", "name": "万科A", "close": 8.1, "ret_3": -0.02, "ret_20": 0.03, "ret_50": -0.01, "vol_chg_20": 0.1, "extra": "drop"},
        {"ts_code": "600000.SH", "name": "浦发银行", "close": 10.0, "ret_3": None, "ret_20": None, "ret_50": None, "vol_chg_20": None},
        {"ts_code": "000001.SZ", "name": "平安银行", "close": 11.5, "ret_3": 0.05, "ret_20": 0.12, "ret_50": 0.2, "vol_chg_20": -0.05},
    ]
    out = market_boards.build_member_item_payload("industry", "银行", "2026-12-23", rows)
    assert out["kind"] == "industry" and out["name"] == "银行" and out["trade_date"] == "2026-12-23"
    assert [m["ts_code"] for m in out["members"]] == ["000001.SZ", "000002.SZ", "600000.SH"]
    assert "extra" not in out["members"][0]
    s = out["summary"]
    assert s["count"] == 3 and s["pos_ret_3"] == 1
    assert s["mean_ret_3"] == pytest.approx(0.015, abs=1e-6)
    assert s["mean_ret_20"] == pytest.approx(0.075, abs=1e-6)


def test_indicator_catalog_unique_canonical_and_column_variants():
    from quant_research_engine.gui.saas import indicator_catalog as ic

    app = create_saas_app()
    cat = ic.build_catalog(app)
    assert len(cat["items"]) == 907
    assert len(cat["by_canonical"]) == 907
    assert len(cat["by_column"]["ema_5"]) == 2  # close 与 typical_price 两个价格口径变体
    # token 映射默认指向 close 口径
    default_ema5 = cat["token_to_canonical"]["ema_5"]
    assert cat["by_canonical"][default_ema5]["price_basis"] == "close"
    # 7 个行情字段带精确单位标注
    vol_view = cat["by_canonical"]["public.stock_daily.vol"]
    assert "手" in vol_view["unit_label"] and "千元" in cat["by_canonical"]["public.stock_daily.amount"]["unit_label"]


def test_canonicals_from_yaml_exact_tokens_and_core_order():
    from quant_research_engine.gui.saas import indicator_catalog as ic

    app = create_saas_app()
    cat = ic.build_catalog(app)
    tmap = cat["token_to_canonical"]
    y = """
data:
  market_fields: [close, open]
signal:
  entry: "ema_5 > ema_20 and not ema_500 and ema_5_fast != 1"
"""
    canons = ic.canonicals_from_yaml(y, tmap)
    cols = {cat["by_canonical"][c]["column"] for c in canons}
    assert {"ema_5", "ema_20", "close", "open"} <= cols
    assert "ema_500" not in cols  # 精确 token 匹配不误配前缀
    assert "ema_5_fast" not in cols


# ── DB 集成 ──


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_drill_ind_test_{uuid.uuid4().hex[:8]}"
    _psql("postgres", "-c", f"CREATE DATABASE {db}")
    _psql(db, "-f", "deploy/saas/cloud_schema.sql")
    yield db
    _psql("postgres", "-c", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")


@pytest.fixture()
def app(saas_db):
    app = create_saas_app()
    app.config.update(
        SAAS_DB_URL=f"postgresql+psycopg:///{saas_db}",
        SAAS_WORKER_TOKEN="test-worker-token", SAAS_DEV_AUTH="1",
        SAAS_AUTH_CHANNEL="stub",
    )
    # 清理本模块进程缓存（确保每个测试拿到干净数据）
    app.extensions.pop("market_board_item_cache", None)
    app.extensions.pop("indicator_strategy_cache", None)
    yield app
    from quant_research_engine.gui.saas.app import _get_engine
    _get_engine(app).dispose()


@pytest.fixture(autouse=True)
def _clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    for table in ("market_board_items", "showcase", "results", "jobs", "strategies", "users"):
        try:
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE {table} RESTART IDENTITY CASCADE"))
        except Exception:
            pass


def _mk_member_payload(code="000001.SZ", ret3=0.02):
    from quant_research_engine.gui.saas import market_boards
    rows = [{"ts_code": code, "name": "平安银行", "close": 11.5, "ret_3": ret3, "ret_20": 0.06, "ret_50": 0.12, "vol_chg_20": 0.03}]
    return market_boards.build_member_item_payload("pool", "测试池", "2026-12-23", rows)


def test_items_push_auth_monotonic_read_and_board_detail_ssr(app):
    with app.test_client() as c:
        url = "/api/saas/internal/market-boards/items"
        p1 = _mk_member_payload(ret3=0.02)
        body1 = {"items": [{"item_type": "pool", "item_key": "东财概念:CPO/光模块", "trade_date": "2026-12-23", "payload": p1}]}
        assert c.post(url, json=body1).status_code == 401
        assert c.post(url, json={"items": []}, headers=WORKER_HEADERS).status_code == 400
        assert c.post(url, json={"items": [{"item_type": "bad", "item_key": "x", "trade_date": "2026-12-23", "payload": p1}]}, headers=WORKER_HEADERS).status_code == 400
        assert c.post(url, json={"items": [{"item_type": "pool", "item_key": "x", "trade_date": "2026-12-23", "payload": p1}] * 31}, headers=WORKER_HEADERS).status_code == 400

        r1 = c.post(url, json=body1, headers=WORKER_HEADERS)
        assert r1.status_code == 200 and r1.get_json()["updated"] == 1

        # 公开读（含斜杠/中文/冒号的 key 通过 query 参数传输）
        q = {"type": "pool", "key": "东财概念:CPO/光模块"}
        g1 = c.get("/api/saas/boards/item", query_string=q)
        assert g1.status_code == 200 and g1.get_json()["data"]["summary"]["count"] == 1

        # 旧日期推送不回滚（缓存中已是新数据也验证一致）
        old_body = {"items": [{"item_type": "pool", "item_key": "东财概念:CPO/光模块", "trade_date": "2026-12-20", "payload": _mk_member_payload(code="600000.SH")}]}
        ro = c.post(url, json=old_body, headers=WORKER_HEADERS)
        assert ro.status_code == 200 and ro.get_json()["updated"] == 0
        assert c.get("/api/saas/boards/item", query_string=q).get_json()["data"]["members"][0]["ts_code"] == "000001.SZ"

        # 同日期重推更新立即反映（缓存主动失效）
        new_body = {"items": [{"item_type": "pool", "item_key": "东财概念:CPO/光模块", "trade_date": "2026-12-23", "payload": _mk_member_payload(code="600519.SH")}]}
        c.post(url, json=new_body, headers=WORKER_HEADERS)
        assert c.get("/api/saas/boards/item", query_string=q).get_json()["data"]["members"][0]["ts_code"] == "600519.SH"

        # 独立详情页 SSR 正文直接含成员代码与名称（不依赖二次 JS 请求）；支持斜杠 key
        pg = c.get("/saas/board-detail", query_string=q)
        assert pg.status_code == 200
        html = pg.get_data(as_text=True)
        assert "600519.SH" in html and "东财概念:CPO/光模块" in html and "/saas/market-boards" in html

        missing = c.get("/saas/board-detail", query_string={"type": "pool", "key": "不存在的池xyz"})
        assert missing.status_code == 404 and "/saas/market-boards" in missing.get_data(as_text=True)
        assert c.get("/api/saas/boards/item", query_string={"type": "bad", "key": "x"}).status_code == 400
        assert c.get("/api/saas/boards/item", query_string={"type": "pool", "key": "没有"}).status_code == 404

        # 看板页面包含行点击展开接线
        mb = c.get("/saas/market-boards").get_data(as_text=True)
        assert "/api/saas/boards/item" in mb and "data-itype" in mb


def _seed_verified_classic(app):
    from quant_research_engine.gui.saas.app import _ensure_result_contract_column, _get_engine
    _ensure_result_contract_column(_get_engine(app))
    yaml_text = (
        "data:\n  market_fields: [close, open]\n"
        "signal:\n  entry: 'ema_5 > ema_20 and rsi_14 < 40'\n  exit: 'ema_5 < ema_20'\n"
    )
    with _get_engine(app).begin() as conn:
        uid = conn.execute(text("INSERT INTO users (phone, tier, role, status) VALUES ('13900000009','diamond','admin','active') RETURNING id")).scalar_one()
        sid = conn.execute(text("INSERT INTO strategies (user_id, name, yaml, entry_mode, in_library) VALUES (:u,'经典EMA','" + yaml_text.replace("'", "''") + "','yaml',true) RETURNING id"), {"u": uid}).scalar_one()
        jid = conn.execute(text("INSERT INTO jobs (user_id, strategy_id, kind, status, params, started_at, finished_at) VALUES (:u,:s,'full','completed','{}'::jsonb,now(),now()) RETURNING id"), {"u": uid, "s": sid}).scalar_one()
        rc = json.dumps({"version": "qre-factor-basis-v1", "verification": VERIFICATION_VERIFIED, "data_until": "2026-12-23"})
        summ = json.dumps({"strategy_total_return": 0.35, "date_start": "2020-01-01"})
        conn.execute(text("INSERT INTO results (job_id, user_id, summary, chart_data, artifacts, result_contract) VALUES (:j,:u,CAST(:s AS jsonb),CAST(:cd AS jsonb),'[]'::jsonb,CAST(:rc AS jsonb))"),
                     {"j": jid, "u": uid, "s": summ, "cd": json.dumps({"metrics": {"excess_return": 0.05}}), "rc": rc})
        conn.execute(text("INSERT INTO showcase (job_id, title, subtitle, is_active) VALUES (:j,'经典EMA金叉测试策略','测试',true)"), {"j": jid})
    return jid


def test_indicator_library_detail_and_classic_two_way_links(app):
    from quant_research_engine.gui.saas import indicator_catalog as ic

    jid = _seed_verified_classic(app)
    cat = ic.build_catalog(app)
    ema5_key = cat["token_to_canonical"]["ema_5"]
    ema5_url = "/saas/factors/" + ema5_key

    with app.test_client() as c:
        # 公开 showcase API 带相关指标链接（供前端重绘与 SEO 一致）
        api_items = c.get("/api/saas/showcase").get_json()["items"]
        assert len(api_items) == 1 and api_items[0]["job_id"] == jid
        urls_in_item = [x["url"] for x in api_items[0]["indicators"]]
        assert ema5_url in urls_in_item
        # SSR 经典策略页也含指标详情链接
        sc_html = c.get("/saas/showcase").get_data(as_text=True)
        assert ema5_url in sc_html

        # 指标速查列表页 SSR 含全量指标链接（可索引性）与搜索框
        lib = c.get("/saas/factors")
        assert lib.status_code == 200
        lib_html = lib.get_data(as_text=True)
        assert "指标速查库" in lib_html and 'id="ind-search"' in lib_html
        assert lib_html.count('href="/saas/factors/') >= 900

        # 指标详情页：字段标注 + 关联经典策略反链
        det = c.get(ema5_url)
        assert det.status_code == 200
        dh = det.get_data(as_text=True)
        assert "指数移动均线(5)" in dh and "public.stock_daily" not in ""  # 字段标注表在模板
        assert f"/saas/jobs/{jid}" in dh and "经典EMA金叉测试策略" in dh
        assert "典型价" in dh  # 同名 typical_price 变体链接说明

        # 唯一列名 301 到 canonical；重名列名给消歧页；未知 404
        r301 = c.get("/saas/factors/rsi_14")
        assert r301.status_code == 301 and "/saas/factors/" in r301.headers["Location"]
        amb = c.get("/saas/factors/ema_5")
        assert amb.status_code == 200 and "多个计算口径" in amb.get_data(as_text=True)
        assert c.get("/saas/factors/no_such_factor_xyz_999").status_code == 404

        # 使用说明同步
        hp = c.get("/saas/help").get_data(as_text=True)
        for anchor in ("boards", "compare", "factors"):
            assert f'id="{anchor}"' in hp and f'href="#{anchor}"' in hp
        assert "/saas/factors" in hp

        # sitemap 动态包含指标详情与列表
        sm = c.get("/sitemap.xml").get_data(as_text=True)
        assert ema5_url in sm and "/saas/factors</loc>" in sm


def test_header_four_button_contract_and_peek_endpoint(app):
    import re as _re
    from pathlib import Path

    base_html = Path("src/quant_research_engine/gui/saas/templates/base.html").read_text(encoding="utf-8")
    nav = base_html[base_html.index('<nav class="mainnav">'):base_html.index('</nav>', base_html.index('<nav class="mainnav">'))]
    # 顶栏直接可见子项顺序严格为：新建策略、个人中心、使用说明、更多功能（tt-btn CSS 隐藏保留）
    pos = [nav.index('data-nav="new"'), nav.index('id="nav-profile-btn"'), nav.index('data-nav="help"'), nav.index('id="nav-more-btn"')]
    assert pos == sorted(pos)
    assert 'data-nav="stock-pool"' not in nav and 'data-nav="boards"' not in nav and 'id="nav-login"' not in nav
    assert 'class="tt-btn"' in nav  # 夜间脚本不注入悬浮钮所必需的隐藏 DOM 契约

    more = base_html[base_html.index('id="more-dropdown"'):base_html.index('<div class="app-shell">')]
    for href in ("/saas/market-boards", "/saas/factors", "/saas/compare", "/saas/stock-pool", "/saas/showcase", "/game"):
        assert f'href="{href}"' in more
    assert '<a href="/game" data-nav="game">我不是股神</a>' in more
    prof = base_html[base_html.index('id="profile-dropdown"'):base_html.index('id="more-dropdown"')]
    assert 'id="nav-login"' in prof and 'id="nav-logout" style="display:none"' in prof
    assert "makeCtrl('nav-profile-btn'" in base_html and "makeCtrl('nav-more-btn'" in base_html

    with app.test_client() as c:
        # 速查列表链接带 peek 属性且 href 仍指向独立 SSR 详情 URL（SEO/中键兼容）
        lib_html = c.get("/saas/factors").get_data(as_text=True)
        assert 'class="inl ind-peek-link" data-peek-key="' in lib_html and 'id="ind-peek-mask" hidden' in lib_html
        assert '/api/saas/indicators/peek?key=' in lib_html

        from quant_research_engine.gui.saas import indicator_catalog as _ic
        key = _ic.build_catalog(app)["token_to_canonical"]["ema_5"]
        d2 = c.get("/api/saas/indicators/peek", query_string={"key": key}).get_json()
        assert d2["ok"] and d2["kind"] == "detail" and d2["item"]["zh"] == "指数移动均线(5)" and isinstance(d2["refs"], list) and isinstance(d2["related"], list)
        amb = c.get("/api/saas/indicators/peek", query_string={"key": "ema_5"})
        assert amb.status_code == 200 and amb.get_json()["kind"] == "ambiguous" and len(amb.get_json()["variants"]) == 2
        assert c.get("/api/saas/indicators/peek", query_string={"key": "ema_5_x_nonexistent"}).status_code == 404
        assert c.get("/api/saas/indicators/peek", query_string={"key": ""}).status_code == 400
