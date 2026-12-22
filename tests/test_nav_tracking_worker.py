"""Worker 净值跟踪执行器与状态原子提升测试（不依赖真实行情库）。"""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from quant_research_engine.worker import nav_tracking as wnav


class _FakeRoller:
    RUNS_ROOT = None  # patched per test

    @staticmethod
    def freeze_state_to_dict(state):
        return {"freeze_date": state["freeze_date"].isoformat(),
                "portfolio_total_equity": state["portfolio_total_equity"], "tag": state.get("tag", 0)}

    @staticmethod
    def freeze_state_from_dict(data):
        from datetime import date as _d
        return {"freeze_date": _d.fromisoformat(str(data["freeze_date"])[:10]),
                "portfolio_total_equity": data["portfolio_total_equity"], "tag": data.get("tag", 0)}

    @staticmethod
    def reconstruct_states(artifacts_dir):
        return {"freeze_date": date(2026, 10, 30), "portfolio_total_equity": 200000.0, "tag": 0}

    @staticmethod
    def resolve_run_dir(job, runs_root=None):
        return job["_artifacts_dir"]

    @staticmethod
    def latest_trade_date(store):
        return date(2026, 11, 4)

    @staticmethod
    def advance_freeze_state(job, store, state, target_date, log=None):
        assert state["freeze_date"] < target_date or state["tag"] > 0
        # 新状态推进到 target_date，但组合推进比例 = 权益 / 初始权益
        next_state = {"freeze_date": target_date,
                      "portfolio_total_equity": 210000.0 if state["tag"] == 0 else 220500.0,
                      "tag": state["tag"] + 1}
        rows = [{"trade_date": "2026-11-03", "equity": next_state["portfolio_total_equity"],
                 "daily_return": 0.05, "cash": 10000.0, "market_value": 200000.0,
                 "n_positions": 2, "n_entries": 2, "n_exits": 1,
                 "events": [{"ts_code": "000001.SZ", "side": "buy", "price": 10, "quantity": 100}]}]
        return rows, next_state, {"rows_to_push": 1}


@pytest.fixture()
def fake_env(tmp_path, monkeypatch):
    (tmp_path / "runs").mkdir()
    art = tmp_path / "runs" / "run1" / "artifacts"
    art.mkdir(parents=True)
    monkeypatch.setenv("QRE_NAV_STATE_DIR", str(tmp_path / "states"))
    monkeypatch.setenv("QRE_MARKET_DB_URL", "postgresql://unused")
    fake = SimpleNamespace(
        RUNS_ROOT=tmp_path / "runs",
        freeze_state_to_dict=_FakeRoller.freeze_state_to_dict,
        freeze_state_from_dict=_FakeRoller.freeze_state_from_dict,
        reconstruct_states=_FakeRoller.reconstruct_states,
        resolve_run_dir=_FakeRoller.resolve_run_dir,
        latest_trade_date=_FakeRoller.latest_trade_date,
        advance_freeze_state=_FakeRoller.advance_freeze_state,
    )
    monkeypatch.setattr(wnav, "_load_roller", lambda: fake)
    monkeypatch.setattr(wnav, "_make_store", lambda: object())
    monkeypatch.setattr(wnav, "_benchmark_close", lambda store, d: 3000.0 if d else None)
    job = {
        "id": 9001, "kind": "nav_tracking",
        "strategy": {"yaml": "experiment:\n  name: s\n"},
        "params": {"nav_tracking_id": 7, "binding_version": 2, "base_job_id": 5,
                   "base_run_id": "run1", "base_params": {"mode": "batch"}},
        "_artifacts_dir": art,
    }
    return job, tmp_path / "states"


def test_candidate_state_and_original_freeze_anchor(fake_env):
    job, state_dir = fake_env
    p1 = wnav.execute_nav_tracking_job(job)
    official = state_dir / "tracking_7_v2.json"
    assert not official.exists(), "回传确认前不得替换正式状态"
    assert p1["_nav_state_candidate"] != str(official)
    info = p1["nav_tracking"]
    assert info["freeze_date"] == "2026-10-30"
    assert info["freeze_equity"] == 200000.0
    assert info["benchmark_base_close"] == 3000.0
    assert info["rows"][0]["trade_date"] == "2026-11-03"
    assert p1["summary"]["rows"] == 1

    # 模拟 daemon 收到 meta 确认后提升正式状态，下一次复用正式状态
    assert wnav.promote_state_candidate(p1) is True
    assert official.exists()
    p2 = wnav.execute_nav_tracking_job(job)
    # 即使复用推进后的 state，锚点仍是基线冻结日与冻结权益
    assert p2["nav_tracking"]["freeze_date"] == "2026-10-30"
    assert p2["nav_tracking"]["freeze_equity"] == 200000.0


def test_promote_rejects_outside_state_dir(fake_env, tmp_path):
    _, state_dir = fake_env
    state_dir.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside.json"
    outside.write_text("{}")
    cand = state_dir / "cand.json"
    cand.write_text("{}")
    with pytest.raises(RuntimeError):
        wnav.promote_state_candidate({"_nav_state_candidate": str(cand), "_nav_state_target": str(outside)})


def test_real_load_roller_importlib_registers_sys_modules():
    sr = wnav._load_roller()
    assert callable(sr.advance_freeze_state) and callable(sr.freeze_state_to_dict)
