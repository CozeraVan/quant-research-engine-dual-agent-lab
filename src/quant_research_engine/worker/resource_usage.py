"""Worker 父进程遥测：按 (pid, starttime) 跟踪进程树 RSS 峰值与 read_bytes 累计。"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_PAGE_SIZE = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096


def _proc_stat_fields(pid: int) -> tuple[int, int] | None:
    """返回 (ppid, starttime)；进程已退出或读取失败返回 None。"""
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        rparen = text.rfind(")")
        rest = text[rparen + 2:].split()
        return int(rest[1]), int(rest[19])
    except (OSError, IndexError, ValueError):
        return None


def _proc_metrics(pid: int) -> tuple[float, int, int] | None:
    """返回 (VmRSS MB, read_bytes, rchar)。"""
    rss_mb = 0.0
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    rss_mb = float(line.split()[1]) / 1024.0
                    break
    except (OSError, ValueError, IndexError):
        return None
    read_bytes = 0
    rchar = 0
    try:
        with open(f"/proc/{pid}/io", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("read_bytes:"):
                    read_bytes = int(line.split()[1])
                elif line.startswith("rchar:"):
                    rchar = int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass  # 内核 hidepid 或进程退出瞬间不可读时保留已读 RSS
    return rss_mb, read_bytes, rchar


class ResourceTracker:
    def __init__(self, root_pid: int):
        self.root_pid = int(root_pid)
        self.t0 = time.monotonic()
        self.seq = 0
        self.peak_rss_mb = 0.0
        self._io_last: dict[tuple[int, int], int] = {}
        self._rchar_last: dict[tuple[int, int], int] = {}
        self._last_rss_current = 0.0

    def _tree_pids(self) -> list[int]:
        entries: list[tuple[int, int, int]] = []
        try:
            names = os.listdir("/proc")
        except OSError:
            return [self.root_pid]
        for name in names:
            if not name.isdigit():
                continue
            pid = int(name)
            st = _proc_stat_fields(pid)
            if st is not None:
                entries.append((pid, st[0], st[1]))
        by_ppid: dict[int, list[int]] = {}
        for pid, ppid, _ in entries:
            by_ppid.setdefault(ppid, []).append(pid)
        found: list[int] = []
        stack = [self.root_pid]
        while stack:
            cur = stack.pop()
            found.append(cur)
            stack.extend(by_ppid.get(cur, ()))
        return found

    def sample(self) -> dict[str, Any]:
        rss_sum = 0.0
        for pid in self._tree_pids():
            m = _proc_metrics(pid)
            if m is None:
                continue
            rss_mb, rb, rc = m
            rss_sum += rss_mb
            st = _proc_stat_fields(pid)
            key = (pid, st[1]) if st is not None else (pid, 0)
            if rb > self._io_last.get(key, 0):
                self._io_last[key] = rb
            if rc > self._rchar_last.get(key, 0):
                self._rchar_last[key] = rc
        self._last_rss_current = rss_sum
        self.peak_rss_mb = max(self.peak_rss_mb, rss_sum)
        self.seq += 1
        return {
            "seq": self.seq,
            "sampled_at": datetime.now(timezone.utc).isoformat(),
            "exec_seconds": round(time.monotonic() - self.t0, 3),
            "rss_current_mb": round(rss_sum, 2),
            "rss_peak_mb": round(self.peak_rss_mb, 2),
            "io_read_gb": round(sum(self._io_last.values()) / (1024 ** 3), 4),
            "rchar_gb": round(sum(self._rchar_last.values()) / (1024 ** 3), 4),
        }

    def write_live(self, work_base: str | Path | None, snap: dict[str, Any]) -> None:
        if not work_base:
            return
        path = Path(work_base) / "resource_live.json"
        tmp = path.with_name(f".resource_live.{os.getpid()}.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            # 遥测文件仅用于心跳展示，目录只读/已清理时不影响回测主流程。
            pass
