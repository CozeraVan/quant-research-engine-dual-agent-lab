"""冒烟审核真实 Chromium 验收：隔离库、协议模拟结果，不执行真实全量回测。"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
BASE = "http://127.0.0.1:8097"
DB = "qre_smoke_review_browser"
OUT = ROOT / ".tmp" / "smoke-review-browser"
WORKER_TOKEN = secrets.token_hex(16)  # test fixture：仅隔离库的随机测试凭据


def psql(db: str, sql: str) -> str:
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", "-tAc", sql],
                          check=True, capture_output=True, text=True).stdout.strip()


def post(path: str, body: dict, *, user: bool = True):
    headers = {"Content-Type": "application/json", "X-User-Id": "1" if user else "2"}
    if path.startswith("/api/worker"):
        headers = {"Content-Type": "application/json", "X-Worker-Token": WORKER_TOKEN}
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.loads(response.read() or b"{}")


def make_smoke(name: str) -> int:
    created = post("/api/saas/jobs", {
        "yaml": "signal:\n  entry: 'true'\n", "kind": "smoke", "name": name,
        "review_required": True,
        "params": {"codes": ["000001.SZ"], "start": "2020-01-01", "end": "2025-12-31"},
    })
    job_id = created["job_id"]
    for _ in range(8):
        claimed = post("/api/worker/jobs/claim", {"worker_id": "smoke-browser"})
        if (claimed.get("job") or {}).get("id") == job_id:
            break
    else:
        raise AssertionError(f"未认领到冒烟任务 {job_id}")
    chart = {"metrics": {"total_return": 0.2, "excess_return": 0.05, "sharpe": 1.2},
             "dates": ["2026-01-05", "2026-01-06"], "equity": [100000, 100100],
             "cumret": [0, 0.001], "drawdown_pct": [0, 0],
             "trades": {"points": [{"symbol": "000001.SZ", "entry_date": "2026-01-05",
                                    "exit_date": "2026-01-06", "net_return": 0.001}]}}
    completed = post(f"/api/worker/jobs/{job_id}/result/meta", {
        "worker_id": "smoke-browser", "summary": {"strategy_total_return": 0.2},
        "chart_data": chart, "data_until": "2026-01-06", "files": []})
    assert completed["status"] == "completed"
    return job_id


def login(page) -> None:
    result = page.evaluate("""async () => {
      const sent=await fetch('/api/saas/auth/code',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target:'13600000061'})});
      const code=await sent.json();
      const logged=await fetch('/api/saas/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target:'13600000061',code:code.dev_code})});
      const data=await logged.json(); if(data.token) localStorage.setItem('saas_token',data.token); return data;
    }""")
    assert result.get("token"), result


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    psql("postgres", f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
    psql("postgres", f"CREATE DATABASE {DB}")
    subprocess.run(["psql", f"postgresql:///{DB}", "-v", "ON_ERROR_STOP=1", "-f", "deploy/saas/cloud_schema.sql"],
                   cwd=ROOT, check=True, capture_output=True)
    psql(DB, "INSERT INTO users (id,phone) VALUES (1,'13600000061'),(2,'13600000062')")
    env = os.environ.copy()
    env.update({"PYTHONPATH": str(ROOT / "src"), "SAAS_DB_URL": f"postgresql+psycopg:///{DB}",
                "SAAS_AUTH_CHANNEL": "stub", "SAAS_STUB_ECHO": "1", "SAAS_DEV_AUTH": "1",
                "SAAS_WORKER_TOKEN": WORKER_TOKEN, "SAAS_UPLOAD_DIR": str(OUT / "uploads")})
    app_code = "from quant_research_engine.gui.saas import create_saas_app; create_saas_app().run(host='127.0.0.1',port=8097)"
    server = subprocess.Popen([str(ROOT / ".venv/bin/python"), "-c", app_code], cwd=ROOT, env=env,
                              stdout=(OUT / "server.log").open("w"), stderr=subprocess.STDOUT)
    evidence = {"checks": [], "js_errors": []}
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(BASE + "/saas/login", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.on("pageerror", lambda error: evidence["js_errors"].append(str(error)))
            page.goto(BASE + "/saas/new", wait_until="networkidle")
            login(page)
            approved = make_smoke("approve-path")
            page.goto(f"{BASE}/saas/jobs/{approved}", wait_until="networkidle")
            page.wait_for_selector("#smoke-review-card:not(.hidden)", timeout=20000)
            page.wait_for_selector("#result-area:not(.hidden)", timeout=20000)
            assert "等待你的确认" in page.locator("#smoke-review-status").text_content()
            page.screenshot(path=str(OUT / "smoke-review-result.png"), full_page=True)
            page.goto(BASE + "/saas/new", wait_until="networkidle")
            page.wait_for_selector("#pending-smoke-reviews:not(.hidden)", timeout=10000)
            page.click("#pending-smoke-list a")
            page.wait_for_url(f"**/saas/jobs/{approved}", timeout=10000)
            page.wait_for_selector("#smoke-review-card:not(.hidden)", timeout=10000)
            evidence["checks"].append("pending_review_rediscovered")
            page.click("#btn-smoke-approve")
            page.wait_for_url(f"**/saas/jobs/{approved + 1}", timeout=10000)
            full = psql(DB, "SELECT params FROM jobs WHERE kind='full' ORDER BY id DESC LIMIT 1")
            assert json.loads(full)["codes"] == ["000001.SZ"]
            assert psql(DB, "SELECT status FROM smoke_reviews WHERE job_id=" + str(approved)) == "approved"
            evidence["checks"].append("result_visible_then_approve_same_input")

            rejected = make_smoke("reject-path")
            page.goto(f"{BASE}/saas/jobs/{rejected}", wait_until="networkidle")
            page.wait_for_selector("#smoke-review-card:not(.hidden)", timeout=20000)
            page.click("#btn-smoke-reject")
            page.wait_for_url("**/saas/new?strategy=*", timeout=10000)
            assert psql(DB, "SELECT status FROM smoke_reviews WHERE job_id=" + str(rejected)) == "rejected"
            assert int(psql(DB, "SELECT count(*) FROM jobs WHERE kind='full'")) == 1
            evidence["checks"].append("reject_without_full_job")
            assert not evidence["js_errors"], evidence["js_errors"]
            browser.close()
    finally:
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
