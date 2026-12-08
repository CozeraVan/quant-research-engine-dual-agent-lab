from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "refresh_saved_stock_pools.py"
SPEC = importlib.util.spec_from_file_location("refresh_saved_stock_pools", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_refresh_uses_worker_channel_and_limit(monkeypatch):
    calls = []
    monkeypatch.setattr(module, "_http_json", lambda *args: calls.append(args) or {
        "ok": True, "enqueued": 2, "jobs": [{"pool_id": 1}, {"pool_id": 2}]
    })
    result = module.refresh_saved_stock_pools(25, "https://example.test/", "token")
    assert result["enqueued"] == 2
    assert calls == [(
        "POST", "https://example.test/api/saas/internal/saved-stock-pools/refresh-all",
        "token", {"limit": 25},
    )]


def test_dry_run_does_not_post(monkeypatch):
    monkeypatch.setattr(module, "_http_json", lambda *args: pytest.fail("dry-run must not POST"))
    result = module.refresh_saved_stock_pools(100, "https://example.test", "token", dry_run=True)
    assert result == {"ok": True, "dry_run": True, "enqueued": 0}


def test_limit_is_validated():
    with pytest.raises(ValueError):
        module.refresh_saved_stock_pools(0, "https://example.test", "token")
    with pytest.raises(ValueError):
        module.refresh_saved_stock_pools(501, "https://example.test", "token")
