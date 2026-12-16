"""付费内测真实 Chromium 闭环：模拟支付 + 隔离 PG，不连接生产、不跑真实回测。"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
BASE = "http://127.0.0.1:8098"
DB = "qre_paid_beta_audit"
OUT = ROOT / ".tmp" / "paid-beta-browser"
WORKER_TOKEN = secrets.token_hex(16)  # test fixture：仅隔离库的随机测试凭据
WORKER = {"X-Worker-Token": WORKER_TOKEN}


def psql(db: str, *args: str) -> str:
    result = subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", "-tAc", *args],
                            check=True, capture_output=True, text=True)
    return result.stdout.strip()


def request(path: str, body: dict, token: str = "", worker: bool = False):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if worker:
        headers.update(WORKER)
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def login(page, phone: str) -> str:
    result = page.evaluate("""async target => {
      const sent = await fetch('/api/saas/auth/code', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target})});
      const code = await sent.json();
      const logged = await fetch('/api/saas/auth/login', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target,code:code.dev_code})});
      const data = await logged.json();
      if(data.token) localStorage.setItem('saas_token',data.token);
      return data;
    }""", phone)
    assert result.get("token"), result
    return result["token"]


def buy(page, sku: str) -> None:
    page.click(f'.purchase-button[data-sku="{sku}"]')
    page.check('#accept-terms')
    page.click('#btn-create-order')
    page.wait_for_selector('#btn-simulate-pay:not([hidden])', timeout=10000)
    page.reload(wait_until='networkidle')
    page.click('[data-order-action="resume"]')
    page.wait_for_selector('#btn-simulate-pay:not([hidden])', timeout=10000)
    page.click('#btn-simulate-pay')
    page.wait_for_function("() => document.getElementById('payment-status').textContent.includes('支付成功')", timeout=10000)
    assert page.locator('#btn-start-backtest').is_visible()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    psql("postgres", f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
    psql("postgres", f"CREATE DATABASE {DB}")
    subprocess.run(["psql", f"postgresql:///{DB}", "-v", "ON_ERROR_STOP=1", "-f", "deploy/saas/cloud_schema.sql"],
                   cwd=ROOT, check=True, capture_output=True, text=True)
    psql(DB, "INSERT INTO users (id,phone,tier,role) VALUES (1,'13600000001','member','user'),(2,'13600000002','member','user'),(9,'13600000009','member','admin')")
    server = None
    app_code = """
from quant_research_engine.gui.saas import create_saas_app
app=create_saas_app()
app.config['SAAS_PAYMENT_SIMULATOR']=True
app.run(host='127.0.0.1',port=8098)
"""
    env = os.environ.copy()
    env.update({
        "PYTHONPATH": str(ROOT / "src"), "SAAS_DB_URL": f"postgresql+psycopg:///{DB}",
        "SAAS_AUTH_CHANNEL": "stub", "SAAS_STUB_ECHO": "1", "SAAS_DEV_AUTH": "1",
        "SAAS_WORKER_TOKEN": WORKER_TOKEN,
        "SAAS_UPLOAD_DIR": str(OUT / "uploads"), "QRE_PAYMENT_ENABLED": "1",
        "QRE_PAYMENT_ALLOWED_USER_IDS": "1", "QRE_PAYMENT_TERMS_VERSION": "2026-12-16",
    })
    evidence = {"base": BASE, "db": DB, "checks": [], "js_errors": {}}
    try:
        server = subprocess.Popen([str(ROOT / ".venv/bin/python"), "-c", app_code], cwd=ROOT, env=env,
                                  stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
        for _ in range(60):
            try:
                urllib.request.urlopen(BASE + "/saas/membership", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("paid beta staging 未就绪")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            evidence["js_errors"]["main"] = errors
            page.goto(BASE + "/saas/membership", wait_until="networkidle")
            token = login(page, "13600000002")
            page.reload(wait_until="networkidle")
            page.wait_for_function("() => document.getElementById('purchase-availability').textContent.includes('不在内测范围')")
            assert page.locator('.purchase-button[data-sku="single_full"]').is_disabled()
            status, body = request("/api/saas/membership/orders", {"sku": "single_full", "accepted_terms": True}, token)
            assert status == 403 and body["code"] == "payment_not_allowed", body
            evidence["checks"].append("allowlist_denies_other_user")

            page.goto(BASE + "/saas/new", wait_until="networkidle")
            token = login(page, "13600000001")
            page.goto(BASE + "/saas/membership", wait_until="networkidle")
            buy(page, "single_full")
            evidence["checks"].append("single_purchase_success")
            page.click("#btn-start-backtest")
            page.wait_for_url("**/saas/new")
            created = page.evaluate("""async () => {
              const r=await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+localStorage.getItem('saas_token')},body:JSON.stringify({
                yaml:'signal:\\n  entry: true\\n',kind:'full',name:'paid-beta-e2e',idempotency_key:'paid-beta-e2e-1',
                params:{universe:{group:'market',key:'all'},start:'2005-01-01',end:'2025-12-31'}})});
              return {status:r.status,data:await r.json()};
            }""")
            assert created["status"] == 200 and created["data"].get("single_run"), created
            job_id = created["data"]["job_id"]
            status, claimed = request("/api/worker/jobs/claim", {"worker_id": "paid-beta", "wait_seconds": 1}, worker=True)
            assert status == 200 and claimed["job"]["id"] == job_id, claimed
            chart = {"metrics": {"total_return": 0.2, "excess_return": 0.05, "sharpe": 1.2},
                     "dates": ["2026-01-05"], "equity": [1.0]}
            status, completed = request(f"/api/worker/jobs/{job_id}/result/meta", {
                "worker_id": "paid-beta", "summary": {"strategy_total_return": 0.2, "win_rate": 0.5,
                "max_drawdown": -0.1, "total_trade_count": 5}, "chart_data": chart,
                "data_until": "2026-02-27", "files": []}, worker=True)
            assert status == 200 and completed["status"] == "completed", completed
            page.goto(f"{BASE}/saas/jobs/{job_id}", wait_until="networkidle")
            page.wait_for_selector("#result-area:not(.hidden)", timeout=20000)
            assert page.locator("#metric-strip .metric-card").count() >= 5
            page.screenshot(path=str(OUT / "single-purchase-result.png"), full_page=True)
            evidence["checks"].append("single_entitlement_backtest_result")

            page.goto(BASE + "/saas/membership", wait_until="networkidle")
            buy(page, "starter")
            # GET 用独立 GET 请求，避免把空 POST 当查询。
            req = urllib.request.Request(BASE + "/api/saas/membership", headers={"Authorization": "Bearer " + token})
            with urllib.request.urlopen(req, timeout=10) as response:
                current = json.loads(response.read())["membership"]
            assert current["tier"] == "starter" and current["member_expire_at"], current
            evidence["checks"].append("membership_entitlement_success")
            evidence["checks"].append("pending_order_resume_after_reload")
            page.click('#btn-cancel-purchase')
            page.once('dialog', lambda dialog: dialog.accept())
            page.locator('[data-order-action="refund"]').first.click()
            page.wait_for_function("() => document.getElementById('purchase-availability').textContent.includes('退款已完成')", timeout=10000)
            req = urllib.request.Request(BASE + "/api/saas/membership", headers={"Authorization": "Bearer " + token})
            with urllib.request.urlopen(req, timeout=10) as response:
                refunded = json.loads(response.read())["membership"]
            assert refunded["tier"] == "member", refunded
            evidence["checks"].append("membership_refund_ui_success")
            page.set_viewport_size({"width": 375, "height": 812})
            page.reload(wait_until="networkidle")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            evidence["checks"].append("membership_375_no_overflow")
            assert not errors, errors
            context.close()
            browser.close()
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
        psql("postgres", f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
        (OUT / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False))


if __name__ == "__main__":
    main()
