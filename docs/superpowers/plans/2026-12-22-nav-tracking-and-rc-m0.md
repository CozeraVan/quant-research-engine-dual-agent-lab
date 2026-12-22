# Nav Tracking Slots and RC M0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按方案A上线不改会员价格的净值跟踪槽位，并提供不扣费的单次任务RC监测展示。

**Architecture:** 复用`showcase_roller`状态重建与逐bar撮合逻辑，增加可持久化推进；SaaS以专用light任务和binding_version驱动跟踪日表，Worker候选状态确认后提交。RC由父进程采原始指标、SaaS统一公式重算。

**Tech Stack:** Python、Flask、SQLAlchemy/PostgreSQL、multiprocessing、pytest、服务端Jinja模板JS。

## Global Constraints

- 会员月费、现有回测扣次/分池、支付开关完全不改；自动净值日更不扣RC且不进`/api/results`。
- 9.9元扩展槽不上架商品；扩展槽文案标注“后续可选扩展”，本轮仅套餐内含槽位。
- 用户只操作本人资源；公开/分享页不泄露内部跟踪与机器资源明细；权限与配额同步9090。
- 新UI禁止灰色小字备注，说明用`tip-trigger + data-tip`；先部署验收，未经用户人工验收不commit/push。

---

### Task 1: 可持久化增量滚动内核

**Files:**
- Modify: `scripts/showcase_roller.py`
- Test: `tests/test_nav_roller_incremental.py`（新建）

**Interfaces:**
- Consumes: 既有`FreezeState`、`reconstruct_states`、`roll_symbol`、`aggregate_portfolio`。
- Produces: `RolledDay`新增可选字段`entry_date/entry_price/bars_held/pending_sell/events`；`advance_freeze_state(job, store, state, target_date, log=print) -> tuple[list[dict], FreezeState, dict]`；`freeze_state_to_dict/from_dict`实现可移植JSON状态。

- [ ] 写测试：构造2股合成OHLC与状态，一次性推进D0→D5与D0→D2、持久化JSON→D5逐行比较`trade_date/daily_return/equity/n_entries/n_exits`及成交事件一致；重新载入JSON状态推进不产生重复日。
- [ ] 运行`uv run pytest tests/test_nav_roller_incremental.py -q`，确认缺接口失败。
- [ ] 最小实现字段、事件采集、JSON序列化与`advance_freeze_state`，并保证旧`roll_job`返回结构不变、既有roller测试通过。

### Task 2: SaaS槽位策略、跟踪API与专用任务回传

**Files:**
- Modify: `src/quant_research_engine/gui/saas/membership.py`
- Modify: `src/quant_research_engine/gui/saas/app.py`
- Modify: `src/quant_research_engine/worker/capacity.py`
- Modify: `deploy/saas/cloud_schema.sql`
- Create: `src/quant_research_engine/gui/saas/nav_tracking.py`（纯表DDL/序列化/入队/upsert辅助）
- Test: `tests/test_nav_tracking_api.py`（新建）

**Interfaces:**
- Consumes: `strategy`/`jobs`/`results`归属与基线字段、`_get_policy`、`membership.effective_tier`。
- Produces: `max_nav_trackings` policy；5组用户跟踪API、内部refresh-all、`kind='nav_tracking'`结果特殊落库；`classify_job_weight('nav_tracking',{})=='light'`及`capacity.job_tier`返回light。

- [ ] 写真实PG测试：默认槽位guest0/member1/starter2/advanced6/diamond20、价格常量不变；他人策略/base job 404；超额403；base非batch或带trailing_stop拒绝；同参重复开启幂等；暂停释放槽位、resume不耗换绑、rebind每月第5次拒绝；active任务入队不重复。
- [ ] 跑RED；实现schema与`nav_tracking.py`辅助、CRUD、`_enqueue_nav_job`（priority=-5、weight_class light、quota_pool nav_track、binding_version写input_snapshot）、内部refresh-all。修改`api_result_meta`开头对`kind=='nav_tracking'`分流到`_finish_nav_tracking_job`：校验job归属与binding_version，upsert日表并置job completed，不插`results`、不写SU。`quota_pool='nav_track'`也确保其余计量路径不误扣。
- [ ] 修改`console/policies` GET/UPDATE及`console.html`列纳入`max_nav_trackings`，9090显示同源值；跑测试GREEN。

### Task 3: Worker执行器、状态确认提交与日更触发

**Files:**
- Create: `src/quant_research_engine/worker/nav_tracking.py`
- Modify: `src/quant_research_engine/worker/runner.py`
- Modify: `src/quant_research_engine/worker/daemon.py`
- Create: `scripts/refresh_nav_trackings.py`
- Create: `deploy/scheduling/nav-tracking-daily.conf`
- Test: `tests/test_nav_tracking_worker.py`（新建）

**Interfaces:**
- Consumes: job `params.nav_tracking_id/binding_version/base_job_id/base_run_id/base_params/last_daily`，Worker env `QRE_MARKET_DB_URL`。
- Produces: `execute_nav_tracking_job(job) -> payload`（`nav_tracking`负载、`files=[]`、`_nav_candidate_state`和`_nav_state_target`仅本地内部键）；`commit_nav_candidate(candidate,target)`；`refresh_nav_trackings(...)`。

- [ ] 写测试：mock store与roller返回合成行；首次生成状态与日线payload；候选文件在提交前不影响正式状态；重复运行幂等；daemon在`meta`返回成功后替换正式状态、meta失败不替换；并发/重跑不覆盖其他tracking。
- [ ] 跑RED后实现；`runner.execute_job`在处理stock_pool分支旁接`nav_tracking`；`client.report_result`忽略内部下划线键（现有白名单天然忽略）；`daemon._report_results`在meta成功且`meta.status=='completed'`且本地目标路径属于安全nav目录时原子提交候选状态，且清理work_base仍可正常completed。`scripts/refresh_nav_trackings.py`复用worker token与dry-run。

### Task 4: 用户跟踪页、入口和价格表展示

**Files:**
- Create: `src/quant_research_engine/gui/saas/templates/nav_tracking.html`
- Modify: `src/quant_research_engine/gui/saas/app.py`（页面路由与`/api/saas/strategies/<id>/detail`附带本人跟踪摘要）
- Modify: `src/quant_research_engine/gui/saas/templates/strategy.html`
- Modify: `src/quant_research_engine/gui/saas/templates/job.html`
- Modify: `src/quant_research_engine/gui/saas/templates/_records_body.html`
- Modify: `src/quant_research_engine/gui/saas/templates/membership.html`
- Test: `tests/test_nav_tracking_ui.py`（新建）

**Interfaces:**
- Consumes: Task 2用户API与`/api/saas/membership`中同源策略。
- Produces: `/saas/nav-tracking`（支持`?focus=`与`?strategy=`）及跟踪CRUD界面。

- [ ] 写模板与Node harness测试：页面无灰色小字类新增、含tip-trigger；开启/暂停/恢复/刷新/rebind调用正确端点；job页仅登录full结果可开启当前任务基线；会员价格字符串不变。
- [ ] 跑RED后实现页面与入口；跑模板JS语法、静默失败守卫和375px Playwright检查。

### Task 5: M0只读RC监测展示

**Files:**
- Create: `src/quant_research_engine/gui/saas/rc_pricing.py`
- Create: `src/quant_research_engine/worker/resource_usage.py`
- Modify: `src/quant_research_engine/worker/slots.py`
- Modify: `src/quant_research_engine/worker/client.py`
- Modify: `src/quant_research_engine/worker/daemon.py`
- Modify: `src/quant_research_engine/gui/saas/app.py`
- Modify: `src/quant_research_engine/gui/saas/templates/job.html`
- Test: `tests/test_rc_m0_monitoring.py`（新建）

**Interfaces:**
- Produces: `rc_pricing.compute_rc(T,M,IO,TR,discount=1.0) -> dict`；`ResourceTracker`输出原始快照；表`job_resource_metrics(job_id PK, user_id, raw_json, state, rc_value, updated_at)`；API job视图增加本人可见`resource_usage`。

- [ ] 写测试：公式锚点与最低5000/取整；合成进程快照进程树`read_bytes`不串PID；心跳seq防旧值覆盖；客户端meta/fail白名单透传`resource_usage`；服务端重算忽略客户端伪造rc；结果只本人可读，公开/分享不出现。
- [ ] 跑RED后实现Tracker（写`work_base/resource_live.json`、正常payload附`resource_usage`、异常挂同名属性），daemon `_beat_once`附资源、client meta/fail显式转发；服务端`job_resource_metrics` upsert与API附带。
- [ ] 在`job.html`现有poll结果渲染中更新“资源消耗”卡：运行显示实时暂估、完成显示最终实测并加`模拟·未扣费`badge，分项明细用tip-trigger解释。

### Task 6: 全量验证、部署与文档

**Files:**
- Modify: `docs/agent/{04_TASK_HANDOFF,05_PROGRESS,09_CODING_HANDOFF,10_REVIEW_REPORT,11_AGENT_STATE,58_STRATEGY_NAV_TRACKING_PRICING_2026-12-22}.md`

- [ ] 跑定向测试、模板JS/静默守卫、全量`uv run pytest -q`全绿。
- [ ] 备份ECS schema/相关文件并由postgres幂等apply schema，使用`deploy/saas/deploy-ecs.sh`部署SaaS与模板；本机同步worker代码、安装`nav-tracking-daily.conf`到panel服务drop-in、`daemon-reload`并重启本机worker，确认active。
- [ ] 以隔离/临时测试数据验收用户创建与暂停/换绑接口和权限；只读选一个已有小/全量completed run验证Worker滚动器干跑（非全量新回测）。公网`/healthz`与匿名权限验证，结果写长期文档，停在人工验收，不commit。
