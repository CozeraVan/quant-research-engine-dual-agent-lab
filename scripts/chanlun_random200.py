#!/usr/bin/env python3
"""Reproducible ChanLun smoke gate followed by random-200 five-year backtest."""

from __future__ import annotations

import json
import random
import resource
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

from quant_research_engine.data.postgres import PostgresDataStore
from quant_research_engine.data.settings import DatabaseSettings
from quant_research_engine.data.universe_rules import filter_untrusted_symbols

STRATEGY = Path("strategies/structural/chanlun_b1_b2_b3_daily.yaml")
OUTPUT = Path("outputs/chanlun/20261103_random200")
SEED = "chanlun-random200-20261103"
SMOKE_CODES = 5
FULL_CODES = 200
SMOKE_START = "2025-10-30"
FULL_START = "2021-10-30"
END = "2026-10-30"
MEMORY_LIMIT_BYTES = 12 * 1024**3


def run_stage(name: str, codes: list[str], start: str) -> dict:
    output = OUTPUT / name
    output.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, "-m", "quant_research_engine.apps.cli", "backtest-batch",
        str(STRATEGY), "--start", start, "--end", END, "--codes", *codes,
        "--initial-cash", "100000", "--output-dir", str(output),
    ]

    def limit_memory() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))

    began = time.monotonic()
    with (output / "driver.stdout.log").open("w", encoding="utf-8") as stdout:
        with (output / "driver.stderr.log").open("w", encoding="utf-8") as stderr:
            completed = subprocess.run(
                command, stdout=stdout, stderr=stderr, check=False,
                preexec_fn=limit_memory,
            )
    record = {
        "stage": name,
        "symbol_count": len(codes),
        "codes": codes,
        "start": start,
        "end": END,
        "elapsed_s": round(time.monotonic() - began, 3),
        "returncode": completed.returncode,
        "child_max_rss_kb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "output_dir": str(output),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    (output / "driver_result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in record.items() if k != "codes"}), flush=True)
    if completed.returncode != 0:
        raise RuntimeError(f"{name} failed; see {output / 'driver.stderr.log'}")
    return record


def main() -> int:
    store = PostgresDataStore(DatabaseSettings.from_env())
    metadata = store.load_security_metadata(ts_codes=None)
    pool = sorted(metadata["ts_code"].dropna().astype(str).unique().tolist())
    pool = filter_untrusted_symbols(pool, load_start=date.fromisoformat(FULL_START))
    codes = random.Random(SEED).sample(pool, FULL_CODES)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "selection.json").write_text(
        json.dumps({"seed": SEED, "pool_size": len(pool), "codes": codes}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"event": "selected", "pool_size": len(pool), "codes": FULL_CODES}), flush=True)
    run_stage("smoke_5_1y", codes[:SMOKE_CODES], SMOKE_START)
    run_stage("full_200_5y", codes, FULL_START)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
