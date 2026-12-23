# CR-2026-12-23 回测横向对比 Compare 与市场看板（聚类动量 / 大盘风险）上公网

## 背景与用户指令
用户审阅 8080 功能公网化盘点后指示：“按推荐的去做，先完善功能和 UI 设计，然后再上公网”。
批准范围：
1. 回测结果横向对比 Compare（公网 ECS 闭环，不依赖本机行情库）。
2. 修复大盘风险风向标空值根因后，与聚类动量一起通过“本机日更→ECS 轻量快照”上公网，公开只读（兼顾引流与 SEO）。
3. 不做自定义因子公网直写晋升、不做四关深度验证公网化、不把 8080 运维写接口暴露公网。

## 1. 大盘风险风向标空值根因与修复
- 根因：`qre-barometer.timer` 工作日 18:30（随机延迟 5min）运行，而写 `public.stock_daily` 的 `quant-ts-daily.service` 常运行至 19:00 之后（2026-12-23 实际 16:30:09–19:20:56）。18:33 计算时收益面板无当日索引，`_series_at` KeyError 全返 None，生成 `n_stocks=NULL, median_sigma=NULL, warmup=true` 的 market 行并 upsert 落库、退出码 0。库中 12-16、12-21、12-23 即此残留。
- 修复（`risk/barometer_job.py`）：
  - `MIN_READY_STOCKS=1000`；`wait_until_market_ready` 同时等待 `stock_daily`（pct_chg 非空）与 `reference.daily_basic` 行数达标，超时抛 `TimeoutError` 退出非零。
  - `assert_market_rows_complete` 在 `run_range` 每次 `upsert_daily` 前强制校验所有 market 行 `n_stocks` 与 `median_sigma` 非 None（历史分位 warmup 致 total_score=None 不受影响），否则整批拒绝写入。
  - CLI 新增 `--wait-minutes`（默认 0 不影响手工回填）与 `--poll-seconds`；systemd drop-in 设 `--wait-minutes 150 --poll-seconds 60`、`TimeoutStartSec=10800`，并用项目 `.venv/bin/python` 替代 `uv run`。
- 读取侧（`gui/market_risk.py`）：`market_risk_overview` 只取截面指标与 total_score 完整的 market 行，返回 `latest_date`（最近完整有效日）、`latest_overall_date`、`partial_latest_ignored`；避免任何残留空日进入卡片与 252 日序列。
- 数据修复：先备份 `market_risk.daily` 12-16~12-23 全部 678 行至 `/home/van/quant-workspace/backups/barometer-null-fix-20261223/market_risk_daily_rows.csv`，再以官方幂等 `run_range(2026-12-16, 2026-12-23, chunk='all')` 重算。

## 2. 回测对比 Compare 合同
- 页面：`GET /saas/compare`（公开页面壳，接口按归属鉴权；`job_compare.html` 模板）。导航：顶栏不动拥挤度，个人中心下拉加「回测对比」，回测记录工具栏加「回测对比」按钮，Compare 页与 `/saas/market-boards` 互链。
- 接口：`GET /api/saas/compare?jobs=<id1,id2[,id3,id4]>`。
  - ID 去重保序，数量须 2~上限；非数字 400。
  - 逐个复用闭包 `_require_completed_result(job_id)`：本人 completed 放行、他人 404、匿名非本人/非 showcase 401、未完成 409、verified showcase 所有人只读放行（支持对比经典策略）。
- 权益 `max_compare_jobs`（R-ADMIN-001 9090 同源）：
  - `membership.py` `POLICY_INT_KEYS` 增加 `max_compare_jobs`；默认值 guest=2、member=2、paid=4、starter=4、advanced=4、diamond=4。
  - `tier_policies` 自愈补列（仅首次加列按默认值回填，不覆盖管理员后续修改；0=回退角色默认而非不限）；API 非 admin 生效值夹在 [2,8]，admin 固定 8（在 9090 tip 明示）。
  - `_get_policy`、console GET/POST 与 `console.html` 同步加该列（范围 0~8）。
  - 超限返回 403 `code="compare_limit_exceeded"` 及 `max_compare_jobs`，前端给升级会员入口（复用 `membership.html?sku=&next=` 安全参数约定时仅带 `next=/saas/compare`，不强制 sku）。
- 指标口径（严禁分裂）：
  - 表格 = **各任务自身完整区间口径**（列头注明“完整区间指标”，各任务卡片标明 `date_start ~ date_end` 与股票数）：总收益、超额收益(VS上证)、基准收益、年化、最大回撤、夏普、索提诺、胜率、盈亏比、交易笔数、平均持股天数、总磨损。数值优先取 `chart_data.metrics`（与结果页指标卡同源，其中超额=策略总收益−同区间上证指数首末有效收盘涨幅），交易/索提诺/盈亏比/总成本取 `result_summary`。
  - 曲线 = **共同重叠交易日交集**，每个任务 `cumret` 在重叠起点按比例归零：`r_t'=(1+r_t)/(1+r_0)-1`；同时给出上证指数曲线（`benchmarks['000001.SH'].closes` 在共同交易日按首值归一），同一终点满足“曲线策略收益 − 曲线基准收益 ≈ 重叠区间超额”。当各任务区间完全相同时，曲线起点=0 终点与表格总收益一致。若重叠交易日 <5 天返回 400 明确报错；>800 个共同交易日等距抽样并保留首尾（`sampled=true`），在标题 tip 说明抽样与归零口径，不使用灰字备注。

## 3. 市场看板（快照推送 + 公网只读）
- 表 `market_board_snapshots`（写入 `cloud_schema.sql` 并由应用幂等 `CREATE TABLE IF NOT EXISTS`）：`board TEXT PK`（白名单 `market_risk` / `momentum`）、`source_date TEXT NOT NULL`、`payload JSONB NOT NULL`、`pushed_at TIMESTAMPTZ DEFAULT now()`。应用自建表故 owner=应用角色，无跨属主 ALTER 问题。
- 推送接口 `POST /api/saas/internal/market-boards/snapshot`：`_check_worker_auth`（`X-Worker-Token`）鉴权；校验 board 白名单、`source_date` 日期格式、payload dict、JSON ≤ 2 MiB；`ON CONFLICT DO UPDATE ... WHERE existing.source_date <= EXCLUDED.source_date` 防乱序旧快照回滚新数据（相等允许重推修正）。
- 读取接口 `GET /api/saas/market-boards/<board>`：公开只读，60s 进程缓存，无快照返回 `{ok:true, empty:true}` 由页面空态承接，不抛 500。
- 本地脚本 `scripts/push_market_boards.py`：
  - 复用 `showcase_roller.load_worker_env` 与 `_http_json`（自动加载 `/etc/qre-saas-worker.env`，不打印任何 token）。
  - `market_risk` payload：用 `QRE_MARKET_DB_URL`（缺省 `postgresql+psycopg:///tushare_data`）调 `market_risk_overview()`，裁剪 `market` 卡片与 `industries` 必需数值字段、252 日 series。
  - `momentum` payload：调 `pool_momentum_overview()`，按模块自带 `sort_rows(fwd_ret_50)` 与 `sort_by_acceleration` 裁剪 concept/state 各 Top50 精选字段 + `avoid` Top10 + 全量截面计算的 `summary`（数值四舍五入 6 位，总体积 <200KB）。`source_date` 取 `latest_date_overall`，payload 内保留 `latest_date`（fwd 已补齐榜单日）与 `fwd_lag`。
- 调度接线（`ExecStartPost` 一律 `-` 前缀失败隔离）：
  - `qre-barometer.service` drop-in：就绪等待 ExecStart + 完成后推送 `market_risk`。
  - `cluster-ashare-daily.service` drop-in：`pool_momentum` 之后追加推送 `momentum`。
- 公网页面 `/saas/market-boards`（`market_boards.html`，公开只读，`?tab=risk|momentum`）：
  - 顶栏新增 1 个入口「市场看板」(`data-nav="boards"`)；加入 `sitemap.xml`。
  - Tab1 大盘风险：综合风险分/波动率中位数/平均相关性/VaR突破占比 4 KPI + 预警灯（tip 解释分位口径与预警阈值，非投资建议）；252 日曲线指标切换；105 行业风险排行表（默认风险分降序，可展开全部）。若有 `partial_latest_ignored` 用徽章+tip 明示“当日截面生成中，当前展示最近完整交易日 YYYY-MM-DD”。
  - Tab2 聚类动量：指标口径徽章与 tip（fwd_ret_w 前瞻等权口径、T+1 补齐说明、concept 当前快照前视偏差提示）；Top 加速度与 Top 速度视图切换、Top15 横向条形图 + 明细表（3/5/20/50 日前瞻收益、速度/加速度排名、共振标记）；底部回避 Bottom10 卡片（tip 说明历史统计 NW t 与 20 日后衰减结论，不作收益承诺）。`state` 池列表为空时不渲染该切换分区。
  - 全部解释文字使用 `tip-trigger` + `data-tip`（R-UI-001），禁灰字备注，配色用 `var(--lav)`/`--up`/`--down` 等既有 token，本地 ECharts（禁 CDN），375px 无横溢。

## 4. 验收与发布边界
- 新增测试先 RED 后 GREEN，覆盖：compare 权限上限/IDOR 404/重叠不足/曲线归零与表口径一致/区间相同时末端=总收益；快照 push 鉴权/白名单/超限/乱序拒绝/读取空态；momentum 裁剪体积与全量 summary 正确；模板 JS 语法/灰字守卫/静默 catch 守卫全绿。
- 遵循 R-DEPLOY-001：本地测试与浏览器浅色系/375px 验收后备份部署 ECS，跑首次推送并用公网 curl/Chromium 复核；未经用户人工验收不 commit / 不 push。
