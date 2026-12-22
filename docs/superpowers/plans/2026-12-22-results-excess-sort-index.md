# Results Excess Sort Index Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用真实数值列和复合索引替换 `/api/results` 的 JSONB 超额收益排序，不改变接口与收益口径。

**Architecture:** 在 `results` 增加可空派生列，结果回传时从同一 chart metrics 写入；列表只替换排序键。生产先加列并同源回填，再建索引和部署应用。

**Tech Stack:** Python、Flask、SQLAlchemy、PostgreSQL、pytest。

## Global Constraints

- 保持 `DESC NULLS FIRST`、`ASC NULLS LAST`、SQL 分页和稳定 tie-breaker。
- 不修改 summary、chart_data、行情、因子或用户数据，不跑回测。
- 先部署并验收，未经用户再次批准不 commit/push。

---

### Task 1: 真实列、回传同步与列表排序

**Files:**
- Modify: `deploy/saas/cloud_schema.sql`
- Modify: `src/quant_research_engine/gui/saas/app.py`
- Test: `tests/test_gui_saas.py`

**Interfaces:**
- Consumes: 既有 `chart_data["metrics"]["excess_return"]` 与 `api_result_meta` 事务。
- Produces: `results.excess_return: float | None` 及索引 `idx_results_user_excess_return`。

- [ ] **Step 1: 写失败测试**

在 `TestResults` 增加真实列断言：两个回传结果分别为 0.3/0.1，数据库列必须相同；缺失、空字符串、非法值及非有限值为 NULL。扩展源码守卫，要求排序使用 `r.excess_return`，禁止 JSONB 表达式排序。

```python
with engine.connect() as conn:
    stored = conn.execute(text(
        "SELECT job_id, excess_return FROM results ORDER BY job_id"
    )).all()
assert [(row[0], row[1]) for row in stored] == [(j1, 0.3), (j2, 0.1)]
```

- [ ] **Step 2: 验证 RED**

Run: `uv run pytest tests/test_gui_saas.py::TestResults::test_list_sort_pagination tests/test_gui_saas.py::test_results_list_does_not_load_full_chart_data -q`
Expected: 旧 schema 无列或旧排序表达式导致失败。

- [ ] **Step 3: 最小实现**

Schema：

```sql
ALTER TABLE results ADD COLUMN IF NOT EXISTS excess_return DOUBLE PRECISION;
CREATE INDEX IF NOT EXISTS idx_results_user_excess_return
    ON results (user_id, excess_return DESC NULLS FIRST, job_id DESC);
```

应用增加安全转换：

```python
def _finite_metric(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None
```

`api_result_meta` 与旧单包 `api_report_result_legacy` 均将 `_finite_metric((chart_data.get("metrics") or {}).get("excess_return"))` 写入 insert/update；列表排序改为：

```python
order_by = "ORDER BY r.excess_return " + direction + " NULLS " + nulls + ", j.created_at DESC, j.id DESC"
```

- [ ] **Step 4: 验证 GREEN 与回归**

Run: `uv run pytest tests/test_gui_saas.py tests/test_result_upload_error_classes.py tests/test_result_upload_terminal_progress.py tests/test_saas_result_contract.py tests/test_saas_access_hardening.py -q`
Expected: 全通过。

### Task 2: 生产迁移、部署与长期记忆

**Files:**
- Modify: `docs/agent/04_TASK_HANDOFF.md`
- Modify: `docs/agent/05_PROGRESS.md`
- Modify: `docs/agent/09_CODING_HANDOFF.md`
- Modify: `docs/agent/10_REVIEW_REPORT.md`
- Modify: `docs/agent/11_AGENT_STATE.md`
- Modify: `docs/agent/14_LAUNCH_ROADMAP.md`

**Interfaces:**
- Consumes: Task 1 的列、索引和应用读取逻辑。
- Produces: 可回滚的生产部署与性能证据。

- [ ] **Step 1: 生产备份与计数**

备份结果表定义及 `job_id`、派生值审计，不复制或输出用户隐私。分别统计有效数值、缺失值、待回填值，预期迁移只改变派生列。

- [ ] **Step 2: 加列、回填、审计和索引**

先 `ADD COLUMN IF NOT EXISTS`；仅用同一 JSONB 表达式回填有效数值，空字符串仍为 NULL。对账派生列与 chart metrics 不一致数为 0，再创建复合索引。

- [ ] **Step 3: 部署与验证**

Run: `./deploy/saas/deploy-ecs.sh src/quant_research_engine/gui/saas/app.py`
Expected: 服务 active，公网 `/healthz`=200、匿名 `/api/results`=401；同账号同参数排序与分页不变，执行计划不再按 JSONB 表达式计算排序键。

- [ ] **Step 4: 文档和最终检查**

记录改动、测试、迁移计数、耗时与回滚路径。运行 `scripts/check-progress-docs.sh`、`scripts/git-finalize-check.sh` 和 `git diff --check`，等待人工验收，不提交。
