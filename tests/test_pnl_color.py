"""板块热力图颜色必须表达盈亏正负，而非相对名次。"""

import json
from pathlib import Path
import shutil
import subprocess

import pytest

JOB = Path("src/quant_research_engine/gui/saas/templates/job.html").read_text(encoding="utf-8")


def test_all_negative_groups_are_green_and_positive_is_red():
    node = shutil.which("node") or "/home/van/codex-local/node-v22/bin/node"
    if not Path(node).exists():
        pytest.skip("node 不可用")
    start = JOB.index("function pnlColor(")
    end = JOB.index("function renderAttribution(")
    source = JOB[start:end]
    script = (
        "const assert = require('node:assert/strict');\n"
        + source
        + "\nconst neg = pnlColor(-11326.39, -8194147.85, -11326.39).match(/\\d+/g).map(Number);"
        + "assert.ok(neg[1] > neg[0], '亏损必须为绿色: ' + neg);"
        + "const pos = pnlColor(100, -100, 100).match(/\\d+/g).map(Number);"
        + "assert.ok(pos[0] > pos[1], '盈利必须为红色: ' + pos);"
        + "const zero = pnlColor(0, -100, 100).match(/\\d+/g).map(Number);"
        + "assert.deepEqual(zero, [245,245,245]);"
    )
    result = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr or result.stdout
