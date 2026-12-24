# Agent State

## 2026-12-24 当前小增量：风险对照图 Apple HIG 上下联动改版（已上线待验收未 commit）

- 状态：`market_boards.html` 风险图默认 `riskViewMode='stack'`（2 grid 共享 X 轴 + `axisPointer.link` + `dataZoom xAxisIndex:[0,1]`），分段控件 `.apple-seg`，毛玻璃浮层汇总两值；保留 dual/norm。
- 基线：git HEAD `31fcd63`（本轮及上一轮风险叠加上证均未 commit）；分钟真实回测保持 403 硬关闭。
- 证据：103 passed / 15 skipped；ECS 备份 `/tmp/qre-apple-chart-pre-20261224150400` 与 `/tmp/qre-deploy-20261224T070401Z.bak`；SHA256 `cc31b727864deabe26edd048fe8d223896d8ddaed2403c84cebc0211ec05b9af`；截图 `.tmp/boards-compare-ux/apple_public_live.png`。

## 2026-12-24 当前小增量：风险走势图叠加上证指数同图对照（已上线待验收未 commit）

- 用户要求市场看板风险走势与上证指数同图显示体现嗅探。已完成：本地 `market_risk.py` 增取 `000001.SH` 收盘按日期键对齐（修正了 DESC 起止倒置坑，252/252 非空），推送快照带 `sse_close`，前端支持「双轴真实刻度（紫风险/深墨上证）」与「归一化首值=100（tooltip 同显原值与点位）」切换及滚轮缩放。已部署 ECS 并推送快照，公网真机浏览器实测 2 序列各 252 非空、0 pageerror。当前 git HEAD 为 `31fcd63`，本次 3 文件改动未 commit，等用户看图验收后再提交。

## 2026-12-24 最高优先状态：分钟回测不真实上线，仅做 UI 分离与建设页（已生效，累计未 commit）

- **用户最新拍板（覆盖此前一切分钟上线记录）**：暂停分钟回测上公网的具体进程，当前只是意图；现阶段**只做网站 UI 与结构设计，让分钟和日线分开易区分，分钟先留建设页面而不真实上线**（数据源、撮合鲁棒性等以后再解决）。其他已做功能（看板、对比、指标库、板块下钻、RC 付费说明页、全站 unslop）保留。
- **现网实际状态（已公网实测核验）**：`POST /api/saas/jobs` 带 `1m` 一律返回 **403 `minute_under_construction`**（即使 env `QRE_MINUTE_BACKTEST_ENABLED=1` 也硬拦截、0 写库）；`tick` 返回 **400 `timeframe_not_open`**；本机生产 `qre-saas-worker` 已重启运行**无分钟分支**的原日线 `runner.py`（DB `quota_pool='minute'` 残留 0 条）。新建策略页恢复纯日线（`buildParams()` 不含 `timeframe`），顶部仅放日线标识与专区链接；独立建设页 `GET /saas/minute`（`minute_roadmap.html`）已上线，入口在「更多功能 → 分钟回测（建设中）」。测试锁 `tests/test_minute_saas_integration.py` 防误接回（190 passed 批次通过）。
- 全站 unslop（`saas-unslop.css` 最后加载，不动 24px 卡片合同）与新页面前述功能均在线运行。
- **git 提交状态**：当前 HEAD 仍 `88e2e86`，工作区累计了初版 unslop、板块下钻/指标库、浮窗/四按钮顶栏、billing-help、全站 unslop 与本轮 UI 分离/建设页等多批**已部署未 commit/push** 内容（其中早先真实分钟上线的 `app.py`/`new.html`/`runner.py` 版本已被本轮硬关闭纯净版覆盖部署，不会随提交把真实分钟上线带进仓库——提交时 `app.py`、`new.html`、`worker/runner.py` 工作区即当前已核验的硬关闭版；未挂载原型 `minute_engine.py`/`minute_runner.py` 可视用户意愿决定是否一并提交作研发储备）。待用户验收后统一显式列文件 commit & push，排除游戏快照、日志、`test_gui_admin.py` 等无关脏文件。
## 2026-12-24 当前焦点：分钟级 1m 内测回测与全站 unslop 已上公网（累计未 commit，待用户统一验收）

- 用户最新两大指令均已落地并部署：① 分钟回测开始并入公网，日线默认不变，分钟与未开放的逐笔在 UI/参数/配额/撮合上显著区分；② 新页面 UI 优化与全站 unslop 去 AI 化。
- 分钟一期是**真实在分钟表撮合的内核**（非日线伪装）：独立 `minute_rules`/`minute_engine`/`minute_runner`，A股按交易日 T+1、持仓天数按交易日非 bar 数、前复权锚定真实市价尺度防高价股整手失真、防未来函数 AST 且禁用日线预计算因子列；公网限制 1~10 股/≤60 天/批量模式/登录/每日 20 次独立 `minute` 池（不占日线全量次数与 9.9 券），`tick` 服务端 400 未开放。生产 Worker 已重启并真实跑通受控任务 **1.18s completed**（28 笔闭合交易，+0.86% 总收益、+3.73% 超额），测试行已清理 0 残留；匿名 tick/分钟公网拦截实测 400/403。
- 全站 unslop 新增 `saas-unslop.css` 最后加载（不动 24px 卡片合同/字号行高），修掉表头一排胶囊按钮、showcase 工具栏散架三行、分页不齐与示例灰大胶囊；截图人工确认。
- 全量回归 4208 passed / 0 failed（仅 1 个 Postgres 清理临时库权限 teardown error，该文件单跑 7 passed；白天夜间窗口用例通过）。14 个核心文件与 ECS SHA256 一致，ECS `qre-saas` 与本机 Worker 均 active。
- 当前 HEAD 仍 `88e2e86`，**工作区累计了 unslop 初版、板块下钻/指标库、浮窗/四按钮顶栏、billing-help 说明页、本轮分钟回测与全站 unslop 共多批已部署未提交内容**。建议用户统一验收后一次性（或分逻辑块）显式列文件 commit & push，不要把游戏快照、`test_gui_admin.py`、日志等无关脏文件混入。

## 2026-12-24 当前焦点：RC 与付费说明页 `/saas/billing-help` 已上线（累计待验收未 commit）

- 用户要“RC、付费信息做成专门说明页面便于付费用户检查”。已建公开 SSR 页 `/saas/billing-help`（数值取 `PRODUCTS`/`rc_pricing`/`_get_policy` 代码常量同源 + JS 实时 RC 试算器，与 Python `compute_rc` 浏览器对拍全等），入口挂在会员中心页头、使用说明底部、更多功能下拉与 sitemap，未改任何价格/配额/支付开关。公网真机 Chromium 验证 200、对拍通过、移动 375 无横溢、0 pageerror。
- 同批修复了独立指标详情页被 CSS `{#` 撞 Jinja 注释导致线上 500 的问题（补 Jinja 编译检查防线），公网已恢复 200。
- 当前 HEAD 仍 `88e2e86`，工作区全部累计改动已同步 ECS **未 commit/push**，待用户统一验收后显式提交。最新回滚备份 `/tmp/qre-billing-help-pre-20261224T050923Z`（回滚说明见 `04_TASK_HANDOFF.md` 顶部，勿把旧 `indicator_detail.html` 坏版恢复回去）。

## 2026-12-24 当前焦点：浮窗速查与四按钮顶栏已上公网（累计待人工验收未 commit）

- 用户追加 ① 指标详情做成浮在 factors 页面前的预览小窗；② 顶栏只留「新建策略、个人中心、使用说明、更多功能」四按钮、非核心聚合到「更多功能」。均已实现并部署 ECS（5 文件 SHA256 与本地一致），公网 peek 接口/4 按钮契约/5 页面全过，Chromium 游客+登录态+375px 验证 0 pageerror/0 5xx（报告 `.tmp/boards-compare-ux/report3.json`）。
- 当前 HEAD 仍为 `88e2e86`，工作区含 unslop + 板块下钻/指标库/互链 + 本轮浮窗与顶栏精简，全部已部署 ECS **未 commit/push**，待用户统一验收后一次性显式提交。回滚点：`/tmp/qre-peek-header-pre-20261224T045345Z` 与 `/tmp/qre-deploy-20261224T045347Z.bak`。

## 2026-12-24 当前焦点：板块下钻与指标速查库已上公网（叠加 unslop，待人工验收未 commit）

- 用户批准上一批（已提交推送基线 `88e2e86`）并先要求 unslop 去 AI 化、随后要求：① 板块可点击展开看板块内详情；② 使用说明同步 + 数据库指标标注速查详情页 + 与经典策略互相关联。两项均已完成并部署 ECS。
- 公网新增：看板三表行内点击展开成分股 + `/saas/board-detail` 独立详情页（真实成员快照 110 行业 + 110 可见池，可见覆盖率 0 缺失，首次推送 4.42s 并接入 barometer 日更 `--with-items`）；指标速查库 `/saas/factors` 与详情页 `/saas/factors/<key>`（907 项 SSR 字段标注、同名价格口径消歧、生产 126 策略自动反查互链、90 条双向链接抽检 0 不匹配，`rsi_14` 关联 34 策略、sitemap 新增 907 URL）；`/saas/help` 新增三节 13 项 help 测试全绿。
- 状态：本地测试/守卫与 Chromium（`report2.json`：0 pageerror/0 5xx，移动三页宽度 375）通过，已看图修正移动端 492px 溢出与展开按钮初始隐藏。当前 HEAD 仍为 `88e2e86`，unslop 两模板与本批文件均**已部署公网但未 commit/push**，待用户刷新公网页面验收后再提交。

## 2026-12-24 当前焦点：基线已推送 `88e2e86`；unslop UI 精修已部署公网待验收（未 commit）

- 用户对上一批 Compare + 市场看板明确“批准通过”，已提交并推送 **`88e2e86`** 到 `origin/perf/backtest-10x`（`git-finalize-check.sh` 通过、pre-commit 进度文档检查通过），作为干净回滚点。
- 用户随后要求“利用 unslop 对 UI 去 AI 化”：用 `design-taste-frontend` 技能按 Redesign-Preserve 原则只精修 `job_compare.html` 与 `market_boards.html` 两个模板（去卡片套卡/chip串/逐行圆点/紫底补丁、下划线 Tab、数字右对齐、单色系折线），保留全部 URL/导航名/ID/API 数据口径与品牌紫。本地 Chromium 0 错误零横溢并人工看图通过，已部署 ECS（SHA256 一致，回滚备份 `/tmp/qre-unslop-pre-20261223T174910Z`）。**unslop 改动未 commit/push，待用户刷新公网页面验收后再提交。**

## 2026-12-23 当前焦点：Compare 与市场看板已上公网（待用户人工验收，未 commit/push）

- 用户批准“8080 功能完善并上公网”推荐项：回测横向对比 Compare（`/saas/compare`）、大盘风险风向标 + 聚类动量合并看板（`/saas/market-boards`）。8080 本体仍留本地不对外，未搬因子晋升/深度验证/运维写接口。
- 已按 R-DEPLOY-001 部署 ECS 并首次推送真实快照，12 个远端文件与本地 SHA256 一致，`qre-saas` active；支付开关未动、未跑真实回测、Worker 未重启。状态：**已获用户人工验收通过并授权提交（2026-12-24）**（回滚点与操作手册见 `04_TASK_HANDOFF.md` 顶部、`09_CODING_HANDOFF.md` 顶部）。
- 顺带根治本机 barometer 抢跑写 NULL 行：根因为 18:30 跑时 `stock_daily` 未入完（12-23 quant-ts-daily 19:20 才结束），修复为等就绪 + 写前拦截 + 读取回退完整日，已备份重算 12-16/21/23（12-23 风险分 83.41）；本机 barometer/cluster 日更 drop-in 已自动接入快照推送。
- 测试：定向/门禁/回归大批全绿；全量 `4186 passed / 38 skipped / 1 failed`（唯一失败为 `tests/test_saas_agent_api.py:849` 既有“23:00–23:59 固定窗口按整点解析必挂”测试时间缺陷，`agent_api.py` 零改动、单独复跑同样失败，留待非本批次处理）。Chromium 桌面+375px 报告 `.tmp/boards-compare-ux/report.json`（0 pageerror、0 5xx、零横溢），截图经人工看图后做了一轮 UI 精修（宽度速览替代全空事后验证卡、双系列对比柱图、移动首列收窄）。

## 2026-12-22 当前焦点：收款链路推进（已提交收尾）

- 前一批manual闭环+NL跨表已推送`a92b23a`。本轮S1模拟接口manual隔离与S2配额→购买→回跳已部署公网，全量4171 passed/0 failed/0 error，生产支付仍默认关闭。本轮S1/S2代码、测试、CR与文档**已获用户授权提交并推送**（2026-12-22收工提交）。

## 2026-12-22 当前焦点：个人收款闭环与NL跨表（待验收未commit）

- 用户「批准都做」的个人收款自助manual闭环与NL唯一跨表纠错已完成并部署ECS（生产 `QRE_PAYMENT_ENABLED`/`QRE_MANUAL_PAYMENT_ENABLED` 均保持关闭，未真实收款）。代码**已获用户授权commit/push**。后续开通人工收款的配置键与收款码上传路径详见 `04_TASK_HANDOFF.md` 最新节（收款码静态目录映射：`src/quant_research_engine/gui/static/<名>` → `/static/<名>`）。

## 2026-12-22 当前焦点：A1/A2 已部署并获用户授权提交

- A1提交前RC预估卡与A2（超槽自动暂停+pause_reason+策略库跟踪状态）已按用户指令完成并部署公网，全量4162 passed/38 skipped/0 failed（695.02s）。价格、配额、支付开关未变，模拟RC不扣费。代码**已获用户授权commit/push**，回滚备份`/tmp/qre-deploy-20261222T120159Z.bak`。

## 2026-12-22 当前焦点：净值跟踪方案A与M0只读RC（待人工验收）

- 代码提交`61c94c0`（已推送origin/perf/backtest-10x）。已获用户批准实施58号方案A与57号§8A M0只读RC；价格/支付开关不动、扩展槽未上架、绝不扣费。代码与表已部署ECS（回滚备份`/tmp/qre-deploy-20261222T090047Z.bak`与`/tmp/qre-nav-rc-pre-20261222/`），本机`qre-saas-worker`与`panel-factors-daily` drop-in已更新。状态：**已部署并获用户授权commit/push**。详情看`09_CODING_HANDOFF.md`与`10_REVIEW_REPORT.md`最新节；交叉核对：这8个环境敏感用例（7个slot_budget与1个stock_pool）在第一轮全量中均已通过，而`test_worker_tmp_cleanup`在第二轮全量已通过，所有新增nav/RC测试在两轮全量中均通过。日更链式进入`panel_factors_daily.py`后仍持生产锁，故对`test_worker_slot_budget.py`用`QRE_SCHEDULING_LOCK_PATH=/tmp/qre-test-isolated-refresh.lock`做与生产锁隔离的复跑：10 passed in 2.23s；而`test_stock_pool.py`在刚才日更静默窗口自动复跑（输出`/tmp/qre_post_daily_retest.log`）中全部通过（该轮26 passed中6 failed全部为slot_budget）。至此两轮全量出现过的所有失败用例（FakeClient fail签名、`test_worker_tmp_cleanup`、`test_stock_pool.py`、`test_worker_slot_budget.py`）在最终代码上均已逐一验证通过，非代码回归。

This file is the source of truth for single-agent workflow recovery.

> **当前权威交接文档：`docs/agent/30_WEEKLY_HANDOFF_2026-11-03.md`**（2026-11-03 主 Agent 切换前）。
> 基线：HEAD `a4ea695`、全量 3385 passed + 34 skipped、本地 worker PID 430787、
> ECS `QRE_AGENT_API_ENABLED=1` 已打开（回滚见该文档 §1）。
> 任务流水在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7；主线 todolist 在 `14_LAUNCH_ROADMAP.md` §11.8（含 F 节 32 项）。

### 2026-10-26 STANDING RULES（每次交互必须执行）

1. **先部署后验收再提交**：任何 AI agent 的代码/UI 改动完成后，备份生产文件并直接部署 ECS，不再询问部署许可；用户人工验收通过后才 commit/push，不通过立即恢复上一版本。文档-only 无需同步 ECS。详见 `02_LOCKED_REQUIREMENTS.md` R-DEPLOY-001。
2. **新 UI 禁止灰色小字备注**：任何新页面/UI 改动不得新增 `.opt`、muted/faint 辅助段落或灰色小字行内说明；必要解释统一使用 `tip-trigger` + `data-tip` + `LabUI.helpTips`。详见 R-UI-001。
3. **完整 TodoList 不得被阶段短清单覆盖**：只允许更新单项状态或调整优先级，挂起项保留。
4. **权限改动必须同步 9090**：权限/配额/限流变更在 commit/push 前必须完成管理台可视化，展示真实生效值及必要计数；展示与执行共用权威策略来源。详见 `02_LOCKED_REQUIREMENTS.md` R-ADMIN-001。
5. **新功能严禁擅改既有页面 UI 与整体布局（R-UI-002，2026-12-24 用户重申）**：加功能/页面时不得往已有页面随意插入新的卡片、横幅或区块，不得改动既有页面结构/视觉；新能力优先做独立页面或放入既有入口（如「更多功能」导航）。用户已明确要求删除首页（新建策略页）「当前回测级别」横幅与「本次预计资源消耗」卡片，并用断言锁定不再加回。

> **TodoList 权威（2026-11-02 重申）**：唯一权威是 `14_LAUNCH_ROADMAP.md` §11.8，且必须**连 F 节一起读**。
> A–E 是公测阶段主线（P0–P2 + 挂起 + D-21 + 第四入口），**F 节「扩展 backlog」**是 2026-11-02 汇总的
> 32 项远期/挂起任务（来自 §7、§8 N1–N4、§11.4/§11.7 与 19/20/21/22 专项文档）。
> 只报 A–E 会让用户误以为「挂起任务又不见了」——已因此被质疑多次，禁止再犯。

### 2026-12-22 Credits设计获批准（基准已按历史中位调整，仅授权M0/M1）

- QRE`a7b39e0`和quant_ts`b94cb17`已推送。管理路由测试磁盘隔离完成，全套4147 passed/38 skipped/0 failed（486.08s）；`tests/test_gui_admin.py`和相关文档未commit。
- 用户已“批准按此计算”，57号设计参数生效进入M0/M1计划；不授权立即扣费或替换51号线上合同。基准已改为数据库142个全市场全期任务的中位成本`S_ref=8205.775`（1 SFU=100万RC）。历史M/IO缺失故M用平滑实测插值、IO按40GB基准估算，已明确披露。
- 只读统计142任务：T中位5916.45s（98.61min）、交易113,672笔；当前新引擎典型成本按11.47倍T折算约123,500RC/次（P25–P75为94,300–176,100），高交易参考约245,200RC/次。因此3M/10M/30M套餐估算当前典型约24.3/81.0/242.9次（重型12.2/40.8/122.3次），免费层因范围限制实际0次全市场全期。用户随后明确“价格晚些思考”：套餐价格与最终额度延后决策，先做监测与展示。57号已补§8A完整方案：Worker父进程ResourceTracker采T/RSS峰值/物理read_bytes，运行中走心跳`resource_usage`+单调seq防旧attempt覆盖，终态由result/meta或fail回传且`client.py`白名单必须显式加字段；Worker只传原始指标、服务端重算RC；展示严格区分提交预估/运行暂估/上传锁定/最终实测，M0/M1全部标模拟未扣费，价格与额度商业选择留到M2前再定。
- 后续“策略库持续监控每日最新回测”已另写`58_STRATEGY_NAV_TRACKING_PRICING_2026-12-22.md`（DRAFT）：明确现有`strategy_watches`只做信号筛选、净值跟踪复用`showcase_roller`增量组合状态。实测滚动约17.5秒/全市场策略/交易日，估算日耗约2.5k–3.5k RC，远低于全量重算；故推荐按槽位收费含自动日更（免费1/初级2/高级6/钻石20，扩展9.9元/月/槽，防轮转换绑每槽每周期≤4次），备选按成功交易日扣RC。用户尚未二选一，未实施。

### 2026-12-22 第二台Worker暂缓与分红链路完成（DONE，已提交b94cb17）

- 用户因硬件未配置明确跳过第二台Worker，不实施全局并发改造或双Worker部署；该决定已写06。
- 核查发现`dividend_yield_3y_avg`已入库约1510万非空（最新因子日12-21），真实缺口为dividend源表滞后且未接日更。已改quant_ts为按`ann_date`全市场日增量并接入每日任务，显式start优先；源回填至254303行/max_ann12-22、抽样7/7、日更重跑幂等、50 tests passed。官方value_size区间重算已完成（208368行，13.4min），最新非空5575、总非空15109514，独立公式12样本最大差6.94e-18且未来除息不泄漏；代码已提交`b94cb17`。

### 2026-12-22 回测记录超额排序真实列（已部署，已推送a7b39e0）

- 真实派生列+复合索引替换JSONB排序；生产1436回填/17 NULL/差异0，同参数顺序一致，查询1018.610ms→4.264ms。
- 最终完整回归4146 passed、38 skipped、0 failed；公网healthz=200、匿名results=401。排序包已提交推送`a7b39e0`；第二台家庭Worker继续暂缓。

### 2026-12-22 全量验收与安全加固收官（DONE，待提交）

- 最终4144 passed、38 skipped、0 failed（329.23s），finalize check通过。五批加固均已部署，长期文档已同步。
- 未真实支付、未全量回测、未修改生产用户数据、未commit/push；等待用户人工验收和提交决定。

### 2026-12-22 结果解压与信号批处理（已部署，待提交）

- gzip解压上限64MiB，watch_id提前校验杜绝半批写入。相关66 passed，ECS回滚`/tmp/qre-deploy-20261221T223538Z.bak`。未commit/push。进入最终全量验收与文档收尾。

### 2026-12-22 轻任务频次与因子权限（已部署，待提交）

- 冒烟/股票池每分钟6次，YAML股票池按tier因子限制，9090同源显示。相关243 passed/14 skipped，ECS回滚`/tmp/qre-deploy-20261221T223126Z.bak`。未commit/push。下一项结果读取与信号批处理。

### 2026-12-22 Worker 租约与上传恢复（已部署，待提交）

- 回队重置started_at，meta刷新heartbeat，断网status=None有限重试。相关45+88 passed，ECS回滚`/tmp/qre-deploy-20261221T222200Z.bak`。未commit/push。下一项轻任务频次与因子权限。

### 2026-12-22 NL 主备缓存与 503 计量（已部署，待提交）

- 缓存按实际provider隔离并升级版本；未配置LLM不扣次。相关111+184 passed，ECS回滚`/tmp/qre-deploy-20261221T221721Z.bak`。未commit/push。下一项Worker租约与上传恢复。

### 2026-12-22 会话认证安全加固（已部署，待提交）

- 新会话哈希、旧明文惰性迁移、服务端logout、前端吊销和生产盐fail-closed完成。相关379 passed/14 skipped，真实浏览器哈希+退出401通过。
- ECS回滚`/tmp/qre-deploy-20261221T220820Z.bak`，公网healthz=200、Agent API=404、匿名logout=200。未commit/push。下一项NL缓存与失败计量。

### 2026-12-22 经典策略持续滚动恢复（DONE）

- 94项幂等续跑于05:56以0退出，失败0；公网126/126 tracking且data_until=2026-12-21。客户端监视超时未影响系统服务，终态监视与独立API复核通过。

### 2026-12-22 Agent API 测试夹具（已修复，最终回归DONE）

- 默认fail-closed后旧测试创建app时才开config导致65项404；已在创建前env显式开启，定向81 passed。生产默认0不变，最终全量 **4131 passed、38 skipped、0 failed，727.42s**。

### 2026-12-22 公测完整浏览器验收（DONE）

- 真实Chromium 9/9通过，六类上下文JS错误0，证据`.tmp/public-beta-ops/browser-evidence.json`。
- 测试种子手机号和NL stub用例已修正，不改生产语义；sitemap133 URL，公开399报告可下载，私有370仍401。

### 2026-12-22 IC object dtype 修复（已部署，待提交）

- IC输入数值类型归一修复完成，raw/rank共用有效样本；TDD先红后绿，评估相关50 passed；原330股preflight/eval/backtest完整链路通过。
- ECS最终回滚`/tmp/qre-deploy-20261221T183537Z.bak`，本机worker/8081已重启，公网healthz=200、Agent API=404。未commit/push；经典滚动后台继续。

### 2026-12-22 付费内测审查收官（DONE）与本轮验收（DONE，1项运维待权限）

- 外部 Round 1/Round 2 均通过；`f49781ad88ea369d772d809f2c310adf17df665f` 已提交并推送 `origin/perf/backtest-10x`。此前“未提交/待复审”均为历史状态。
- 生产只读健康、支付与Agent API关闭，因子1570 green且滞后0。隔离付费内测、冒烟确认、9090人工履约浏览器均通过，JS错误0；股票池38 passed、Alpha191门禁25 passed。
- 聚类330股扩展至12-21仍仅3笔闭合交易，不策略化；IC评估object dtype问题另列。汇总证据`.tmp/mainline-acceptance-20261222/evidence.json`。
- **进行中**：用户已授权系统权限，`qre-showcase-roller.service`已恢复，正在幂等续跑94项12-17经典策略至12-21；完成后复核126项data_until与失败日志。未真实支付、未修改生产用户数据、未跑全市场全期回测；第二台家庭 Worker 与性能goal不恢复。

### 2026-12-21 付费内测 Round 2 精准返修（待最终放行，未提交）

- 仅完成外部指定4项：SMS跨分钟/小时原子重置防永久429、Agent API缺省0、shift/pct_change/diff静态非负periods、前端tp/ts正值过滤。
- 真实PG窗口测试与A+D=32 passed、指定四文件=113 passed。内测raw继续禁用且worker锁qfq，未改生产数据/真实支付/全量回测，未commit/push。

### 2026-12-20 付费内测 Round 1 专项修复（已部署，待 Round 2，未提交）

- 55 号 §5 的 A/B/C/D 已全部勾选并附文件/测试证据。人工收款工作台、订单竞态、冒烟快照与状态机、qfq 安全口径、PIT/报表/同步/健康探针均完成。
- 定向结果：A 15 passed；B 73 passed；C 129 passed；D 152 passed；四批+JS/静默守卫 89 passed/14 skipped。最终全量 **4121 passed、38 skipped、0 failed，600.70s**，详见 10 号自审。
- ECS 已部署且公网 healthz/new=200，回滚 `/tmp/qre-deploy-20261220T112502Z.bak`；生产 Agent API=0、支付 Native 仍关闭。worker=qfq+backtest_store active，轻槽=1，timer=18:10；PIT 副本 14,388,477 行。
- 未 commit/push、未真实支付、未跑全市场回测。下一步只做外部 Round 2 复审及必要返修，复审和用户确认后统一分批提交。

### 2026-12-20 付费内测上线前审查（ROUND 1：暂不建议内测，待专项修复）

- 权威报告与最小修复清单：`docs/agent/55_PAID_BETA_PRELAUNCH_AUDIT_2026-12-20.md`（只读审查基线 `perf/backtest-10x` `3835052` + 21 项未提交改动，未改代码、未提交、未触碰生产库）。
- 结论：暂不建议立即开启付费内测，共定位 13 项 P0 与 12 项 P1，核心阻塞集中在：个人收款人工确认/发权益入口缺失（P0-1）、微信 Native 中文 `latin-1` 必崩（P0-2）、双 worker 下 `SECRET_KEY`/`oidc_states` 失效（P0-3）、`params.db_url`/`codes_auto_fill`/省略股票池/Agent API 越权绕过（P0-4/5/6）、待确认冒烟产物被秒删与 `strategies.yaml` 原地覆写破坏哈希（P0-7/8）、生产 worker 实际绕过 `backtest_store`/`raw` 且 `raw` 下存在 HFQ/QFQ 混用雷区（P0-9/10）、前视/报表单位/个股夏普错算（P0-11/12）、`symbol-store-daily.timer` 17:10 抢跑与漏建 `_pit_financial_panel`（P0-13）。
- 下一步：由 WSL Agent 按 `55` 号文档第 5 节分批（A/B/C/D）专项修复并补齐验收测试与自审证据，完成后交回外部进行 Round 2 复审，复审通过后再最终 commit/push。

### 2026-12-17 新引擎稳定性补全（DONE，待提交）

- 首版漏8表已补建并逐值全0；目录守卫防止回归。多因子止盈止损与Alpha191逐值通过。
- worker回退稳定源表再恢复副本的实际演练完成；19数据集current、timer active。最终回归4081 passed/38 skipped、0 failed，821.93s。新增改动未commit/push。

### 2026-12-17 股票序副本生产化（DONE，待提交）

- 全历史LOGGED 11表零差异；正式开关全市场825.920s、历史11.47倍；raw两股逐值通过，最终4080 passed/38 skipped。
- 生产worker已启用`backtest_store`，日更timer active，11数据集current。worker回滚`/etc/qre-saas-worker.env.bak-symbol-store-20261217`，ECS回滚`/tmp/qre-deploy-20261216T214911Z.bak`。新增代码与文档待用户批准后commit/push。

### 2026-12-16 股票序副本生产化（读取开关DONE，同步待做）

- 性能基线`3835052`已push。新增显式`QRE_FACTOR_TABLE_SCHEMA`，缺省factors不变；47项测试通过。ECS代码已部署但生产未开启，回滚`/tmp/qre-deploy-20261216T092203Z.bak`。
- 合同`change_requests/CR-2026-12-16_symbol_store_production.md`。下一步同步/水位校验，不得将UNLOGGED实验表直接上线。

### 2026-12-16 回测性能专项（实验验收DONE，生产化待做）

- 全市场5201股815.115s、11.624倍，当前simulator/vectorized全量逐值一致；证据52号专项和`current-engine-parity.json`。
- 实验代码未部署，回退`ec1ce47`；后续为通用字段、日更同步、故障恢复和默认回退，不能直接上线UNLOGGED专用表。

### 2026-12-16 提交基线（DONE）

- 付费内测、订单恢复、冒烟用户确认与待确认找回已提交并push：`fb9e9a4`（`feat(saas): 完善付费内测与冒烟确认闭环`），分支`perf/backtest-10x`。
- 本文件此前同功能条目中的“未commit/push”均指该提交前的过程状态；性能实验代码、运行快照、日志和无关脚本未纳入提交。

### 2026-12-16 全量前冒烟用户确认（已部署，待人工验收）

- 用户冒烟现保存审核单并跳真实结果页；确认后同源full，拒绝不建单，策略/参数不可篡改，重复批准幂等。pending清理延迟，普通内部smoke不变；新建页可找回待确认结果。
- 相关337 passed/14 skipped；浏览器确认/拒绝零JS错误，证据`.tmp/smoke-review-browser/`。生产公开200/匿名审核401/审核单0，回滚`/tmp/qre-deploy-20261216T035756Z.bak`。
- 未真实全量、未commit/push；真实支付仍关闭。最终完整回归4073 passed/38 skipped/1 failed，仅既有MACD数据偏差。

### 2026-12-16 P0付费内测续（已部署，支付关闭，待真实验收）

- 待支付刷新恢复、订单继续支付/退款/失败恢复和中文登录态已上线；浏览器7项零JS错误，扩展相关422 passed/14 skipped。
- 生产回滚`/tmp/qre-deploy-20261216T023911Z.bak`，支付enabled/native仍false、真实订单0。最终完整回归4060 passed/38 skipped/1 failed；锁隔离和临时库清理已销项，仅MACD数据偏差独立待处理。未commit/push。

### 2026-12-16 P0付费内测购买与回测闭环（已部署，支付关闭，待真实验收）

- 默认关闭的支付开关+用户白名单、购买/二维码/协议/订单页面、Native真实退款、续费保护、迟到回调和失败单次恢复已完成；9090同源显示。
- 隔离浏览器完成非白名单拒绝、单次购买→回测结果、会员开通与375px，零JS错误；相关374 passed/14 skipped。证据`.tmp/paid-beta-browser/`，脚本`deploy/saas/public-beta-audit/paid_beta_browser_audit.py`。
- 生产enabled=false、native_configured=false，无真实订单/资金/全量回测；回滚`/tmp/qre-deploy-20261215T194102Z.bak`。下一门为商户就绪后的54号真实收退款/对账验收。未commit/push。

### 2026-12-10 回测引擎10倍性能专项（未达标，停止实验）

- 实验分支`perf/backtest-10x`，回退基线`ec1ce47`；未部署生产、未commit/push。权威专项`52_BACKTEST_PERFORMANCE_10X_2026-12-10.md`。
- 同8核/单任务下250股因子122.496→4.381s、行情26.984→3.312s；非profile单块backtest 38.495s、RSS约800MiB。192股原run逐值通过，其他不适用项已记录。
- 第五版全期约4分30秒仅约166股，无法达到10倍已停止；最终相关289 passed。没有完整最终倍率，禁止部署/提交；后续须单独处理TimescaleDB随机I/O架构。

### 2026-12-10 注册canonical通用时间外研究（已部署，待验收）

- `factor_campaign.py`支持注册canonical，训练分位阈值锁定、安全resume共用；31项测试和通道B真实5股通过。门禁要求训练/测试正总收益，未全量。证据`.tmp/factor-campaign-channel-b-smoke/`，未commit/push。

### 2026-12-09 Alpha191研究驱动进度与安全续跑（已部署，待验收）

- --resume校验请求、selection SHA256与YAML；manifest+绩效完整才SKIP。27项测试通过，真实5股resume零重算，证据`.tmp/alpha191-campaign-resume-smoke/`，未commit/push。

### 2026-12-09 因子通道B只读复核（DONE，旧待办销项）

- 8列已于10-19入库并接日更，最新覆盖和独立公式复核通过；小市值1105只为20%组设计。证据`.tmp/channel-b-audit-20261209.json`。后续直接做固定池策略研究，禁止重复回填。

### 2026-12-09 Alpha191固定池时间外研究驱动（已部署，待验收）

- `alpha191_campaign.py`把固定池、训练IC、候选锁定、训练/时间外回测与标准报告合并为单一命令；24项测试通过。真实5股全链路failures=0，014次年负超额rejected；不自动全量。证据`.tmp/alpha191-campaign-driver-full-smoke/`，未commit/push。

### 2026-12-09 Alpha191第四批训练/时间外验证（DONE，停止全量）

- 固定100股，014训练+31.50%→次年−16.79%，020训练+22.23%→次年−15.76%，均跨期失效。证据`.tmp/alpha191-batch4-smoke/summary.json`，后续不得以训练期赢家替代时间外验证。

### 2026-12-09 job374冻结聚类时间外验证（DONE，证据不足）

- 165显著+165对照在11-17～12-08闭合交易全0，仅28个未平仓账户；无可交易持续超额证据，不策略化，不把短窗口当否定结论。证据`.tmp/job374-cluster-forward-20261209/forward_summary.json`。

### 2026-12-09 Alpha191第三批IC优先（DONE，停止全量）

- Alpha004低秩5股+5.66%，100股复核转为−14.27%/超额−24.26%/回撤−23.01%，淘汰；003低5股−5.49%。证据`.tmp/alpha191-alpha004-100/summary.json`，禁止把5股赢家作为有效策略。

### 2026-12-09 Alpha191第二批候选小样本（DONE，不扩大）

- 001低+2.79%/回撤−19.79%，006低−7.60%、012高−8.12%、018高−7.60%，均不进入100股；001中长周期IC转负，006/018持续入场结果相同。证据`.tmp/alpha191-batch2-smoke/summary.json`。下一批先IC初筛再回测。

### 2026-12-09 保存股票池连续命中（已部署，待验收）

- 详情新增连续命中榜，CSV新增连续命中快照数；移出重进从1开始，最多使用60条现有快照。181 passed/14 skipped，公网375px与匿名权限通过，未commit/push。

### 2026-12-09 ema_250_hfq_v2并存与滚动日志（已部署，待验收）

- 新列15,027,477行/5869只导入，shadow逐值mismatch=0；registry/NL/SaaS目录和日更已上线。真实DB游戏灰度1282点误报0，公网默认仍旧EMA250，灰度仅显式env开启。
- 目录同步补齐STOCH J并过滤维修审计表，900/900中文字段。证据`.tmp/ema250-hfq-v2-import-audit-20261209.json`和`.tmp/ema250-hfq-v2-game-smoke.json`。
- 滚动unit已有`PYTHONUNBUFFERED=1`且verify通过，不再安装或手动触发。未commit/push。

### 2026-12-09 《我不是股神》入场页与本地战绩（已部署）

- 96字规则、50局紧凑缓存、历史表与返回入口完成；80 passed/14 skipped、TV全绿、250回合与375px验收通过。公网8092已生效，未commit/push。

### 2026-12-09 ema_250消费者兼容评估（DONE，待并存实施）

- 最新日117只信号状态改变，否决热替换；推荐`ema_250_hfq_v2`并存、旧列复现、游戏灰度。证据`.tmp/ema250-consumer-impact-20261209.json`，生产未改。

### 2026-12-09 ema_250影子与STOCH J复权纠偏（进行中）

- EMA全市场shadow/audit完成，5869只、13,585,725非空；生产差异影响5701只、最新日5418/5420不同，属于全市场口径迁移，未切换。证据`.tmp/ema250-full-shadow-audit-20261209.json`。
- STOCH J raw全量5869/5869成功，最新日公式不一致=0，队列13/13 fulfilled。自动子进程强制raw已部署。新增修复未commit/push。

### 2026-12-09 stoch_j派生因子（DONE）

- 全量14,957,075非空/5865股，4只短历史无值预期；队列13/13 fulfilled。短历史None与队列recheck已测试并部署，证据`.tmp/stoch-j-full-audit-20261209.json`。新增修复未commit/push。

### 2026-12-08 ema_250两股全历史影子修复（DONE，生产未切换）

- 两股8621行shadow/audit落库，独立公式与pandas_ta误差0；生产未改。证据`.tmp/ema250-two-symbol-shadow-20261208.json`和独立公式检查JSON。扩大须影子换名，不直接全库重算。

### 2026-12-08 默认参数缺因子闭环（已部署）

- 空params、MACD默认别名与oneshot生命周期已修；112 passed。真实12 fulfilled，stoch_j派生列1项failed人工、0 active，无全量回填。回滚`/tmp/qre-deploy-20261208T153446Z.bak`，未commit/push。

### 2026-12-08 多参数缺因子闭环（已部署）

- 支持嵌套params/MACD别名与已存在列快路径，10项测试通过；真实队列10项满足3项人工，无全量回填。未commit/push。

### 2026-12-08 历史收益曲线全量治理（DONE）

- 16条异常全部备份迁移，指定run恢复19.3519%/7.3106%；本地291条与生产1436条一致性失败均0。审计脚本及shared/NaN兼容已部署，未commit/push。

### 2026-12-08 全118经典策略滚动（DONE）

- 21:53成功结束，公网126/126均有tracking，失败0；证据`.tmp/full118-roll-resumed-final-20261208.log`。未commit/push。

### 2026-12-08 滚动重复计算优化（已部署）

- 已完成日期直接跳过，24 passed/1 skipped；公网76项跟踪，续跑中。回滚`/tmp/qre-deploy-20261208T115900Z.bak`，未commit/push。

### 2026-12-08 分钟入库、滚动重试与chunk压缩（压缩DONE）

- 220 chunks压缩完成，T-7未压缩=0，磁盘187G→393G；最新与旧数据可读。全118滚动仍运行，未commit/push。

### 2026-12-08 缺因子申请自动闭环（已部署）

- 分钟最新12-08 15:30；滚动网络重试23 passed/1 skipped并续跑；单chunk压缩验证通过，批量执行中。未commit/push。

### 2026-12-08 缺因子申请自动闭环（已部署）

- 官方sample/backfill/recheck状态机与5分钟timer已上线，单活跃、原子队列、手动项不阻塞；7 passed，真实空转未创建任务。回滚`/tmp/qre-deploy-20261208T105330Z.bak`，未commit/push。

### 2026-12-08 ema_250历史复权基线审计（DONE）

- 近期隐含复权输入与当前adj_factor一致，差异定位为2026-10迁移的历史EMA基线；需受影响股票全历史重算，不能只补窗口。证据`.tmp/ema250-audit-20261208.json`，未改库。

### 2026-12-08 Alpha191四候选小样本（DONE，不扩大）

- Alpha062高秩−3.7719%、Alpha030低秩−16.2050%，Alpha070/150低秩0交易；不支持扩大。证据`.tmp/alpha191-candidate-smoke/`。

### 2026-12-08 分钟CSV增量入库（DONE）

- 8080任务20261208T100207665473完成34天/失败0，最新分钟2026-12-07 15:30；运行环境统一quant_ts .venv，回归1项通过。未commit/push。

### 2026-12-08 全118滚动日志可观测性（进行中）

- service新增PYTHONUNBUFFERED=1，ECS已同步；本机待当前全量滚动结束后安装，防止重复执行。回滚`/tmp/qre-deploy-20261208T084041Z.bak`，未commit/push。

### 2026-12-08 经典策略ItemList结构化数据（已部署，待人工验收）

- showcase输出126个公开Dataset成员，42 passed/14 skipped，首尾83/355正确。回滚`/tmp/qre-deploy-20261208T083756Z.bak`，未commit/push。

### 2026-12-08 经典策略滚动调度时序（已部署）

- timer改工作日18:35以避开panel实际18:25完成时间，systemd verify通过。daemon-reload即时触发全118生产滚动，当前运行中。回滚`/tmp/qre-deploy-20261208T083352Z.bak`，未commit/push。

### 2026-12-08 公开回测Dataset结构化数据（已部署，待人工验收）

- showcase输出Dataset JSON-LD与实际区间，私有页不输出；41 passed/14 skipped，公网399/279解析通过、370无输出。回滚`/tmp/qre-deploy-20261208T082944Z.bak`，未commit/push。

### 2026-12-08 本轮功能包提交基线（DONE）

- QRE已提交并push：`ce93c52`因子目录、`00109b0`缠伦/结果写入、`af307cb`CF区间与滚动器、`9512691`股票池日更、`946d4ff`视频数据包。
- indicators已提交并push GitHub：`c963d5c` MACD(3,10,16)。origin(gitee) 404后改推既有github/main，未修改remote配置。
- 仍保留未提交运行文件：游戏快照、macd-legacy-scan.log、`scripts/ema_sma_priority.py`及indicators配置备份；均非本轮功能包。

### 2026-12-08 小批量经典策略生产滚动（DONE）

- CF-001/003/044各21行、CF-399 6行均成功；缺冻结日行情时从下一有效bar续跑，21 passed/1 skipped。公网data_until=11-30，回滚`/tmp/qre-deploy-20261208T081707Z.bak`，未commit/push。

### 2026-12-08 保存股票池日更自动刷新（已部署）

- panel成功后ExecStartPost自动refresh-all；3项测试/dry-run/systemd verify通过，真实接口0池0任务。本机drop-in生效，ECS回滚`/tmp/qre-deploy-20261208T081249Z.bak`，未commit/push。

### 2026-12-08 CF-399生产增量（DONE）

- 6行upsert完成，公网data_until=11-30、tracking_days=6、总收益43.7395%；日志`.tmp/cf399-roll-push-20261208.log`。

### 2026-12-08 CF-399全市场滚动冒烟（PASS）

- 固定基线宇宙消除新上市注资跳变；5193股/0新增/6日约105秒，逐日复利最大差0.052元，末权益747589304.45。日志`.tmp/cf399-roll-dry-run-fixed-universe-20261208.log`，回滚`/tmp/qre-deploy-20261208T080530Z.bak`。

### 2026-12-08 本地视频制作数据包（DONE，待人工验收）

- `scripts/video_package.py`与3项测试完成；Job400真实包29文件/3.7MB，路径`/home/van/qre-outputs/video_packages/job-400`，含FILES.csv与3只个股，无内部请求/日志。最终31 passed/1 skipped，ECS回滚`/tmp/qre-deploy-20261208T075438Z.bak`。未commit/push。

### 2026-12-08 经典策略持续净值滚动器（已部署，待人工验收）

- Run ID回退、YAML内容校验、嵌套目录与预留资金聚合已修；34 passed/1 skipped及5股完整引擎对账通过。
- 真实CF-399单股11-23只读滚动成功，未推送生产、未跑全量。回滚`/tmp/qre-deploy-20261208T073411Z.bak`与`/tmp/qre-deploy-20261208T074659Z.bak`，未commit/push。

### 2026-12-08 CF-044～046实际区间误标（已部署，待人工验收）

- showcase改读summary实际起止日，params仅作回退；CF静态索引同步。118项快照扫描仅这三项异常，修后0；相关13 passed。
- 公网279/280/281均显示2025-06-26～2026-10-30，正常399不受影响。回滚`/tmp/qre-deploy-20261208T072834Z.bak`，未commit/push。

### 2026-11-21 顶栏《我不是股神》入口（DONE，待commit）

- base全站主导航新增`/game`；130 passed/14 skipped。公网点击成功，375px页面无横溢，nav内部滚动可见。回滚`/tmp/qre-deploy-20261121T143410Z.bak`。

### 2026-11-24 行情与因子缺口补齐（DONE）

- 11-23开机PG未ready致日更失败，worker又长期持锁；释放锁后按既有幂等管线补齐11-23/11-24行情与全部受管因子，最终watermark=2026-11-24、green=1093、lagging/red/stale/yellow=0，worker已恢复active。
- 证据`.tmp/public-download-20261124/factors-final.json`。分钟线无新CSV仍停2026-10-21；showcase roller的CF名称映射失败未绕过，另列待修。未改代码/未commit/push。

### 2026-11-25 公网个股明细归因字段恢复（DONE，待人工验收）

- 收益迁移整体覆盖`chart_data`漏留`tag_analysis`，job400接口404；从`results_curve_backup_20261125`小样本后批量恢复264条，仅补归因键，剩余缺失0。公网job400显示2377只，399/400/404收益不变；102 passed，无代码改动/重跑/commit。

### 2026-11-25 MACD(3,10,16)金叉全期全量（DONE）

- 冒烟1554、全量1555均completed；933229笔，总收益+5.3483%、上证+88.6712%、超额−83.3229%、回撤−26.0495%、胜率34.5602%，约157.91分钟。
- run `20261125T104006148811`，公网/8081指标曲线一致；仅金叉未做死叉，证据`.tmp/macd-3-10-16-backtest/`。

### 2026-11-25 MACD(3,10,16)因子（DONE，待commit）

- 三列全历史入库并接入既有日更；5866/5866失败0，最新日各5567非空，独立公式校对通过。QRE/NL/SaaS目录与公网API已部署，66项测试通过。
- 证据`.tmp/macd-3-10-16-20261125/`，ECS回滚`/tmp/qre-deploy-20261125T091354Z.bak`，未commit/push。

### 2026-11-25 基准补数与收益口径统一（DONE，代码已提交）

- 四大基准2009年已补齐并校对；统一预留初始资金账户口径，策略三处与重播同源，个股首末权益同源。job340总指标/曲线/区间14.7074%，上证91.3642%、超额−76.6568%。
- 307 passed/14 skipped；全部270个正式full回测迁移错配0，118/118公开CF通过；15条非full不适用。生产备份表`results_curve_backup_20261125`1435行，回滚`/tmp/qre-deploy-20261125T064253Z.bak`；代码`6d08f8d`已commit/push。

### 2026-11-25 公开结果页重复摘要卡修正（已部署，待人工验收/commit）

- 删除顶部重复SSR卡，SEO指标并入正式结果原指标区，策略名复用原摘要行；底部ghost按钮下载区保留。113 passed/14 skipped，公网job399与8081均200且无重复卡。
- 证据`.tmp/public-download-20261125/`，ECS回滚`/tmp/qre-deploy-20261125T042204Z.bak`，未commit/push。

### 2026-11-24 公开结果页底部下载区（已部署，待人工验收/commit）

- 公开摘要顶部下载/返回链接移至页面最底部，统一复用chart-box与3个ghost按钮；URL、权限和SEO正文不变。113 passed/14 skipped，公网job399及8081线上DOM通过。
- 同轮修复8081既有`seo_result`未定义500；证据`.tmp/public-download-20261124/`，ECS回滚`/tmp/qre-deploy-20261124T031310Z.bak`，未commit/push。

### 2026-11-23 回测结果Google收录（已部署，优先抓取队列中，本次提交）

- verified白名单SSR真实指标/链接、动态sitemap和同权限report JSON/CSV已上线；相关345 passed/14 skipped。sitemap133 URL，私有job370仍401且不收录，ECS回滚`/tmp/qre-deploy-20261123T151550Z.bak`。
- 首次软404系robots阻断JS轮询并替换SSR；仅放开/api/results后复测“可编入索引”，job399已入优先抓取队列。robots回滚`/tmp/qre-deploy-20261123T152246Z.bak`；sitemap控制台仍无法抓取/0待刷新，本次提交并推送。

### 2026-11-23 8081历史记录刷新超时（DONE，本次提交）

- 12份SSE超额null产物每次列表刷新重复构建完整曲线/指数，API>45s。现首次回补原子写回数值，后续走快路径；相关217 passed/14 skipped。
- 原JSON备份`.tmp/lab-runs-null-excess-backup-20261123/`；一次性回补43.726s，第二次1.502s，API 200/1.558s/328条，浏览器刷新328行。ECS/8081已部署，回滚`/tmp/qre-deploy-20261123T145443Z.bak`，无回测，本次提交并推送。

### 2026-11-22 公网旧个股详情补建（DONE，本次提交）

- 用户反馈成立：上轮只验399/300033.SZ过窄。双域名CSS/模板与ECS哈希已同步，但旧gzip空orders/equity令收益卡隐藏。小样本406恢复000021.SZ后，批量低优先级补建1144/1145；002208.SZ任务1310回传超时，1552补传完成。
- 最终`final.json`=1147/1147 orders/equity非空、needs_refresh=0。公网002208.SZ收益1005px、买/卖36点，job404/000020.SZ收益949px、买36/卖35点。证据`.tmp/symbol-detail-repair-20261122/`；未重跑回测/改行情，本次提交并推送。

### 2026-11-22 策略与个股收益图单屏展示（DONE，本次提交）

- 共享CSS按视口调整主策略/个股收益图，桌面480–1200px（100dvh−300）、窄屏360–900px（100dvh−340）；不改K线/重播/数据。公网1249视口两图949、整卡1239/1237均入屏，K线749不变，重播与8081通过。
- 258+最终51项通过/14 skipped、TV全绿零热路径错误。ECS/8081已部署，回滚`/tmp/qre-deploy-20261122T101849Z.bak`与最终CSS`/tmp/qre-deploy-20261122T102032Z.bak`；无回测，本次提交并推送。

### 2026-11-22 个股订单与净值路径回归（DONE）

- 尺寸增强未回退：主策略480px、个股收益420px、K线620px起/桌面≥60vh仍在。job399/300033.SZ缺买卖点与收益卡是orders/equity=null。
- 根因是output_dir隔离后真实个股目录多一层run_id，旧`_symbol_output_dir`未读manifest。已改manifest优先+平铺回退；相关191 passed/14 skipped、TV全套通过。
- ECS/本机worker/8081已部署；任务405重建300033.SZ后公网260订单、4084净值点、36买/36卖聚合圆环，收益420/K线749/重播740px，零错误。其他旧个股“刷新详情”按需重建；未重跑回测、未commit/push。回滚见09。

### 2026-11-21 七组MACD参数全期全量（DONE）

- 金叉6/13/5、15/35/10、24/52/18；死叉上述三组+12/26/9。真实穿越，默认20日/T+1开盘/batch10万，2009-01-05~2026-11-20。冒烟391–397全completed，全量398–404全部completed、错误均为null；后台`bash-sy2smrn2` exit0，日志终标`ALL_FULL_COMPLETED`。
- job398金叉6/13/5：967290笔、−1.4551%/超额−10.3963%/回撤−45.0476%、112.33分钟；399金叉15/35/10：419533笔、+41.1351%/+32.1939%/−46.1080%、110.44分钟；400金叉24/52/18：256546笔、+41.2014%/+32.2602%/−45.8400%、66.87分钟。
- job401死叉6/13/5：968126笔、−19.0562%/−27.9974%/−66.5431%、102.55分钟；402死叉12/26/9：507393笔、−27.4131%/−36.3544%/−64.5821%、60.55分钟；403死叉15/35/10：419603笔、−27.6321%/−36.5734%/−63.5249%、81.97分钟；404死叉24/52/18：258301笔、−16.3439%/−25.2852%/−59.3986%、55.82分钟。证据`.tmp/macd-param-grid-20261121/`，未改引擎/数据。

### 2026-11-21 现阶段双家庭 Worker 架构（用户定稿）

- 网站ECS+主力PC唯一主库/日更/Worker A+闲置8700+32G Worker B/机械盘冷存储备份；普通全局2、高换手1，闲置worker 20–24G。结果先传ECS再增量同步，LAN只读，不开家庭入站。
- 暂不购RDS/worker ECS/OSS，云方案仅后续备选。详见06/32；**目前是架构定稿，不是双worker部署完成**。

### 2026-11-21 保存股票池与持续快照（DONE，已部署待验收/commit）

- 命名保存、CSV、回测codes回填、同日幂等快照、新增/移出及worker-token refresh-all完成；未接自动日更调度。
- 主代理补新表/序列权限、已有schema跳过DDL和删除modal；172 passed/14 skipped。生产pool1全链447只验收后删除为0，375px无横溢。证据`.tmp/stock-pool-ui-20261121/saved-pool-acceptance.json`，回滚`/tmp/qre-deploy-20261121T124106Z.bak`。未commit/push。

### 2026-11-21 保存股票池与持续快照（DONE，待主代理复核/部署）

- 命名保存池存可重算 condition/strategy_yaml + definition_hash；快照仅在 worker 真实 summary 回传时按 `(pool_id,trade_date)` upsert，同日重算不重复，记录候选/命中/新增/移出。
- 刷新只建私有 `stock_pool` light 任务，活跃去重，不入回测历史、不占回测次数/SU；CSV 含实际指标列且防公式注入；`/saas/new?pool=<id>` 只回填最新真实快照代码，提交仍走原权限与会员闸。
- 日更后刷新仅提供 worker token 保护的显式接口 `refresh-all`，未接自动调度；应用与 `deploy/saas/cloud_schema.sql` 均有两表 DDL，部署前需先 apply。
- 相关116 passed、模板JS 30 passed/14 skipped、静默20 passed、unslop 3 passed；未跑真实回测、未部署 ECS、未 commit/push。主代理复核重点：schema 先于代码、large pool 快照体积、refresh-all 调用方。

### 2026-11-21 股票池结果指标与UI（DONE，待验收/commit）

- 三入口卡/向导向导布局/动态指标列/搜索已上线；向导和NL/YAML均返回`indicators+indicator_values`，中文名与精度取注册表，只读最新值，不重算指标。
- 相关253项与最终63项通过/14 skipped；公网EMA5>EMA200=447/5572，指数移动均线(5)/(200)真实列、搜索与375px无横溢通过。证据`.tmp/stock-pool-ui-20261121/`，回滚`/tmp/qre-deploy-20261121T053849Z.bak`。无回测，未commit/push。

### 2026-11-20 股票池三入口（DONE）

- 自然语言/向导/YAML统一entry最新截面；YAML/NL逐股400日表达式，向导单SQL。388项通过/14 skipped；公网job383/384/385均447/5572。未跑回测，未commit/push。

### 2026-11-20 最新截面股票池（DONE）

- `/saas/stock-pool`单条件最新行情/因子筛选，stock_pool轻量worker任务，私有且不占回测历史/次数。385项通过/14 skipped；公网job383 EMA5>EMA200=447/5572（2026-11-20）。未跑回测，未commit/push。

### 2026-11-20 冒烟历史隐藏与清理（DONE）

- smoke不进8081/云端回测历史；终态清理本地产物、worker沙箱和云端job目录，策略/摘要/sidecar保留，unknown不删。相关302 passed，服务已部署；无真实任务，未commit/push。

### 2026-11-20 8081新回测超额空值（DONE）

- 四个新run的SSE产物键为null，列表直读导致—；现复用详情页曲线回补，旧口径不回退。86项通过，8081四条实测与云端一致；未改数据/重跑，未commit/push。

### 2026-11-19 全量回测与日更互斥（DONE）

- heavy共享锁覆盖认领到回传；quant-ts/indicators/alpha191/panel-factors自动与手动入口排他，light不变。相关98 passed，本机drop-in与服务已生效，锁探针通过。
- 回滚`/tmp/qre-scheduling-pre-20261119/`；无真实回测/日更，未commit/push。

### 2026-11-19 EMA60/100日四组（DONE）

- job373不存在，保留job374。smoke375–378全过后全量379–382均completed，归属用户6；参数60/100日、close退出复核通过。
- 379=EMA5/200×60 −12.2298%/超额−22.7368%；380=×100 −6.6881%/−17.1950%；381=EMA20/200×60 −14.0779%/−24.6851%；382=×100 −10.9328%/−21.5400%。
- 后台`bash-brfu149k` exit0，结果`.tmp/ema-entry-hold60-hold100-20261119/full_results.jsonl`；379/380数据至11-17，381/382至11-18。

### 2026-11-19 单次回测独立权益（DONE，已部署待验收）

- 9.9元/订单1次，独立权益不改会员档；原额度优先，范围/周期或次数不足时原子核销，不限股票数/周期，不纳入SU/周期用量。
- 相关246项与JS/静默49项通过；生产商品、页面和临时登录API通过，临时数据清理，订单/权益0、jobs275，无真实支付/回测。未commit/push。

### 2026-11-18 四项主线（DONE）

- MACD单行修复完成，备份/影子/正式各1行，测试2 passed；详见 `CR-2026-11-18_macd_single_day_repair.md`。
- 工作树219项相关测试通过；聚类metadata键修复43项通过；job374现有产物新口径fit/聚类完成：165显著、4簇、54噪声，策略meta_tier为空，不伪称有效。
- Alpha191统一模板+CLI完成，60项通过；无新回测。千问Managed Agent实测仍按用户要求暂停。

### 2026-11-18 MCP 公共上架暂停（用户裁定）

- 法人主体暂缺，千问公共商店、云市场服务商及付费计量接入暂停；已完成的千问自定义 MCP `mcp-ZjZhNDVjNmQzYjM1` 保留，不等同公共上架。

### 2026-11-18 Git 状态校准（权威）

- 已提交并推送：`305f3a7` SSE口径、`18ae9ff` 会员订单/退款/支付可靠性、`fcf1e13` 游戏宇宙过滤、`d68844b` 后台状态原子写、`2c0582d` 会员测试夹具。
- 此前六项非支付、NL语义、MCP、会员中心等条目中的“未commit/push”是当时的流水状态；实际当前状态以 `git log`/`git status` 为准，不再据此误判为待提交。

### 2026-11-17 上证指数唯一超额口径（DONE，2026-11-18验收）

- 用户明确取消持有至到期统计；所有超额固定vs000001.SH，缺指数null。代码/页面/worker/日更/晋升/聚类/API已改并部署ECS与本地服务。
- 相关709+合同5+JS54测试通过，TV全套通过；8081策略run `20261117T020501352966` 超额+0.0658%，个股000001.SZ超额+76.7309%，无持有文案/曲线。
- 本地312历史JSON迁移，19项早期缺指数；14个错误output_dir已备份修正。生产274/274迁移完成，legacy=0，备份表274行。
- 公网job370策略/重播/个股验收通过，总收益18.7362%、指数11.0615%、超额7.6746%，零浏览器错误；证据 `.tmp/sse-only-migration/public-acceptance.json`。回滚代码 `/tmp/qre-deploy-20261117T124611Z.bak`。未commit/push。

### 2026-11-18 提交边界已整理（未stage/commit/push）

- 四包顺序：SSE收益口径 → 会员订单/退款/支付可靠性 → 游戏宇宙过滤 → daily_jobs原子写。重叠文件按hunk拆分，禁止 `git add .`。
- 完整清单 `.tmp/commit-boundaries-20261118.md`；运行快照、日志、未审查缠伦策略与MACD数据问题不带入。逐包向用户展示提交信息并获批准。

### 2026-11-17 EMA 持有10日/20日四组回测（DONE，job374于2026-11-18恢复）

- job374未重算，从正式run `/home/van/qre-outputs/gui-console/runs/20261117T082420507871/` 限速续传恢复，305个清单文件全部落盘，云端completed/progress=100；job373未改。
- 结果：97555笔、+3.8411%/上证指数+11.0615%/超额−7.2204%/回撤−42.7159%/胜率47.3702%。20MiB截断标记保留，不冒充完整1.1GB上云。备份 `.tmp/job374-pre-recovery.json`。

### 2026-11-18 测试治理（19项旧失败+1项flake已修，MACD上游阻塞）

- 19项会员旧夹具/个人中心视图/游戏宇宙守卫已修；daily_jobs状态改原子写，消除风险轮询间歇404。相关215项通过，qre-game active。
- MACD独立重算定位到2026-11-05单日，12序列各1点越界、最大1.575891，其余历史在容差内；证据 `.tmp/macd-drift-20261118.json`。未改数据或放宽测试，待单独数据修复授权。

### 2026-11-17 EMA5×20 / EMA5×200 五日收盘退出（DONE）

- 全量job364 EMA5×20 completed：5201只/384476笔，收益+11.1273%、超额+5.3871%、回撤−41.3924%，70.69分钟。
- 全量job365 EMA5×200 completed：5201只/116926笔，收益−4.5254%、超额−10.2656%、回撤−42.1267%，51.85分钟。持有基准均+5.7402%。
- 区间2009-01-05~2026-11-16，T+1开盘入场、第5根交易日收盘退出，参数/YAML复核通过；后台 `bash-cs8w5bg7` exit0。结果 `.tmp/ema-entry-20261117/results.jsonl`；job361无效不采用。无代码改动、无commit/push。

### 2026-11-16 普通历史 run 同步首收盘口径

- 用户要求一并修改 `20261116T080756936506`：持有+97.7408%、超额−78.3888%、策略仍+19.3519%；8081 API复核，无重跑。
- 证据 `.tmp/latest-run-buy-hold-close.json`，本地备份沿用 `.tmp/classic-buy-hold-backup/`。未commit/push。

### 2026-11-16 新增单次全期全量回测商品预览（待验收/提交）

- `single_full`：9.9元/全市场/全期/1次；会员中心与商品API可见，但 `available=false`，下单403，未发放任何权益。
- 77项相关测试通过/14 skipped，生产目录已核实。回滚 `/tmp/qre-deploy-20261116T151921Z.bak`。
- 建议 `feat(membership): 增加单次全量回测商品预览`，未commit/push；真实购买与额度核销等待营业执照。

### 2026-11-16 六项非支付产品功能包已部署（待统一人工验收/提交）

- G-1经典搜索/正收益/正超额筛选与最多4项对比；G-2 `/saas/nl-quality` 管理员真实编译质量；G-3经典页日更天数；G-4板块最小样本过滤；G-5结果JSON/CSV导出+只读分享；G-6会员上线通知登记与9090计数。
- 206项整包测试通过/14 skipped；公网搜索/对比/板块过滤/匿名通知登录引导/9090 NL页鉴权与375px布局通过，零pageerror，证据 `.tmp/nonpay-browser.json`。
- 生产 feature_subscriptions=0，无支付/全量回测。回滚 `/tmp/qre-deploy-20261116T144908Z.bak`、模板修补 `/tmp/qre-deploy-20261116T145549Z.bak`。建议 `feat(saas): 完成六项非支付产品功能包`，未commit/push。

### 2026-11-16 NL 持仓与卖出执行语义已部署（待验收/提交）

- 用户转向非支付任务。明确N日后卖出与收盘价卖出由确定性规则写入YAML，execution贯通Spec/GUI/CLI/安全白名单。
- 492项相关测试通过，真实模型最终holding=5/exit=close，无回测。回滚 `/tmp/qre-deploy-20261116T133717Z.bak`。
- 建议 `fix(nl): 固化持仓期限与卖出价格执行语义`，未commit/push；真实支付仍等营业执照。

### 2026-11-16 真实支付验收等待营业执照

- 用户明确：真实商户配置、证书轮换演练、小额收退款和渠道账单验收等营业执照批下来后再做。
- 在此之前不推进真实收费或资金操作；现有模拟、订单恢复、证书轮换与对账代码保持部署。

### 2026-11-16 支付失败补偿与防重放已部署（待验收/提交）

- Native下单失败关闭pending并记录事件；回调300秒时间窗、渠道event id唯一记录。128项相关测试通过/14 skipped，生产无真实交易。
- 回滚 `/tmp/qre-deploy-20261116T130207Z.bak`；建议 `fix(payments): 加固下单失败补偿与回调防重放`，未commit/push。真实验收仍因商户配置缺失阻塞。

### 2026-11-16 真实支付验收因商户资料未配置而阻塞

- 生产只读预检：微信商户号/AppID/序列号/私钥/平台公钥/通知地址/APIv3密钥均未配置，备用公钥也未配置。
- 未创建真实订单、未调用渠道、未发生资金操作。真实验收步骤与停止条件已写 `54_PAYMENT_PRODUCTION_ACCEPTANCE_2026-11-16.md`。
- 商户资料就绪前不再推进真实收费；既有模拟/证书/对账实现保持部署。

### 2026-11-16 支付证书轮换与主动对账已部署（待验收/提交）

- 支持下一平台公钥与管理员主动对账；金额/商户不符和渠道异常进入开放队列，SUCCESS复用幂等履约，9090展示异常数。
- 126项相关测试通过/14 skipped；生产异常0订单0，无真实渠道调用。回滚 `/tmp/qre-deploy-20261116T122017Z.bak`。
- 建议 `feat(payments): 支持证书轮换与主动对账`，未commit/push；下一项真实证书轮换演练及小额收退款验收。

### 2026-11-16 会员订单异常恢复已部署（待验收/提交）

- 用户恢复会员/付费推进。本轮完成30分钟过期、pending主动关闭、paid履约重试和续费顺延验证；9090同源新增状态计数。
- 120项相关测试通过/14 skipped；生产expires_at/closed_at已apply，订单0，无真实支付/回测。回滚 `/tmp/qre-deploy-20261116T120307Z.bak`。
- 建议 `feat(membership): 增加订单超时关闭与履约恢复`，未commit/push；下一项证书轮换与对账。

### 2026-11-16 首收盘基准与118经典迁移已部署（待验收/提交）

- 新回测统一首有效复权收盘→末有效复权收盘；经典结果仅重算基准，不重跑交易。115个全期基准+148.1659%，3个实际短区间+1.7668%，本地/生产118项对账通过。
- CF005索引/showcase由smoke233改全期232；生产备份 `.tmp/classic-buy-hold-production-backup.jsonl.gz`。静态HTML/XLSX未重生。
- 建议 `fix(backtest): 采用首收盘持有基准并迁移经典结果`，未commit/push。

### 2026-11-16 NL 千帆主模型 + OpenCode 备用已部署（待验收/提交）

- 替换401旧凭证；千帆 `deepseek-v4.1-flash-1017` 主、OpenCode Go `deepseek-v4.1-flash` 备，异常自动切换。真实直连与断主切换均成功，308项相关测试通过，无回测。
- 本地/生产env已受限更新，密钥未入文档；回滚见04。建议 `feat(nl): 增加千帆与 OpenCode 主备编译通道`，未commit/push。
- 独立语义待修：两供应商实测均曾把明确5日持仓写成0，不能以连接成功替代语义验收。

### 2026-11-16 NL 错配与持有基准修复已部署（待验收/提交）

- 8081 运行入口自动编译当前NL，失败即停止，不再要求用户另行点击生成；run记录原文和最终YAML hash。因子left join保留完整行情，持有基准固定首开盘→末收盘，shared覆盖完整回测宇宙。
- 跨run旧产物曾出现同区间 −2.69%～+12.30% 等多个持有均值，确认不是正常策略差异；历史结果不回写、不重跑。
- 288项相关测试通过/14 skipped，真实浏览器与合成小样本通过；ECS回滚 `/tmp/qre-deploy-20261116T102925Z.bak`。建议 `fix(backtest): 绑定 NL 策略并统一持有基准口径`，未commit/push。

### 2026-11-16 会员/付费暂停，8081 策略错配核查完成（文档-only）

- 用户明确暂停会员与付费。目标 run `20261116T080756936506` 实际为布林带，不是 EMA；日志无 `/api/nl_compile`，运行了8081默认 YAML。
- 收益：策略+19.35%、持有均值+111.07%、超额−91.72%，算术正确；持有均值受极端个股拉高。结果不得当作用户EMA策略。
- 证据与修复建议 `52_8081_NL_STRATEGY_MISMATCH_2026-11-16.md`；未改代码/数据、未重跑。

### 2026-11-16 到期降级、权益历史与模拟退款已部署（待验收/提交）

- 新付费档到期回落 member；提交/个人中心/Agent/watch 到期口径一致。履约写 membership_entitlements。
- 模拟退款降级+撤销+事件幂等；9090 订单/履约/退款/有效权益计数。247 项相关测试通过/14 skipped，无真实支付/回测。
- 建议 `feat(membership): 实现到期降级、权益历史与模拟退款`，未 commit/push。

### 2026-11-16 会员中心已部署（待验收/提交）

- `/saas/membership` 展示当前权益/套餐/本人订单；购买明确未开放。新增本人 orders 列表与个人中心入口。
- 99 项相关测试通过/14 skipped，真实登录与375px通过；无真实支付/回测。
- Native 提交尚未 commit；本轮建议 `feat(membership): 增加会员中心与订单记录`。

### 2026-11-16 微信 Native 适配层已部署（待验收/提交）

- 实现商户签名、Native下单/code_url、主动查单、回调验签+AES解密；校验金额/商户/状态，复用幂等履约。
- 241 项相关测试通过/14 skipped；生产无凭证时 notify=404，未发真实交易。
- 上一提交 `607f224` 已 push；本轮未 commit。建议 `feat(payments): 接入微信 Native 支付适配层`。真实小额支付/退款/证书轮换待商户配置。

### 2026-11-16 会员模拟支付 HTTP 已部署（已提交并推送）

- payments.py + membership_orders/payment_events：商品/下单/本人查询/开关模拟支付；支付履约与会员生效同事务，重复不顺延。
- 237 项相关测试通过/14 skipped；生产 products=200、orders=0、模拟开关关，无真实支付/回测。
- 上一提交 `9a5377e` 未 push；本轮未 commit。建议 `feat(membership): 增加模拟支付订单闭环`。

### 2026-11-16 付费分池扣次与订单状态机已部署（已提交）

- starter/advanced/diamond=3/10/30次、5/8/20字段；jobs.quota_pool 仅 large 扣次，按 member_since 滚动周期。
- `_quota_user_row` 统一执行/个人中心；9090可选档与真实策略；orders.py 纯状态机含退款/非法迁移。
- 233 项权限回归 +3订单测试通过，生产 schema active；无真实支付、无新回测。未 commit/push。
- 建议 `feat(membership): 实现付费分池扣次与订单状态机`。

### 2026-11-16 免费层周期额度已部署（已提交并推送）

- 游客每日1次/1只/1826天/3因子；登录用户自然月10次/10只/3653天/3因子；paid不变。
- 个人中心/9090同步；生产仅迁移旧默认行，备份 `/tmp/tier-policies-pre-20261116.csv`。232 项测试通过/14 skipped，无回测。
- 建议 `feat(membership): 落地免费层周期额度`，未 commit/push。此前 `b233938` 未 push，范围提交 `1fd2b56` 已 push。

### 2026-11-16 两项 EMA 回测未启动（子代理认证失败）

- 子代理 agent-224/225 分别 invalid_iam_token/Incorrect API key，未启动小样本或全量、无 job；主会话继续会员任务。

### 2026-11-16 会员规模分池与 NL 绕过闸已部署（已提交并推送）

- 用户确认全量/中小任务分池，SU 不再承担兑换；2000随机全局上限，≥80%覆盖/板块/全市场进入 large。
- 服务端 params 对所有入口校验；NL 文本不能指定数量绕过。9090 同源范围卡已上线。
- 212 项相关测试通过/14 skipped；子代理两次 invalid_iam_token，主代理接管审计。无回测。
- 建议 `feat(membership): 分池限制大规模回测并封堵入口绕过`，未 commit/push。

### 2026-11-16 支付周期影子额度已部署（待验收/提交）

- backtest_usage 新增 cycle_start/cycle_end/allowance_su；游客日、登录自然月、付费从会员生效日滚动，到期日进入下一周期。
- 新增 cycle_usage 按用户+周期聚合实际/预估用量；150 项相关测试通过。生产0行，无新回测。
- 上一提交 `b233938` 未 push；本轮未 commit。建议 `feat(membership): 增加支付周期影子额度模型`。

### 2026-11-16 初版会员定稿 + SU 影子计量已部署（已提交）

- `51_MEMBERSHIP_TIER_DESIGN_2026-11-16.md`：钻石20字段/3表（非无限），付费按支付周期，SU 仅内部；现有权限不变。
- 新增 `metering.py` 与 `backtest_usage`，在 result/meta 事务幂等记录预估/实际 SU；缺日期/旧文本跳过，不阻断主回传。
- 148 项相关测试通过；CF-022 参考值470,493通过，实际日期换算470,596有区分。生产表0行，无历史补记、无新回测。
- phase = DEPLOYED_PENDING_ACCEPTANCE；建议 `feat(membership): 增加会员分层设计与 SU 影子计量`。

### 2026-11-16 会员分层补充裁定（文档-only）

- 按支付周期结算；游客每日1次1股5年，登录用户每周期10次10股10年内且不可全期，不是无限。
- 付费全量次数内部按最大实测470,493 SU/次兜底，部分任务按实际 SU；用户页面不展示 SU。
- 当前表见 50 号文档；仍为草案，未实现权限/支付/扣费。

### 2026-11-16 回测权重矩阵参考（文档-only）

- `50_BACKTEST_WEIGHT_MATRIX_2026-11-16.md`：1 SU=单因子/单股/1年；基础=N×Y，再乘因子与真实换手系数。
- 普通全市场全期约 9.4–10 万 SU，高换手约14.3万SU；供会员额度换算，不是积分币或实际扣费。

### 2026-11-16 分层会员付费链路规划（文档-only）

- 用户改定分层会员制，Token Plan 已取代；档位/价格由用户后续构思。
- 新路线 `49_MEMBERSHIP_PAYMENT_LINK_2026-11-16.md`：建议微信 Native 单次期限会员，订单→验签回调/查单→事务幂等权益→到期/退款/对账。
- 复用 users.tier/member_expire_at/tier_policies，网页/MCP 同权益，9090 同源。不接支付、不改 DB/代码。

### 2026-11-16 MCP 平台上架与月费积分已立项（文档-only，积分制已被取代）

- 用户确认列入正式 Todo：千问→百度核查→魔搭试用→阿里云企业商业化，腾讯暂缓；路线 `48_MCP_COMMERCIALIZATION_2026-11-16.md`。
- Token Plan 采用月度订阅+计算积分，先影子计量再扣退/重置/支付；网页与 MCP 同账本、9090 同源。
- 公司主体办理中，不接真实支付。个人收费须核实备案/经营许可、收单、税票、退款续费和金融边界，不私人收款绕过。
- 本文档轮无代码、部署、回测或 commit/push。

### 2026-11-16 MCP CLI 短信登录已部署（待验收/提交）

- `qre-mcp-login`：手机号→发码→验证码→自动建 token，本机 0600 凭证；MCP/导出自动读取，logout 远端吊销并删除。
- 复用既有 API，无后端权限/schema变化；网页说明同步。143 项相关测试通过/14 skipped。
- 真实短信未自动发送/验收，需用户本人操作；无回测。建议 `feat(mcp): 增加 CLI 短信登录与凭证管理`。

### 2026-11-16 MCP 独立使用说明页已部署（待验收/提交）

- 公开 `https://aguhuice.com/saas/mcp-guide`；六章节覆盖 token、客户端、回测、九工具、本地导出和权限。
- 个人中心 MCP 页与下拉有入口；145 项测试通过/14 skipped，桌面与375px无横溢。无回测。
- 前两提交 `13926fd`/`fe57bf9` 已 push。说明页未 commit；建议 `docs(saas): 新增 MCP 使用说明页`。

### 2026-11-16 MCP 本地紧凑结果包已部署（已提交并推送）

- `qre-mcp-export` 默认导出核心 12 文件；SHA-256/原子落盘/不覆盖，无 Base64 大响应。网页与云端 TTL 不变，不自动删云端。
- job360 真实导出已复制本机 `.tmp/mcp-export-job360/job_360/` 并逐文件复核；token id=3 已吊销，无新回测。
- 结果归属调整为同账号全部历史任务，支持 token 轮换；他人 404 不变，9090 新增同源“结果可见范围”。119 项测试通过/13 skipped。
- phase = DEPLOYED_PENDING_ACCEPTANCE；建议 `feat(mcp): 支持回测结果本地紧凑导出`。

### 2026-11-16 MCP token 自助管理已部署（待验收/提交）

- 个人中心新增「MCP 接入」：创建、有效期、夜间开关、单次明文复制/清除、列表、吊销；复用既有 API 和 9090 同源计数。
- 224 项测试通过/13 skipped；真实浏览器 token id=2 创建→清除→吊销通过。无新回测。
- 重要纠错：此前 401 是手工 fetch 未带 Authorization Bearer 会话头，不是登录 bug；未改认证代码。
- phase = DEPLOYED_PENDING_ACCEPTANCE；建议 `feat(saas): 增加 MCP 令牌自助管理`。

### 2026-11-16 MCP M2 首次真实回测 DONE（已提交）

- 新增 4 个异步工具，合计 9；86 项测试通过。首次公网 MCP 完整链路 validate→run→submit→poll→result 成功。
- job360 / run_id=20261116T052448889708：600519.SH+000001.SZ、2026-05-18~11-13、EMA5/200，4 笔、总收益 +4.1248%、最大回撤 -3.3257%、买入持有 +8.7787%、超额 -4.6539%。仅管线验证，不作策略有效性结论。
- 首次 ema_20 校验被正确拒绝，改已存在 ema_200 后通过。专用 token id=1 已吊销，服务器临时凭证已删除；结果证据 `.tmp/mcp-first-result.json`。
- M1/M2 未 commit/push；phase = DEPLOYED_PENDING_ACCEPTANCE。

### 2026-11-16 Remote MCP M1 已部署（待有效 token 与千问验收、未 commit）

- M0 已提交 `a8fedfb`（未 push）。M1 公网地址 `https://aguhuice.com/mcp`，独立 qre-mcp 8093，客户端 Bearer 透传，无共享 token。
- 86 项测试通过；公网通用 SDK 匿名/无效 token 均 initialize/list 成功、call 正确拒绝，SaaS/nginx/qre-mcp active。
- 修复 Host 白名单但保留 DNS 重绑定保护；nginx 1MiB/60rpm/5连接。有效 token 正向调用和千问平台接入尚未验收。
- phase = DEPLOYED_PENDING_ACCEPTANCE；M2 异步提交未启动。

### 2026-11-16 付费 Remote MCP：M0 只读适配层 DONE（已提交）

- 路线定稿于 `47_PAID_MCP_ROADMAP_2026-11-16.md`：复用第四入口 Agent API；M0 只读、M1 公网客户端、M2 异步提交、M3 计费、M4 规模化。
- 新增 `mcp_server` 五工具与 stdio/Streamable HTTP 启动；上游 Bearer/权限/限流不变，不直连 DB、不建回测。
- 85 项 MCP+Agent API 测试通过；stdio 与 HTTP 真实 SDK initialize/list 通过。HTTP 仅回环冒烟，未公网部署；无真实 token/ECS 调用。
- 使用手册 `docs/auxiliary/mcp/README.md`。phase = IMPLEMENTED_PENDING_ACCEPTANCE；commit/push 待用户批准。

### 2026-11-15 批准的四项主线全部 DONE

- output_dir 隔离、EMA 口径核查、安全审计、NL TTL 清理全部完成并分别验证；本地视频直读已验收提交。
- NL 清理已部署 ECS，qre-saas active；无全量回测、无挂起项解禁。

### 2026-11-15 本地视频 Agent 结果直读 DONE（待验收/提交）

- 8081 可直接发现 run、读取 output_dir/参数/chart/risk/个股 JSON，本地页面复用公网模板与重播。
- 真实 run 和浏览器三页通过，209 项相关测试通过；手册在 `docs/auxiliary/video/LOCAL_VIDEO_AGENT_API.md`。
- 公网仅部署共享模板兼容，qre-saas active。未 commit/push；之后继续批准的 1–4。

### 2026-11-15 Game 候选池持久化已部署，待提交批准

- 生产文件缓存 `/var/lib/qre-game/pool.json` 已接线；同日重启磁盘命中、跨日 stale-while-revalidate、原子写和损坏退化。72 游戏/生产测试 + 47 前端守卫通过。
- 同日重启后公网开局 8.539s，消除 22–56s DISTINCT，但不宣称亚秒。ECS/nginx/tunnel 未改。
- 用户尚未批准本轮 commit/push。phase = DEPLOYED_PENDING_ACCEPTANCE。

### 2026-11-15 Game 冷开局缓存优化 DONE

- provider 候选池/latest 缓存、启动预热、factor_catalog 缓存已发布；70 游戏/生产测试与 47 前端守卫通过。
- 公网热开局 2.797s（此前 26.16s），每日 latest 推进仍会刷新；不做窗口读取/计数预过滤。
- 快照 display_code 错位已修，真实 DB 匿名不变。仅 WSL qre-game 重启；用户批准本轮 commit/push。

### 2026-11-15 《我不是股神》公网上线 DONE

- 用户解除冻结并明确要求上线、commit/push。入口 `https://aguhuice.com/game`，按需直读 WSL 只读库 + 主动反向隧道；ECS 无行情明细。
- Windows S4/换股/总结与缓存修复已整合；68 游戏/生产测试、47 前端守卫通过，真实公网开局/隔离/回合与 DB 终局 reveal 通过。
- qre-game/qre-game-tunnel enabled/active，nginx 备份可回滚。已知冷开局 22–26 秒，性能优化待后续 profiling。
- phase = DONE（本轮用户已批准 commit/push）。

### 2026-11-14 用户人工测试，冻结推进

- 当前只核查并记录 Windows 任务 `ea982ae0e7d0`：三项修复已写进 Windows 工作区，但权限门导致 Hub **failed / exit 126**，pytest 与 commit 均未执行；没有新通过数字。
- Windows 静态根因为 EMA 跨 basis 缓存污染，拟按 close/typical/average 分离缓存；WSL 尚未同步、未复验，原 **54 passed / 3 failed** 仍是最近可信实测基线。
- 用户正在人工测试；**不继续同步、不修代码、不部署、不 commit/push、不派新任务**。phase = PAUSED_FOR_MANUAL_TEST。

### 2026-11-14 《我不是股神》Windows 第三轮已集成，验收未全绿

- `game/windows-dev` 至 `fd832b8` 的 S1/S2/S3、真实快照驱动、显式连播和两位小数已进入 master 工作树；唯一模板冲突已解决。
- 游戏套件 **54 passed / 3 failed**；模板/静默失败守卫 **47 passed / 13 skipped**；`git diff --check` 通过。
- 剩余：两项旧 T4 测试仍依赖废弃契约；typical_price 真实审计有 691 mismatches，须单独定位，禁止直接删断言或回退审计实现。
- 按 Game 边界仅本地集成，**未部署 ECS、未 commit/push**。phase = INTEGRATED_WITH_REQUIRED_FIXES。

### 2026-11-13 /api/results 列表 OOM 治本修复

- 触发：用户管理员账号 `17157845743` 点「回测记录」报「加载失败，请稍后重试」。
- 第一轮已完成：根因定位（uid=6 名下 130 条 / chart_data 合计 135 MB 被整列读取）→ `app.py` 改只取 `chart_data->'metrics'`（4196/4211 行）→ 回归 103 passed → 备份 `app.py.bak-2026-11-13-2003` 后部署 ECS 并重启 → 内存 145MiB → 约 122MiB、无新 OOM。
- 第二轮已完成（20:44，用户否决治标）：`api_results_list` 4189–4232 改**真 SQL 分页**（ORDER BY/LIMIT/OFFSET/COUNT 全下推；NULL 排序语义照抄旧契约 + `j.id` tiebreaker），`api_strategy_detail` 改子路径并保留 LIMIT 100，第 39 行 import `bindparam`；新增多页/NULL 集成测试 → **105 passed**；psql 实测单请求 **30 kB vs 135 MB**、COUNT=130、翻页 overlap=0；备份 `app.py.bak-2026-11-13-2044` 后部署，md5 `86e9ab488751d8a7d2a82406c561fddc`、MemoryCurrent≈139.7 MiB、首页 200 / 匿名 401、无新 OOM。
- 系统护栏已完成（22:47）：F-26 drop-in MemoryHigh=650M / MemoryMax=800M；F-28 停用 docker/containerd/tuned/multipathd，fail2ban 保留。整机 available 842→954MB，公网页面正常、无新 OOM；F-25 swap/升配暂缓。
- 待办：用户浏览器登录态端到端复核（生产登录态接口未实测）；`excess_return` 落真实列 + 索引（DB 侧排序仍 ~800ms）；`_result_cols` 不动；commit/push 等验收。
- phase = DONE（待用户浏览器复核）

### 2026-11-12 game 第二轮裁定已提交（纯文档）

- Windows 第二轮回传的三项待裁定已定稿：`22_TRADING_GAME.md` §16、`46_GAME_WINDOWS_TASKS_2026-11-12.md` §11+§12；进度见 `05_PROGRESS.md`，决策条 `QRE-GAME-CONFIG-WHITELIST-AND-STATE-ADDITIVE` 见 `06_DECISION_LOG.md`。
- **开局白名单**：`game_bars ∈ {250,750,1250}`、`initial_cash ∈ {10万,50万,100万,500万}`；默认仍 1250 / 100 万 → 22 号旧验收不作废、不重跑。白名单是**服务端最终闸**，前端下拉只是便利，篡改请求体必须被拒。
- **播放控件**：播放/暂停/单步/倍速**计入阶段 1 验收**（22 号 §8 原有设计项，属还欠账）；守 V1.1 回合制——单根收束动画不自动进入下一回合；用户显式开启连播时允许跨日自动推进，每天仍真实结算，倍速同时调节单根动画与连播节奏。
- **`_state` 三字段只增不改**：`initial_cash`（元，默认 100 万）、`return_pct`（小数比率、含摩擦）、`max_drawdown`（小数比率、恒非负，负号由前端转换）。三键尚未合入 master，属**契约预告**，下游缺键按可选读取不抛错。
- **归 WSL（不派 Windows）**：T2 六项测试入库为 `tests/test_game_windows_fixes.py`、既有 tests 补 `encoding="utf-8"`、T5 脱敏快照生产（`scripts/game/export_snapshot.py` 与 `data/game_snapshots/` **尚未创建**）、SaaS 蓝图注册/鉴权/部署、`average_price` 上游输入。
- **已派 Windows 第三轮 W1–W5**（46 号 §12）：W1 样本 `vol/amount` 单位（手 / 千元）是唯一阻塞 cherry-pick 项；集成由主 Agent 把 Windows 两提交 `d10cfb1`、`f6385d8` cherry-pick 到当前 master。
- 本轮仅文档改动：**未 push、未部署 ECS**。phase = DONE。

### 2026-11-11 UI 与游戏 Windows 分离（方案 A）

- 用户裁定：UI 与《我不是股神》都放 Windows 开发，WSL 只留核心功能且保持干净。
- 权威契约：`45_WINDOWS_UI_GAME_SEPARATION_2026-11-11.md`——目录归属表、分支与提交流程、WSL 干净规则、验收命令。
- 核查结论：模板三目录独立、静态集中 `gui/static/`（34 个）、游戏在 `game/` 子包；**`gui/saas/app.py` 是后端归 WSL，只有 `saas/templates/` 归 Windows**。
- 方案 A 不需要物理搬离仓库；Windows 按目录与分支工作。

### 2026-11-11 本周收官与近期总结

- **本周工作总结**：`44_WEEKLY_SUMMARY_2026-11-11.md`（CF 118/118、并行 2.1×、韧性修复、参数快照、上云定型、游戏分离、备份、分钟线裁定）。
- 全部工作已提交（未 push）。
- **PC 将重启**：大库首次备份若在重启前未跑完，weekly 脚本有 trap 会清理半成品，**周日 03:00 定时自动重做**。
- 本周交易日结束后再做：分时数据下载同步 + 分钟线压缩。

### 2026-11-11 两个零交易 CF 修复重跑完成

- CF-018 → job356（45,983 笔，总收益 -8.30%）；CF-074 → job357（10,165 笔，总收益 +8.47%）。
- showcase 白名单已换到新 job（job251/310 → 356/357），`CF_RESULT_INDEX.json` 已刷新。
- 另修 `--retry` 与 `--resume` 空转 bug（commit e0f6ba6）。
- 状态：CF 全量队列 118/118 完成且两个零交易已修复；无在飞任务。

### 2026-11-11 上云扩容方案已定型（暂不执行）

- 正式选型写入 `32_CLOUD_FULLSTACK_PREP_2026-11-03.md` **§0**：实测输入、拓扑、三档配置（默认推荐版）、联网规则、迁移灰度、成本估算。
- 默认方案：**用户端 2C4G + 计算端 8C16G + RDS PG 4C16G/1TB ESSD + OSS**，同地域同 VPC 内网互联，产物放 OSS。
- 核心原则：**计算必须挨着数据库**，禁止「库上云 + 计算留本地」。
- 状态：**仅定型，不执行**；买云后按 32 号 §5 Runbook 一键部署。

### 2026-11-11 回测参数快照（已部署 ECS，待验收，未 commit）

- 新端点 `GET /api/saas/jobs/<id>/params`：完整 `params` + 策略 YAML/nl_text/entry_mode + 幂等键；权限与 `/api/saas/jobs/<id>` 一致。
- 结果页新增「回测参数」折叠卡：参数全表 + YAML 全文 + 复制 JSON / 复制 YAML / 用同样参数重跑（新幂等键 `-rerun-<ts>`）。
- 测试 146 passed, 13 skipped；6 段 inline JS `node --check` 全过。
- 生产备份 `/tmp/qre-params-snapshot-pre-20261111/`，qre-saas MainPID 2175084，公网 `/saas/` 200、参数端点 404（不存在任务）、job 页含卡片。
- **两条 UI 纪律（新）**：job 页 harness 只抽取 `const ACTIVE =` 到 `// --- 回测重播` 之间的脚本，新顶层函数必须写在该区间内；新 DOM 元素的事件绑定放渲染成功之后，不能放顶层。

### 2026-11-04 CF 长期事件监视（运行中，本窗口只做 CF）

- 每个任务开始/终态自动追加 `40_CF_QUEUE_EVENT_LOG_2026-11-04.md`；索引已接入 README。
- 监视器：`bash-aycthp2x` / PID 151503，命令 `uv run python scripts/classic_catalog/event_watch.py`；去重状态 `.tmp/classic-catalog-fullscale/events_state.json`。
- 切换 agent 后先读 40 号事件日志，再按 36 号 runbook 恢复。

### 2026-11-05 CF 队列第二次 502 恢复（运行中，本窗口只做 CF）

- 中断：主队列 `bash-yzge3q4y` 提交 CF-038 时 WebBridge `HTTP Error 502` 连续重试 5 次后退出（基础设施瞬断，非策略失败）。
- 处置：`list_tabs` 返回空 → `navigate` 重建标签（tabId **1523279794**，group「经典策略全量回测」）→ evaluate `/api/saas/me` 200（session 用户 id=29 `classic-final-*`）→ 生产 SQL 查 `idempotency_key LIKE 'CF-038-%'` **无记录**（未重复建单）→ resume。
- 当前 fullscale 后台任务：**`bash-3qa67gs0`**（PID 496191，`disable_timeout=true`），命令 `set -a && source /etc/qre-saas-worker.env && set +a && uv run python scripts/classic_catalog/fullscale.py --resume`。
- 进度（2026-11-07 20:32）：**已完成 64/118（54%）**。CF-063 job299 completed（161446 笔）、CF-064 job300 completed（11 笔）；运行中 **CF-065/job301**（17:44:49 起，已 167 分钟）；DB `failed=1`（仅已被取代的 job298），worker 内存 2.49G/18G。驱动曾因 `wait_owner` 3h 上限抛 `TimeoutError` 退出，监管 12 秒内自动 `--resume` 续跑（pid 78177），零重复建单；`fullscale.py` 等待上限已提至 6h（21600s，未 commit）。
- **状态（2026-11-11 00:19）：CF 全量队列 118/118 完成（100%）**。驱动 23:23:38 `rc=0`、监管 23:25:51 正常退出；生产 119 completed（CF-005 重试多 1 条）+ 2 failed 历史行（job298/job319，均被重跑取代）+ 0 active。交易数合计 31,847,255（中位 104,904，最大 CF-022 2,693,401）。**遗留复查项**：CF-018、CF-074 零交易，需确认是策略口径问题还是因子缺失。异常与待办在 `41_CF_RUN_ANOMALY_LOG_2026-11-09.md`。`event_watch`（pid 2811）仍在跑，可按需停止。
- **基础设施失败韧性（2026-11-09 已实现，待重启生效）**：①worker 回传对 429/502/503/504 有限重试（退避 5/15/45s，服务端按 upload_token 幂等=断点续传），其余 4xx 仍终态；测试 16 passed + worker 回归 63 passed。②驱动 `is_infra_failure()` + `AUTOMATIC_RETRY_CAP=2`：`result_upload_*`／数据库未就绪自动换键重跑，策略/因子类失败仍立刻停；测试 11 passed。生效靠 `switch_parallel.sh`（pid 723280，11:12 起）在队列排空后 restart worker + 重拉驱动。
- **重跑机制**：`fullscale.py --retry CF_xxx`（可重复）按 CF 累计键版本 `v1→v2→v3` 换幂等键重提，计数在 `.tmp/classic-catalog-fullscale/retry_counts.json`；服务端按 `(user_id, idempotency_key)` 去重，不换键的「重跑」只会拿回旧失败 job。
- **`ps` 里的「第二个 supervise.sh」不是重复实例**：那是监管 `$(run_fullscale)` 的命令替换子壳（`ppid` 指向监管），`flock` 单实例语义成立。
- **CF 工具链已入库（2026-11-07 用户批准，commit `35e6abb`，未 push）**：`scripts/classic_catalog/`（6 个脚本，含 `fullscale.py --retry`）、其 4 份测试（34 passed）、`deploy/saas/qre-saas-worker.service.d/db-ready.conf`、`docs/agent/40_CF_QUEUE_EVENT_LOG_2026-11-04.md`、README 索引行。`AGENTS.md` 与 `src/` 下的既存未提交改动非本轮工作，未纳入、未触碰。
- **自愈监管（2026-11-06 新增，2026-11-07 加单实例锁并入库）**：`scripts/classic_catalog/supervise.sh` 常驻（每 120s，`flock` 单实例；本轮 pid 2949），队列不在跑时自动「重建 WebBridge 标签 → 校验 `/api/saas/me` → `fullscale.py --resume`」，监视器丢失自动拉起，连续 3 次快速失败写 `SUPERVISOR_HALTED` 交人工；日志 `supervisor.log`。昨夜三次 `HTTP 502 Bad Gateway`（均在 submit 阶段，非任务失败）已由其自动恢复，零重复建单，中断每次约 2 分钟。
- **worker 启动前置（已落地，用户批准）**：`qre-saas-worker.service.d/db-ready.conf` 的 `ExecStartPre` 等 `pg_isready`（≤600s）+ `TimeoutStartSec=900`，仓库副本在 `deploy/saas/qre-saas-worker.service.d/`；装机用 `daemon-reload` 但**未 restart**（保护在飞任务），下次服务启动生效。重启时序本身**未实测**。
- 仓库状态：CF 工具链已入库（HEAD 见 `git log --oneline -3`，未 push）；工作树仍有既存未提交改动（`AGENTS.md`、worker/portfolio/chanlun 等），**不要触碰或提交**。

### 2026-11-04 CF 队列首次 502 恢复（已完成，历史）

- 原后台 `bash-cz16zhmh` 在 CF-022 完成后因 WebBridge 502 退出；CF-012~022 均 completed。
- 已重建 `classic-catalog-smoke` 浏览器会话；CF-023 未重复建单，对应 job258、owner=6；由 `bash-yzge3q4y` 串行续跑至 CF-037。

### 2026-11-04 使用说明首列防折行（已部署待验收，未 commit）

- 当前 HEAD `14f8209`（前两轮 UI 已提交、未 push）；本轮 help.html + 测试未提交。
- 七个说明区块首列统一 160px；51 项测试与公网双视口浏览器验收通过。
- ECS qre-saas MainPID 961521，备份 `/tmp/qre-help-firstcol-pre-20261104/`；worker/CF 未动。

### 2026-11-04 个人中心紧凑列表、FRM 与缩放残影（已部署待验收，未 commit）

- 当前 HEAD `cd4f68b`（上一轮 UI 已提交、未 push）；本轮 4 个 UI 文件 + 聚焦测试仍未提交。
- 列表固定高度已移除；FRM 参考卡并入主指标条（4+3）；K 线缩放只更新买卖点序列，不再全量 replaceMerge。
- 相关测试、TV 全套与专项浏览器探针全绿；ECS qre-saas MainPID 958545，备份 `/tmp/qre-ui-zoom-layout-pre-20261104/`；worker/CF 未动。

### 2026-11-04 Windows UI 个人中心与详情一致性（已部署，commit cd4f68b，未 push）

- `ui/profile-center` 26d0ea4 与 `ui/detail-consistency` 56c8658 已整合并提交；主 Agent 补 VaR/ES 参考卡并保留个人中心后台轮询容错；定向测试及 TV 真实浏览器验收全绿。
- 当轮 ECS qre-saas MainPID 954143，生产备份 `/tmp/qre-ui-profile-detail-pre-20261104/`；worker 与 CF 队列未动。

### 2026-11-04 Authing 完全移除（未部署/未 commit）

- 详情见 `36_CASDOOR_AUTH_PLAN_2026-11-04.md` §7.9 与 `05_PROGRESS.md` 同日条目。
- 已删除：`gui/saas/authing.py`、`tests/test_saas_authing.py`、`GET /saas/login/authing`、`POST /api/saas/auth/authing`、`POST /api/saas/auth/bind`、登录页 Authing 入口、`users.authing_id`/`idx_users_authing`（schema 幂等 DROP）、`oidc_client` 的 authing 分支。
- 权威收敛：自建手机号 + 密码/短信登录为主入口；Casdoor 为唯一 OIDC provider（`auth_identities(provider, sub)` 映射）；会员/配额仍由 `users`/`tier_policies` 决定。
- 验证：`test_saas_casdoor.py` + `test_saas_oidc_client.py` + `test_gui_saas_pages.py` **119 passed**；全量套件见 `05_PROGRESS.md`。
- 未做：生产部署、生产库列与环境变量清理、老 Authing 用户迁移；未部署 ECS、未重启 qre 服务、未 commit / push。

新增 `gui/saas/membership.py`（纯函数，会员档位/配额视图/watch 上限统一判定）；`app.py` 新增
`POST /api/saas/auth/reset`、`GET /api/saas/membership`，密码登录加防爆破（新表 `login_attempts`，
同 target 5 次失败锁 15 分钟，验证码路径不变）；watch/创建任务配额/`/console/users` 三处改用
`membership`，原有文案未动。测试 19 passed，相关回归 338 passed。UI、ECS 部署与 DDL apply 未做；
未 commit/push。接口契约与风险见 36 号 §7.7。

### 2026-11-04 Casdoor 自建登录本地打通（未部署/未 commit）

本地 Casdoor（容器 `casdoor`、卷 `casdoor-data`、`deploy/casdoor/app.conf`、admin/123 仅本地）已
healthy；新增通用 OIDC 适配器 `gui/saas/oidc_client.py`、`/saas/login/casdoor`、callback 按 state
归属分流（Authing 行为不变）、登录页条件入口与 `auth_identities(provider, sub)` 映射。
测试 8 + 18 + 回归 38 passed，真实 E2E（`POST /api/login` 取 code → callback → `/api/saas/me`）通过。
待做：密码登录 UI、QQ 真实端到端、短信、staging、生产 PG 库、迁移脚本。未部署/未重启/未 commit。详见 36 号 §7。

### 2026-11-03 缠论结构策略本地首版（未部署/未 commit）

公网生产 app.py/lab_result.py/cloud_schema.sql 与本地逐字节一致，results 10列与CF结果合同已对账。
新增 `strategy_type=chanlun_structure`、结构核心、示例YAML、single/batch统一执行和动态结构止损/2R；
251项定向测试通过。首版前缀重算仅供小样本，不支持shared/做空/滚仓/tick；真实DB小样本与性能验收待 CF 重负载安全窗口，全量前必须增量优化。详见 CR、09、10。

### 2026-11-03 CF 队列瞬断修复并恢复（未 commit）

CF-001/job227 等待驱动曾因 WebBridge 返回 HTML 错误页中断；step5review 已将命令层
Unexpected token '<' / Failed to fetch / 网关错误等白名单瞬断纳入有限重试，确定性业务错误不重试。
主 Agent 独立复跑 31 passed。job227 原任务仍 running，通过同一幂等键恢复队列仍返回 227，
未重复创建；当前后台任务 `bash-js9urwam`，继续 CF-001~118 串行等待。

### 2026-11-03 CF-005/job232 全市场内存失败修复（未 commit/未部署/未重启 worker）

job232（`bo04a_darvas_box_breakout`）全市场全期 `engine_error`：子进程 RSS 10189MB 超 9830MB
早停线。artifacts 已落 5201 个逐股目录与 summary/rolling/symbol_month_returns/png，死于
`write_full_market_report` 的 ledger → round_trips → symbol_performance → equity_curve →
drawdown → excel 阶段（第 2 次现场 mtime：summary 04:57:11 → png 05:28:33 → 05:29:50 被杀）。

根因四处：`portfolio/io.py::write_batch_result` 把 5201×4247≈22.1M 行 equity_curve 全量常驻
dict（合成外推 ≈2.8GB）；`portfolio/analytics.py::_collect_window_return_rows` 全量
concat→datetime→groupby 做 4 次；`portfolio/full_market_report.py::build_full_market_equity_curve`
全量 concat 后再复制多份 22M 行；`write_full_market_excel` 用 openpyxl 普通模式逐 cell 写
TradesLedger+RoundTrips≈140 万×20/22 行（9.6 万行合成实测峰值 +730MB，线性外推 +16.9GB，
与现场 10.19GB 一致，是 RSS 直接来源）。

修复（最小、口径不变）：`_LazyEquityCurves` 惰性映射；window 汇总逐股小 DataFrame；
equity curve 两趟 250 只分块累加；ledger/round_trips 分块 flush；Excel 改
`Workbook(write_only=True)`。未改 `streaming_batch.py` 的 250 只分块、内存上限、`stock_daily`、
产物列/文件名/目录结构。定向 9 文件 206 passed、全量 3595 passed/33 skipped。**未跑真实回测、未部署、未重启、
未 commit；部署前置门与回滚见 `04_TASK_HANDOFF.md` 的 CF-005 段。**

### 2026-11-03 默认不限持仓（已部署，未 commit）

网站新建策略与后续 classic 队列/手册均改 `max_positions=0`；历史 job 不改不重跑。
118 个经典冒烟及 CF-001 原配置为 10，但全部走 batch 独立逐股路径，BatchBacktestRequest 不含
max_positions，因此实际交易截断任务数为 0。定向 22 passed，ECS MainPID 621570 生产 value=0。
CF-001 等待驱动另因 WebBridge HTML/extension_error 中断，step5review 正在修复，非策略/参数失败。

### 2026-11-03 视频输入入口纠错（已完成，未 commit）

CF-001～CF-118 全部转换完毕：`video_inputs.csv` 的 `entry_mode` 仅保留 `nl`（75 条）与
`wizard`（43 条），`yaml` 演示入口清零；`VIDEO_INPUT_GUIDE.md` 同步删除 YAML 演示入口说明，
自然语言条目改为整段纯中文文本（不含 YAML、表达式、函数调用或代码式入出场规则），
自选因子条目改为中文条件逐项选择。统一 `max_positions=0`，其余回测参数逐条与 CF-001 一致；
`max_holding_days`、核对用入出场表达式均与 `inventory.json` 一致。CF-001 整段原样保留；
已执行任务未修改、未重跑。检查脚本通过：118 条完整、入口分布 75/43/0、NL 表达式残留 0。
该要求只针对视频/后续入口演示，不改变 CF 原始 YAML 执行合同；未跑回测、未 commit/push。

### 2026-11-03 P1-13 回测输入参数完整展示与一键复现（本周 planned）

现状核查：`jobs.params JSONB` 和策略原文/最终 YAML 已保存，`GET /api/saas/jobs/<id>` 可读；
结果页仅展示主要参数摘要，重跑链接只带 `strategy_id`，尚未恢复完整 params。本周补齐完整参数展示、
标准化 run_config 与原输入一键复现；已登记权威 TodoList（14 号 §11.8），不改运行中的 CF 参数。

### 2026-11-03 118 经典策略视频输入手册（文档-only，未 commit）

已按用户视频录制需求生成 `docs/auxiliary/video/VIDEO_INPUT_GUIDE.md` 和 `video_inputs.csv`：
逐项含 CF 编号、名称、演示入口、可复制 NL 文本/YAML 路径、实际入出场表达式与策略风控；
统一列出两年 100 股冒烟及全市场全期参数。118 行完整性校验通过，不影响正在执行的 CF 队列。

### 2026-11-03 Builder 穿越语义修复（已部署，待用户验收）

step5review 已修复 `strategies/compiler.py::_compile_expression` 将
`crosses_above/crosses_below` 降级为当日 `>/<` 的遗留 bug：新增
`gui/nl_semantics.render_cross_expression()` 复用 `CROSS_CANONICAL`，常量操作数不 shift；
普通比较语义不变。合成序列验证只在穿越点触发。主 Agent 独立复跑全量
**3454 passed, 34 skipped**，文档/secret/diff 门禁全绿；已部署 ECS（MainPID 617557），
生产 `/saas/new` 与 `/api/saas/factors` 均 200。未跑全量回测；用户已批准并提交推送 `0f3b56a`。
任务流水见 `26_WEEKLY_HANDOFF_2026-11-02.md` §7。

### 2026-11-03 P0-9 回传可靠性剩余修复（step5review 后台实施中）

用户明确按原计划交给 step5review 后台推进，主会话用于接收新任务。范围为 CR 剩余五项：
分片上传、20MiB 截断显式标记、worker 临时产物安全清理、batch progress 更新、reaper 防重算加固。
要求先补失败测试并做协议/小样本验证，不跑全量回测、不删除压测遗留归档、不自行部署/commit/push；
主 Agent 后续独立验收并统一部署。动工前已登记 `26_WEEKLY_HANDOFF_2026-11-02.md` §7。
五项首版已交付（子代理全量 3506 passed），但主 Agent 静态审查发现 **Required Fix**：
failed/上传未确认时清理沙箱会删除唯一完整副本。已退回 step5review 修正为“仅云端完整副本确认后清理”，
当前未部署、未重启；全量复跑与发布等待经典策略冒烟批次的安全窗口。
**Required Fix 已复核通过**：仅 completed + 上传开关开启 + 全批回传成功 + result_files 未截断/无缺失才清理；
上传失败、上传关闭、截断、取消/过期/未知均保留。定向 **113 passed**，门禁全绿。

### 2026-11-03 当前发布基线：P0-9 + 经典冒烟全绿

P0-9 全部上线：两项 Required Fix（失败/截断保留沙箱、服务端终态 progress=100）已复核；
job226 完成且 100/结果已回传；ECS MainPID 619948、worker PID 903879，result_files 列已 apply。
经典冒烟 **118/118 completed**，数值异常0；独立全量 **3524 passed, 33 skipped**。
均尚未 commit。下一步由 step5review 实施 P0-10 安全准入、在途预算、RSS 早停与 12GB 子进程上限，
使超限任务可读失败而非 OOM，再启动 CF；35 号初稿“cgroup 未生效”已更正为生产 qre-saas-worker 18G 生效。
**P0-10 已完成并生效**：独立全量 3567 passed+33 skipped（1 个临时库 teardown 环境错误隔离复跑通过），
worker 已重启至新安全调度。CF-001 首次启动未建 job：WebBridge 502；step5review 已修 classic 驱动有限重试与恢复会话
（18 tests passed、幂等键不变）。**CF-001 已正式创建 job 227**，策略 bo01a_donchian_20_breakout，全市场全期执行中。

### 2026-11-03 CF-001~118 全期全量自动队列（用户授权，待冒烟收官启动）

用户明确：当前冒烟结束后立即按编号逐个执行全期全量，一次只跑一个；失败自动派子代理补因子或修 bug，
无需逐项批准。执行合同已写 `36_CLASSIC_FULLSCALE_AUTO_RUNBOOK_2026-11-03.md`。
启动前必须完成 P0-9 发布与结果汇总；修复后先小样本再恢复当前编号；不擅自改 `stock_daily`，
子代理不自行部署/commit。预计 85–140 小时多日队列，当前尚未创建 CF job。

### 2026-11-03 经典冒烟收官与 wizard holding 自动修复

118 项已跑完：104 completed / 14 failed；失败全部为 wizard 可表达策略，统一 `holding section is required`，
因子列无新增缺失，未见非有限/极端收益。另有 wizard 24 项能力边界回退、NL 13 项语义不一致回退、零交易5项。
用户已授权失败自动修复；step5review 正在以 TDD 修向导 holding 生成，主 Agent 验收部署后重跑14项小样本。
CF 队列尚未启动，先完成本修复与 P0-9 发布。

### 2026-11-03 P0-10 容量模型重建（step5review 后台分析中）

用户要求继续主线并交 step5 执行。当前先做**只读模型与调度方案**，不改与 P0-9 未发布改动重叠的代码：
基于既有三项全期压测、31 号资源模型和 R2 调度实现，重建按交易笔数/聚合规模的内存估算、
保守准入与并发建议、验证方案。不得新增压力测试/硬件任务，不跑全量 pytest，不部署/commit；
待 P0-9 发布后再单独实施调度代码。
**只读分析已完成**：`35_CAPACITY_MODEL_2026-11-03.md`。未知全市场按 17.5GB 保守预算、1/worker；
item3 实测 13.97GB 已越 R-MEM-001 的 11.7GiB 红线，CF 全量前必须解决尾段聚合/报告/序列化分块或取得用户明确裁决，
不得默默越线。另发现本机 cgroup 未生效、P0-9 截断沙箱会带来磁盘常态保留，需同批运维处理。

### 2026-11-03 Windows UIUX 预览环境报告接收

Windows UI agent 报告 8091 预览与 Playwright 7 页 × 2 视口全绿，边界符合 33 号指南；
新增技能/脚本仅在 Windows 工作树，WSL 当前不可见，故尚未做独立代码审查或提交。
已核实上游确有 Windows 非法文件名 `]* | head -1`（误产 shell 输出，内容仅 `symbol page -> 200`），
后续单独清理；8091/auth bypass/本地预览密码严禁进入生产。

### 2026-11-03 P0-5 经典策略公网三入口与统一冒烟（S0 盘点中）

用户明确授权重启当前 118 个本地经典策略（原历史 111 个 + 后续新增 7 个）：先整理指标/含义/出入场说明，再分层随机分配公网三入口测试编译，
最后统一随机 100 股、两年、batch 默认参数冒烟并核对异常与缺因子。**全期全量仍需后续单独授权。**
计划与验收门已写入 `34_CLASSIC_CATALOG_PUBLIC_SMOKE_2026-11-03.md`。**S0 已完成**：
118 策略说明/JSON/生成器落地，2 tests passed；38 个因子引用列均存在，18 个文字穿越 vs YAML 状态差异已标记。
**S1 已通过**：使用既有邮箱注册通道建专用测试账号，公网 NL/wizard/YAML job 89/90/91
均 completed，5 股短区间同一 RSI 策略的全部统计值一致（6 笔/-4.14476817%/-4.80450764%）。
S2/S3 可恢复驱动已完成（7 tests passed）：固定 seed/100 股/两年，NL38/wizard38/YAML42。
旧 YAML schema 首 pilot 失败已通过白名单规范化修复（不改信号/因子/风控）；重跑 job93 约89s、2690笔、指标正常。
其余 117 个正在后台串行执行（bash-rldb1fxj），全期全量未授权。

### 2026-11-02 P1-12 上云完全准备完成（未 commit；未真迁移）

用户要求“不马上迁移，但做好快速部署准备”。已完成 `docs/agent/28_CLOUD_MIGRATION_RUNBOOK_2026-11-02.md` 与 `deploy/cloud/` 脚本：备份、逻辑迁移、对账、产物同步、云端 worker systemd/env 模板。**实测基线**：`tushare_data` 519GB；`stock_daily` 14,888,045 行至 2026-10-30；`stock_minute_1m` 3,648,592,718 行至 2026-10-21；alpha191 43GB。**验证**：4 个 shell 脚本 `bash -n` 全过；4 个 dry-run 全过。**未做**：不购买云资源、不恢复、不切流。

### 2026-11-02 P2-15 默认开启（用户批准，已部署 ECS）

`gui/risk_report.py::generate_risk_report` 默认传入 `include_volatility_series=True`、`volatility_series_max_points=500`。前端已有序列即画 EWMA/GARCH 曲线。实测增量约 +10KB/report。**ECS 已部署**：MainPID 602680，`/static/vol-regime.js`、`/saas/jobs/76` 均 200。**worker 未重启**，新回测需 worker 重启后才真正产出序列。

### 2026-11-03 E 项 M3：validate + sweeps 参数扫描（已部署 ECS并 commit）

计划与完成度登记在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7（动工前六项计划 + 完成后逐项对照 + 下一步）。
实现：`POST /validate`（不执行不计配额 + 成本估计）、`POST /sweeps`（screen/confirm 两阶段护栏、
笛卡尔积串行展开、令牌级上限与会话预算预检、强制幂等键）、`GET /sweeps`·`/<id>`·`/aggregate`
（`sort_by` 白名单、只回数字、缺字段 null）。
**关键决策**：agent job 不占用户会员日配额，容量由令牌级上限 + 会话预算约束（有专项测试锁定）。
**自身缺陷修复**：关闭开关时 POST-only 路由的 GET 会抛 405 泄露路由存在 → 补 app 级前缀闸。
测试新 20 例，**全量 3354 passed + 34 skipped**。ECS MainPID 605487，回滚副本
`/tmp/qre-deploy-20261101T184839Z.bak`；生产 GET/POST × 5 路由全 404 验证。

### 2026-11-03 下载详情按钮改为「当前页加载详情」（不下载源文件）

用户要求：点击下载详情后，应在原页面加载 K 线等详情，而不是下载 gzip 源文件。
已将 symbol.html 的 `#btn-download` 从 `<a href=... download>` 改为 JS 按钮：
调用既有 `/generate` 流程（已存在则 ready，未生成则创建 symbol_detail 任务并轮询），
随后由原 `load()` 渲染 K 线/买卖点/因子/收益曲线。
真实浏览器验证：点击后**无下载事件、无 JS 错误**，详情正常渲染。
`/api/results/<job>/symbols/<code>/download` 原始 gzip 接口仍保留，供需要源文件的场景使用。
注意模板行数约束：`symbol.html` 现 2349 行（≤2350 的 LWC 死代码闸），新增 JS 已压缩到闸内。
全量 3441 passed（部署前）；已部署 ECS（MainPID 615173，回滚
`/tmp/qre-deploy-20261102T034650Z.bak`）。

### 2026-11-03 监控关闭改为停用 + 策略删除同事务清理监控（外键链修复）

用户继续反馈「策略库详情中关闭并删除监控仍无效果」。生产日志确认第二条外键：
`DELETE /api/saas/strategies/20/watch` 触发 `signal_events_watch_id_fkey` → 500。
完整修复分两步：
1. `api_strategy_watch_delete` 改为**停用**（`enabled=false`），保留历史信号，不再物理删除监控；
2. `api_strategy_delete` 改为**同一事务**先删 `signal_events` → 删 `strategy_watches` → 删策略，
   这样无论监控是否停用，策略都能正常删除，不再被两条外键打成 500。
有回测 jobs 的策略仍按原规则 409（保历史可溯）。
新增/更新回归：监控停用保留信号、策略级联删除、停用后可删策略、watch CRUD 幂等。
全量 **3443 passed, 34 skipped**；已部署 ECS（MainPID 615833，回滚
`/tmp/qre-deploy-20261102T040105Z.bak`）。
生产验证：策略 20 的 `DELETE /watch` 返回 disabled=true，`DELETE /strategies/20` 返回 200，
策略/监控/信号均已按事务清理。临时测试会话与用户已清理。

### 2026-11-03 修复「正在监控的策略删除 500」

用户账户 17157845743 的策略 20 正在被监控（`strategy_watches` 有行）。
生产日志确认：`DELETE /api/saas/strategies/20` 触发 `strategy_watches_strategy_id_fkey`
外键冲突 → 500，前端因而「确认后没有任何变化」。

修复：`api_strategy_delete` 在删除前先查 `strategy_watches`，若存在则返回**可读 409**
「该策略正在监控中，请先在策略详情页『关闭并删除监控』后再删除策略」，不再让外键打成 500。
无监控/无回测的策略删除行为不变。新增 2 例回归（有监控 409、无监控 200）。
全量 **3441 passed, 34 skipped**；已部署 ECS（MainPID 614693，回滚
`/tmp/qre-deploy-20261102T033956Z.bak`），生产 strategy 20 现在返回友好 409 而非 500。

### 2026-11-03 个人策略库删除 UX 修正（有关联回测时不再「看似没反应」）

用户报告「我的策略库删除确认后没效果」。实测：API 删除正常；浏览器中无关联回测可删，
有关联回测时后端按设计返回 409 并弹提示。为消除「点了没反应」的困惑：
- `job_count > 0` 的策略**直接禁用删除按钮**，悬停显示「已有 N 条回测记录，不允许删除，
  可重命名或另存新版本」；
- 删除失败时在 `#strat-error` 页面内显示后端原因（不再只依赖 alert）。
新增 `tests/test_saas_records_ux.py` 2 例；全量 3439 passed。
已部署 ECS（MainPID 613402，回滚 `/tmp/qre-deploy-20261102T032816Z.bak`）。

### 2026-11-03 NL 语义优化实施完成 + 个股详情下载按钮补回

- **NL 语义优化（step5review 实施，主 Agent 验收部署）**：
  - 新增 `gui/nl_semantics.py`：穿越校验、canonical 术语表（13 条）、确定性 YAML 规范化；
  - `_DSL_DOC` 重写：穿越必须 `.shift(1)`、MACD 金叉=DIF 上穿 DEA、方法链能力边界；
  - 编译后语义闸 + 修复回路（不达标返回 `semantic_cross_missing`）、canonical 输出；
  - `validate_yaml` 与 NL 后处理增加因子存在性预检（复用别名/注册表纠错层）；
  - `NL_COMPILER_CACHE_VERSION` 升至 `2026-11-03.1`，旧口径缓存自然失效。
  - 真实 DeepSeek 三条编译：SMA5 上穿 SMA200、MACD 金叉死叉均含 `.shift(1)`；RSI 状态语义未误加。
  - **信号级验证**：合成序列 EMA5 仅上穿一次 → 恰好 1 个入场信号（旧口径会 31 天持续为真）。
  - 全量 **3437 passed, 34 skipped**。
  - 已部署 ECS（MainPID 612103，回滚 `/tmp/qre-deploy-20261102T031151Z.bak`）。
  - **过程记录**：step5 的在制品曾被主 Agent 的 `git add -A` 混入 `83a3a92`/`7e78af3`
    两笔 capacity/cloud 提交，本记录用于澄清归属；不重写历史。
- **个股详情下载按钮**：新增 `GET /api/results/<job>/symbols/<code>/download`
  （与详情页同权限，showcase/分享只读也可下载），symbol.html 头部补「下载详情」按钮；
  P0-8 冻结路由清单已登记。生产 job 83 的 600519 详情与下载均 200。
  注意：job 83 原始产物是研究格式，SaaS 详情需按需生成（已验证 gen_job_id=84→ready）。

### 2026-11-03 资源模型 + 全链上云准备 + 清理不可信产物并挂可信 showcase

- `31_RESOURCE_MODEL_2026-11-03.md`：时间=固定开销+0.026s/股年+0.0026s/笔；高换手策略按 14GB 预算；
  用户增长所需 worker/DB/存储/网络扩容公式（含日 10/50/100/300/1000 任务档）。
- `32_CLOUD_FULLSTACK_PREP_2026-11-03.md`：DB 吞吐优化（NVMe/临时盘/只读副本/参数）、
  DB↔worker 传输优化（分片上传+对象存储+presigned URL+produced_bytes）、快速部署 Runbook；未实际迁移。
- 删除 item1/item3（NL 穿越语义错误）：stress DB jobs 6/8 + results + 产物目录（1.1GB+1.7GB）。
- **可信 RSI 结果已挂经典策略展示**：item2 导入生产 job 83（status=completed），
  `/srv/aguhuice/uploads/job_83` 同步 973MB/26026 文件；`/saas/showcase`、`/saas/jobs/83`、
  summary、symbols 均 200。该 job 来自压测计算结果导入，不是新生产回测。

### 2026-11-03 NL 语义优化与转义项目立项（用户最高优先，step5review 后台实施）

用户原话核心：MACD 金叉死叉都能理解错，更复杂任务无从谈起；同一中文描述每次编译出不同 YAML
就是失去准确性。`CR-2026-11-03_nl_semantics_optimization.md` 已立项（扩展并取代 11-02 CR）。

- 根因（代码级）：`_DSL_DOC` 明确教模型「上穿/下穿请改写为当周期比较」——prompt 主动降级；
  few-shot 无穿越示例；**没有编译后语义校验层**；**没有因子存在性预检**；缓存版本未 bump。
- 四切片：S1 穿越语义修复（含编译后语义校验层，不靠 prompt 自觉）、S2 因子存在性预检、
  S3 中文语义字典（金叉死叉/快线慢线/回调/支撑/N 日均线/放量缩量/突破）与规范化输出、
  S4 真实冒烟 + 信号级验证（EMA5 只穿越一次 → 只 1 个入场信号）。
- step5review（agent-209）后台实施，**不自行 commit/push/部署**；主 Agent 验收后部署提交。
- 硬约束：不改引擎与 wizard 行为、禁止编造因子名、状态语义不得误加 `.shift(1)`、只做小样本。

### 2026-11-03 NL 语义优化与转义项目 S1–S4 实施完成（step5review，待主 Agent 验收/部署）

实施内容（`CR-2026-11-03_nl_semantics_optimization.md`）：

- **新模块 `src/quant_research_engine/gui/nl_semantics.py`**（纯函数、零 DB）：
  穿越语义词表（上穿/下穿/金叉/死叉 + 英文）、`cross_semantic_issues()` 编译后
  语义校验、`cross_fix_prompt()` 修复回路提示、`format_semantic_error()` 报错、
  `SEMANTIC_DICTIONARY` canonical 中文术语表、`canonical_yaml_text()` 确定性
  YAML 规范化（键序稳定 / 标量列表 flow / 无围栏 / 幂等）。
- **S1 穿越语义修复**：`_DSL_DOC` 删除「上穿/下穿请改写为当周期比较」旧约束，
  改为「大于/小于=当日状态（禁止加 `.shift(1)`）；上穿/下穿/金叉/死叉=穿越事件
  （必须用 `.shift(1)`）」+ canonical 模式 + MACD 金叉=DIF 上穿 DEA；few-shot 增
  示例 3（SMA5 上穿 SMA200）与示例 4（MACD 金叉死叉）；编译后语义硬闸——用户说
  穿越而 entry/exit 完全没有 `.shift(1)` 时回喂修复回路（最多 `MAX_FIX_RETRIES`
  轮），仍不合法返回 `code=semantic_cross_missing` 明确报错，**绝不静默降级**；
  `NL_COMPILER_CACHE_VERSION` bump `2026-10-26.1` → `2026-11-03.1`。
  状态语义不误伤：`rsi<20`、`sma60>sma200` 无穿越词 → 不触发闸、不加 shift；
  单边 shift + 常量比较的合法混搭只出 warning。
- **S2 因子存在性预检（= M7）**：`engine.validate_yaml(yaml_text, column_lookup=None)`
  新增可选参数（不传 = 既有结构校验，wizard 路径零变化）；`factor_correction.
  factor_existence_issues()` 复用别名/注册表纠错层给出候选与可自动纠正写法；
  lab `/api/validate`（DB 优先、快照兜底）与 agent API `/validate`（快照）接入。
- **S3 语义字典与规范化输出**：术语表含快线=DIF/慢线=DEA、N 日均线(SMA) vs
  N 日指数均线(EMA)、回调/支撑/压力/放量/缩量/突破；**先核实 DSL 能力**——
  裸函数调用（`rolling_max(close,N)`）被安全闸拒绝，方法链
  （`close.rolling(20).max()` / `low.rolling(20).min()` / `vol.rolling(5).mean()`）
  合法且可执行，字典只给方法链写法 + 已落库预计算列（hhv_N/llv_N/vol_sma_N）；
  golden dataset `tests/fixtures/nl_semantics/golden_cases.yaml`（9 例中文描述 →
  期望 YAML 结构合同，含/不含 `.shift(1)`、因子列名、是否穿越事件）。
- **S4 真实冒烟与回归**：三条真实 DeepSeek 编译全部正确（SMA5 上穿 SMA200 两侧
  带 shift；MACD 金叉死叉 DIF/DEA 带 shift；RSI 持续状态无 shift + 持仓 5 天 +
  止损 8%）；附加探针验证状态语义与单边穿越无误伤；信号级验证：EMA5 只上穿
  EMA200 一次的合成 60 日序列 → 编译表达式只产生 1 个入场信号（第 22 日）与
  1 个离场信号（第 54 日），同序列当日状态写法 31 天持续为真；全量
  `uv run pytest -q -p no:randomly` **3435 passed, 34 skipped**（基线 3388）。
- **测试**：新建 `tests/test_nl_semantics.py`、`tests/test_nl_semantics_golden.py`；
  按新语义口径更新 `test_gui_nl_compiler / test_nl_factor_pipeline /
  test_gui_factor_correction / test_gui_app / test_saas_agent_api /
  test_saas_nl_compile_cache / test_nl_input_guard / test_saas_public_beta_ops`
  （原 fixture 把穿越写成当日状态，正是本 CR 要消灭的错误口径）。
- **证据**：`.tmp/nl-semantics-smoke-2026-11-03.log`（三条真实编译 + 三个探针的
  完整 YAML）、`.tmp/nl_smoke_real.py`、`.tmp/nl_smoke_probe.py`。
- **遗留/待主 Agent**：未 commit/push、未部署 ECS、未重启 worker；`10_REVIEW_REPORT.md`
  的验收记录留给主 Agent；`26_WEEKLY_HANDOFF_2026-11-02.md` §7 已登记 done。

### 2026-11-03 评审修复 B1–B6（CR-2026-11-03_review_fixes_b1_b6.md）

主 Agent 自查 step5 工作后逐项修正：
- B1：`NON_RETRYABLE` 误含 `result_upload_error` → 移除，传输/5xx 恢复可重试（与协议文档一致）。
- B2：成本信封改**两段式模型**（`FIXED=85.4s + RATE=0.03773/股年`，用 M6 小样本与 item1/2/3
  实测拟合），`SCALE_PROFILES` 四档换实测锚点；原模型全区间低估 27 倍。
- B3：`usage` 增 `artifact_accounting: "uploaded_only"` + 详情 `artifact_note`——
  只统计已回传产物，全量 run 的 artifact 预算实际失效；根治需 worker 补 `produced_bytes`（已登记）。
- B4：夜间窗口支持跨零点（start > end 按晚段/早段判定），start == end 视为关闭。
- B5：限流清理改为每第 10 次成功计数执行一次（初版把清理放在 INSERT 前导致 NameError 被吞、
  限流静默失效，已被回归测试抓住并修正）。
- B6：`_apply_config_to_yaml` 对非 mapping 的 data 节先校验，避免 500。

全量 **3388 passed, 34 skipped**。ECS 已部署（MainPID 610212，回滚
`/tmp/qre-deploy-20261102T020030Z.bak`），生产三端点 200、agent 无 token 401。

### 2026-11-03 M6 本地端到端验收（隔离 app 18077 + 独立库 + 临时 worker）

用户批准「现在做」→ 先重启本地 worker（PID 430787，P2-14 与 P0-9 worker 侧生效），
再在完全隔离环境（临时库 + `SAAS_UPLOAD_DIR=.tmp/agent-m6/uploads` + 18077 端口 +
`QRE_AGENT_API_ENABLED=1`）用一个**只走 HTTP + Bearer 令牌**的脚本模拟真实外部 agent
跑全流程：capabilities → openapi → schema → validate → research-runs → sweeps(screen)
→ 轮询 → aggregate → 读结果/chart-data → artifacts 穿越拒绝 → 会话用量 → conclusion。

实测发现并已修：
1. **dev 后门用户不存导致签发 500**：`api_tokens` 外键指向 `users(id)`，而 agent 入口
   漏了人工 jobs 入口同款的幂等补行。已修 + 新增回归用例（76 passed）。
2. **测试 YAML 的因子表名写错**（`factors.stock_daily_ta` 不存在，实际是
   `factors.stock_daily_overlap_typical_price`）——属验收脚本问题，非产品缺陷；
   但说明**外部 agent 只能靠 `validate` 提前发现**，而 `validate` 只校验 YAML 结构与
   因子配额、**不校验因子是否真实存在**（`data_missing` 要等 worker 执行才暴露）。
   已记为 M7 候选：validate 增加因子存在性预检（设计文档 §4.2 原本就要求「因子存在性」）。
3. 幂等键在同一库内跨运行复用会被去重——验收脚本改用每次运行唯一的 key（脚本问题）。

### 2026-11-03 M6 验收通过 + 生产开关已打开（用户批准）

- 本地隔离环境端到端验收 **26 项断言全绿**（3/3 job 真实回测完成，259.5s / 6.3MB 产物）；
  可复跑脚本 `scripts/agent_api/m6_acceptance_client.py`，证据
  `scripts/agent_api/m6_acceptance_evidence_2026-11-02.log`；隔离库与上传目录已删。
- **ECS 已开 `QRE_AGENT_API_ENABLED=1`**（`/etc/qre-saas.env`，备份
  `/etc/qre-saas.env.bak-20261102T013344Z`，MainPID 609646）：6 路由无 token 全 401、
  假 token 401、既有五页 200、console 匿名 401。回滚=删该行 + restart qre-saas。
- 本地 worker 已重启（PID 430787），P2-14 参数变体与 P0-9 worker 侧修复均已生效。
- 全量回归 **3385 passed, 34 skipped**。
- **M7 候选（M6 暴露）**：`validate` 增加因子存在性预检——当前因子表名写错要等 worker
  执行才报 `data_missing`，外部 agent 无法在提交前发现（设计文档 §4.2 原就要求这项）。

### 2026-11-03 全量回归两处测试自身问题（已修，非产品缺陷）

1. **第四入口 6 例时间依赖**：M4 默认 `nightly_only=true`，06:00 后跑全套件时 sweep 返回
   202 而非 201，6 例全红。已把非窗口专项用例的令牌改为 `nightly_only=False`，
   并把窗口专项测试改为 monkeypatch 窗口配置（覆盖「窗口内/窗口外/关闭/解析失败」四分支），
   与墙上时钟彻底解耦。**教训：任何默认值受时间影响的特性，测试必须显式设定。**
2. **`test_gui_risk_report.py::test_post_starts_job_and_poll` flake**：10s 墙上时钟截止 +
   后台线程与测试进程抢 GIL，全量负载下偶发超时（实测 1 次；隔离复跑 3 次全绿）。
   截止放宽到 30s 并注明原因。属测试假设过紧，非产品缺陷。

### 2026-11-03 P0-9 结果回传缺陷：A+C 已实施（压测实测立项）

`CR-2026-11-03_result_upload_413_and_uploading_terminal.md`。压测实测：全市场回测 manifest
1,537 part 超过 Flask 默认 `MAX_FORM_PARTS=1000` → 413，42 分钟 / 6GB 计算一个 blob 都没回传；
且 `uploading` 无终态，reaper 会把已算出结果的 job 重排重算。

- A：`create_saas_app()` 显式 `MAX_FORM_PARTS = 5000`（按文件数放大，体积仍由
  `RESULT_FILES_MAX_BYTES` 与 nginx 约束）。
- C：`worker/client.py::upload_files` 把 `HTTPError` 升级为带 status 的 `CloudError`；
  `worker/daemon.py` 抽出 `_report_results()`，回传失败显式 `fail` 落终态——
  4xx → `result_upload_http_<code>`（不可重试），传输/5xx → `result_upload_error`（可重试）。
- `17_JOB_PROTOCOL.md` §3.4 补两个 error_class 与 P0-9 说明；worker 与 SaaS 两侧白名单
  由 `tests/test_result_upload_error_classes.py`（9 例）锁一致性。
- 测试：新 9 例 + worker 相关 80 passed。
- **未实施**：B 分片上传（根治）、§8.5 截断无标记、§8.7 tmp 不清理、§8.11 progress 不更新、
  §8.15 reaper 侧加固（worker 被 kill 在回传中途仍会走重排）。

### 2026-11-03 E 项 M5：结果与产物读取（待全量回归后部署+commit）

计划与完成度登记在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7。
实现：`GET /jobs/<id>/result`（默认**不含** `chart_data`，全市场产物可达数百 MB）、
`/result/chart-data` 按需、`/artifacts/<name>` 受控下载（文件名白名单 + 真实路径必须落在
`job_<id>/` 内 + 文件必须存在，双防穿越）；归属=本令牌创建的 job + 同属主人工 job，他人 404 同体。
TTL：`purge_expired_agent_artifacts()` 纯函数（只清令牌创建的终态 job，人工产物不碰；
目录来源不读 Flask config，供周扫 timer 在应用上下文外调用）——**未接请求路径、未接周扫**。
门禁两次拦住本轮改动并已修正：secret 扫描占位符过滤吞掉合成泄漏值（改用随机形态值 +
新增反向用例）、P0-8 冻结路由清单登记三条新 agent 路由。
测试新 8 例；全量回归结果见提交记录。
**下一步 M6**：真实外部 agent 端到端验收（需用户决定是否打开 `QRE_AGENT_API_ENABLED`）。

### 2026-11-03 E 项 M4：令牌限流 + 夜间窗口 + 审计（已部署 ECS并 commit）

计划与完成度登记在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7。
实现：`agent_rate_limits`（每分钟 PG 原子计数，超限 429 + `Retry-After`，2 小时前行机会式清理）、
`jobs.eligible_at` + claim SQL 单条件（夜间窗口，`nightly_only` 默认 true，窗口外提交返回 202 + `eligible_at`）、
`agent_api_events` 最小审计（只记 token_id/endpoint/ok/error_class/created_at，不落策略文本/令牌明文/IP）、
每令牌限额可在签发时设置（越界收敛到上限）、9090 新增限流/审计/夜间窗口清点。
测试新 10 例，**全量 3364 passed + 34 skipped**。ECS MainPID 606088，回滚副本
`/tmp/qre-deploy-20261101T190011Z.bak`；生产 GET/POST × 3 路由全 404、`/saas/` 200。
**下一项 M5**：结果端点放行 token 归属 + 受控 artifacts 下载 + 产物 TTL 归档。

### 2026-11-03 E 项 M3 计划（validate + sweeps，动工前登记）

计划已登记在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7（validate 合同 / sweeps 两阶段护栏 /
预算预检 / 幂等 / aggregate 只回数字 / 测试 / 部署纪律六项）。
关键决策：**agent job 不占用户人工会员日配额**（否则 50 配置扫描立刻被 3 次/日挡死），
改由令牌级上限（daily_submit_limit / in_flight_limit）与会话预算约束；
worker 容量由 M4 夜间窗口保护。

### 2026-11-03 E 项 M2：research_runs 研究会话容器（已部署 ECS并 commit）

计划与完成度均登记在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7（动工前六项计划 + 完成后逐项对照）。
实现：`research_runs` 表 + 5 个端点（建/列表/详情/状态迁移/结论）+ `research_run_usage()` 预算记账
（jobs 数、`results.artifacts` 体积、墙上时间）+ budget 白名单收敛到 `AGENT_DEFAULTS` 上限 +
9090 研究会话清点。结论只存不解释（用户边界 3）。测试新 13 例，**全量 3335 passed + 34 skipped**。
ECS MainPID 604411，回滚副本 `/tmp/qre-deploy-20261101T183600Z.bak`；flag 关时全路由 404 已验证。

**下一步 M3**：`POST /validate`（复用 `validate_yaml` + `check_factor_limits` + universe 解析，
不执行不计配额）+ `POST /sweeps`（笛卡尔积串行展开、screen 强制抽样/confirm 双确认、
展开前预检会话预算）+ `GET /sweeps/<id>/aggregate`（只回数字不回解读）。

### 2026-11-03 E 项 M2 计划（research_runs 研究会话容器，动工前登记）

用户 2026-11-02 明确「无需再次询问，一直推进任务，但任何任务前后都要把计划与完成度写入长期文件」。
M2 计划已完整登记在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7（含 DDL、端点、预算记账、管理台、测试、部署纪律六项）。
要点：`research_runs` 一等公民（boundary_text/todo/conclusion 原样存储，QRE 不解释）；
budget 白名单键且不得超过 `AGENT_DEFAULTS` 会话级上限；状态机
`planned→running→aggregated→concluded`（`archived` 为 TTL 终态）；
用量从 `jobs.research_run_id` + `results.artifacts` + 起止时间汇总，为 M3 sweep 预算闸铺路。

### 2026-11-02 E 项 M1：外部 Agent API 令牌与能力信封（已部署 ECS并 commit）

第四入口第一阶段落地，特性开关 `QRE_AGENT_API_ENABLED` **默认关**（关时 `/api/agent/v1/*` 全 404，生产 inert）。

- 新增 `gui/saas/agent_api.py`：访问令牌签发/列举/吊销（会话鉴权，明文只回一次、库内只存加盐 hash）、
  `capabilities` 成本信封（4 档 scale_profiles + agent_defaults，数值待压测校准）、
  `openapi.json`（M2–M5 端点标 `x-status: planned`）、`schema/strategy`（StrategySpec JSON Schema，
  含 execution/frequency 等「StrategySpec 容忍但不消费」的透传节）。
- `cloud_schema.sql`：`api_tokens` 表 + `jobs` 增 `token_id`/`research_run_id`/`labels`；ECS 已 apply，
  `aguhuice` 授权核实（SELECT/INSERT 均通过）。
- R-ADMIN-001：9090 总览新增「外部 Agent API」卡（开关/默认限额/令牌清点，限额读执行常量）。
- 测试：新 `tests/test_saas_agent_api.py` 23 例（开关、令牌三态、scope 收窄、成本信封口径、
  openapi/schema 合同、控制台可见性）；**全量 3322 passed + 34 skipped**（零回归）。
- 部署：`deploy/saas/deploy-ecs.sh` 四文件 → MainPID **603714**，回滚副本
  `/tmp/qre-deploy-20261101T182548Z.bak`；生产验证 flag 关时 4 个路由 404、既有四页 200、
  console overview 匿名 401。未重启 worker、未跑真实回测。
- **待办**：用户验收后 commit/push；成本信封数值待 11-02 压测结果校准。

### 2026-11-02 §11.8 增补 F 节「扩展 backlog」（todolist 补全，已 commit）

用户质疑「挂起任务为什么又不见了」。根因：§11.8 的 A–E 只覆盖公测阶段主线，而 §7 挂起/远期清单（10 项）、§8 N1–N4、§11.4 扩容、§11.7 上云，以及 19/20/21/22 专项文档里的远期条目从未并入，形成第二份漂移清单。已在 §11.8 新增 **F 节**（F.1 研究与因子 6 项 / F.2 引擎与工程 9 项 / F.3 数据与运维遗留 9 项 / F.4 游戏 2 项 / F.5 变现与产品 6 项，共 32 项），并写入来源指针与「状态变更只改本节」的防漂移规则；`11_AGENT_STATE.md` 顶部同步加了一条 TodoList 权威提醒。**纯文档改动，无需 ECS**；`check-progress-docs.sh` 待跑。

### 2026-11-02 主 Agent 交接文档已建立（当前阶段）

用户将于 2026-11-03 切换主 Agent。已建立 `docs/agent/26_WEEKLY_HANDOFF_2026-11-02.md` 作为交接权威文档，并写入 AGENTS.md 必读列表。**当前基线**：HEAD `f22326c`；全量 `3299 passed, 34 skipped`；`check-progress-docs.sh` 通过。**未完结项**：P2-14 worker 未重启、ECS SaaS 未部署、P0-5 全量重跑待用户布置、P2-15 生产默认开启待决策。**交接期间规则**：所有新任务无论准备或完成，都必须记录到 `26_WEEKLY_HANDOFF_2026-11-02.md` §7 任务记录表。

### 2026-11-01 P2-14/P2-15 推进（未 commit）

**P2-15 前端曲线已完成**：`vol-regime.js` 新增 `seriesModel()` / `seriesChartOption()`；`job.html` / `lab_result.html` 有 `volatility.series` 时画 EWMA/GARCH 年化波动曲线 + 低/高阈值 markLine，无序列降级阈值标尺；真实浏览器渲染冒烟通过（canvas 正常、零 pageerror）。**P2-14 产物侧首版已实现**：`lab_result` 新增同族变体列选择（主组优先，最多 4 组，MACD 三元组完整）；`_fetch_factor_panels` / `build_lab_symbol_detail` 新增 `include_param_variants` 开关，默认关；`worker/runner.py` 只对截断序前 `TOP-N=20` 注入变体，超预算先砍变体再砍个股，manifest 记录 `param_variants_included` / `param_variants_truncated`。**测试**：`test_param_variants.py` 4 例 + `test_saas_symbol_ux.py` 2 例；**全量 `uv run pytest -q -p no:randomly` → 3299 passed, 34 skipped**。**2026-11-01 收尾实测（未 commit）**：修复变体列重复与 `macd_cn_*` 误入后，小样本 3 只交易股 baseline 294,684 → variants 509,809 bytes（ratio 1.73，约 +71.7KB/股）；真实浏览器参数切换 12→3 列通过；P2-15 风险报告 4000 点序列 9,244→19,405 bytes（ratio 2.10）。**未做**：MA/BOLL 入库核对、小样本体积实测、真实浏览器参数切换验收、全量预算批准。详见两个 `CR-2026-11-01_*`。

### 2026-11-01 P1-10 完成 + P2-14/P2-15 推进（未 commit）

**P1-10**：全零波动率误判 high 已修复；`thresholds_annual` 绝对轴真实浏览器验证通过（阈值/分段/刻度/mark 全断言，零 pageerror）。**P2-15**：后端可选波动率时序数据已实现，默认关；`include_volatility_series` 开启后按 `volatility_series_max_points`（默认 500）抽稀 EWMA/GARCH 年化序列，末值必含；`build_lab_risk_view` 透出 `volatility.series`。**P2-14**：已立 CR 定义 TOP-N 与截断序叠加语义（先截断个股、后插变体、超预算先砍变体、manifest 计数），产物侧实现待批准。**测试**：risk/vol_regime/gui_risk_report 92 passed；**全量 `uv run pytest -q -p no:randomly` → 3287 passed, 34 skipped**。详见 `change_requests/CR-2026-11-01_param_grid_wake_semantics.md` 与 `CR-2026-11-01_volatility_timeseries.md`。

### 2026-11-01 P1-10 FRM 波动率 regime 修复（进行中，未 commit）

**分组核查结论**：低/中/高计数近似各 1/3 是**分位规则写死的预期行为**，不是数据错误。**发现真 bug**：job 82 全空仓/零收益导致波动率序列全零，旧逻辑把 `σ >= q_high(=0)` 全部判成 `high`，且 `thresholds_annual` 输出 0。**修复**：`risk/volatility.py::volatility_regime` 在分位切点非正时抛 `ValueError`；`risk/report.py` 捕获后把 regime 降级为 error 节（counts 空、latest None），不再误判 high。**测试**：TDD RED→GREEN，新增全零波动率/全零收益两例；`test_risk_volatility + test_risk_report + test_vol_regime` 62 passed；**全量 `uv run pytest -q -p no:randomly` → 3284 passed, 34 skipped**。**未做**：`thresholds_annual` 绝对轴真实浏览器验证需新产物；旧 job 73/75/76/77/79/80 无 `thresholds_annual`（旧版报告），其计数均匀为分位规则预期。

### 2026-11-01 P1-9 文案精简化收尾首段完成（进行中，未 commit）

**字号基线已同步**：`12_UI_STYLE_GUIDE.md` 更新为实际生效值（正文 19 / H1 32 / 表格 16 / 辅助 15.5 / `.opt` 下限 14）。**首段静态灰字清理**：`symbols.html` 排序说明移入 H1 悬停；`new.html` 删除“没思路？”灰字标签、因子申请链接去掉 `.opt` 灰壳；`job.html` 策略简介行改正常墨色 15.5px；`strategy.html` “重新编译后需保存”移入按钮 `data-tip`。**新增测试**：`tests/test_saas_copy_declutter.py`（TDD RED→GREEN）；相关 89 passed。**未做**：状态/空态类灰字与其余页面收尾；**全量 `uv run pytest -q -p no:randomly` → 3276 passed, 34 skipped**；首段已提交 `7360444`。**第二段（2026-11-01，未 commit）**：new 因子弹窗/流水线失败提示、job 标签详情/向导条件/策略信息动态内容灰字壳已清理；相关 25 passed，**第二段全量 `uv run pytest -q -p no:randomly` → 3278 passed, 34 skipped**。**第三段（2026-11-01，未 commit）**：feedback/factor_request 登录提示、help 免责声明灰字改正常文本；相关 36 passed，**第三段全量 `uv run pytest -q -p no:randomly` → 3280 passed, 34 skipped**。**第四段（2026-11-01，未 commit）**：login 四项 muted 说明改正常文本，`.chart-empty` 白天/夜间均改 `var(--ink)`；相关 46 + 168 passed，**第四段全量 `uv run pytest -q -p no:randomly` → 3282 passed, 34 skipped**。P1-9 备注性灰字清理完成，剩余 `.muted` 仅用于加载/空态状态与次要数据标签。

### 2026-11-01 P0-8 结果端点 IDOR 普查 + 路由合同完成（未改权限代码/未 commit）

**结论**：12 条 `job_id` GET 路由全部清点，结果 GET 均走 `_require_completed_result`，`/api/jobs/<id>` 自查归属；现有 access_hardening 权限矩阵通过。**新增防回归**：`tests/test_saas_job_endpoint_audit.py` 冻结 GET 路由集合（TDD RED→GREEN：漏 `gen-status` 红灯后补全）。**测试**：`test_saas_job_endpoint_audit.py + test_saas_access_hardening.py` 69 passed；**全量 `uv run pytest -q -p no:randomly` → 3271 passed, 34 skipped**。详见 `10_REVIEW_REPORT.md` P0-8 节。

### 2026-11-01 P0-7 回测详情隐私隔离回归完成（只读，未改代码/未 commit）

**结论**：未复现 76 号私人回测被游客直开。**生产只读实证**：`/api/results/76/summary` 与 `/symbols` 匿名均 401；唯一游客 job 82 匿名 summary 401；`share_links=0`、`guest_jobs=1`。**测试**：`test_saas_access_hardening.py + test_gui_saas_pages.py` 162 passed；`test_saas_result_contract.py + test_saas_access_hardening.py + test_gui_saas.py` 163 passed。**未做**：不在生产创建临时分享链接；分享创建/撤销/异 job/过期/写保护已有自动化回归。详见 `10_REVIEW_REPORT.md` P0-7 节。

### 2026-11-01 P0-6 统计口径全局生效复核完成（只读，未改代码/未 commit）

**结论**：新口径已全局生效，旧结果被系统内按未验证隔离。**证据**：`results` 两个生产写入路径（`result/meta` 与旧单包 `result`）均在 SaaS 接收层注入 `build_result_contract`；`resolve_result_contract` 无时间参数，只认显式合同/例外表；batch 总收益口径为 `Σfinal_equity / Σinitial_cash − 1`，shared 用组合净值 `total_return`。**生产库只读实证**：`results` 7 行中仅 job 82 带 `2026-10-25.1 / verified`，6 行历史无合同按未验证；`showcase` 0 行，公网经典列表为空。**测试**：`test_saas_result_contract.py + test_saas_access_hardening.py + test_gui_saas.py` 163 passed；`full_market_report/result_contract/strategy_performance` 91 passed。**未做**：不重跑 73/75/76/77/79/80，不加用户可见旧口径标签（符合 UI 精简决策）。详细报告见 `10_REVIEW_REPORT.md` P0-6 节。

### 2026-11-01 QRE-SAAS-SHOWCASE-REPOPULATE 第一阶段完成，未跑全量/未挂 showcase/未 commit/push

经典策略页重新填充已从“直接重跑”改为“先可复现验证”。**已落地**：`strategies/classic/` 三个策略（EMA5/200 金叉死叉、MACD(12,26,9) 金叉死叉、MACD 反向择时）+ `tests/test_classic_strategies.py` 7 例（YAML 解析/信号字段声明/因子注册表命中/T+1 开盘成交/持仓 0=不限）。**因子口径**：EMA 用 `factors.stock_daily_overlap_typical_price.ema_5/ema_200`（库内 ema_200 仅 typical_price，避免混用）；MACD 用 `factors.stock_daily_momentum_close.macd_12_26_9/macds_12_26_9`。**小样本真实库验证**（5 只股票 × 2024-01-02~2026-10-21）：EMA 2/5 交易、13 笔、平均收益 0.133679、平均超额 0.007338、失败单 24；MACD 金叉 3/5、53 笔、0.157509、0.031169、失败单 68；MACD 反向 3/5、52 笔、-0.033002、-0.159342、失败单 70。失败单抽样为高价股 `insufficient_cash`（100 手门槛 > 10 万初始资金），非引擎阻塞。证据 `.tmp/classic-small/{ema,macd-golden,macd-reverse}`。**提交前验证（2026-11-01）**：`tests/test_classic_strategies.py` 7 passed；**全量 `uv run pytest -q -p no:randomly` → 3267 passed, 34 skipped**；`scripts/check-progress-docs.sh` 通过。**阻塞项已解除（2026-11-01）**：`scripts/showcase_roller.py` 删除 `JOB_RUN_MAP={58,66,74}` 硬编码，改由 ECS `/api/worker/showcase/jobs` 下发 `summary.run_id`（`app.py` 新增 `r.summary ->> 'run_id' AS run_id`）定位本地基线 run；缺 `run_id` 或 `experiment.name` 不匹配直接报错。测试：`tests/test_showcase_roller.py::TestResolveRunDir` 3 例 + `tests/test_gui_saas.py` `run_id` 透出回归；**全量 `uv run pytest -q -p no:randomly` → 3270 passed, 34 skipped**。**ECS（R-DEPLOY-001）**：已部署 `src/quant_research_engine/gui/saas/app.py`，新 MainPID 599773，回滚副本 `deploy@47.119.127.40:/tmp/qre-deploy-20261101T135839Z.bak`；`api/saas/factors` 与 `/saas/new` 均 200。**已提交并 push**：`d7d2640 refactor(saas): 经典策略日更滚动器改由 run_id 解析基线，移除硬编码 job 映射`。**未做**：全量全期重跑、写 ECS DB、挂 showcase、后台增删与日更回归、commit/push。下一步：用户批准全量预算后，先 1 策略全市场近两年做效率基准，再决定 2010 起全期。

### 2026-10-29 QRE-UNIVERSE-NEEQ-LEGACY 已提交 e6785e9 并重启 worker

`stock_daily` 源数据只读纪律下，用**宇宙侧设闸**防止北交所三板残留代码再次污染全期回测。**实现**：新增 `src/quant_research_engine/data/universe_rules.py`（`BJ_MARKET_OPEN=2021-11-15` / `NEEQ_LEGACY_PREFIX="920"` / `is_neeq_legacy_code` / `filter_untrusted_symbols`）；按**实际加载起点**（`load_start - warmup_days`）判断，早于北交所开市日则剔除 `920%.BJ`，否则原样保留。已接 6 个文件 7 处调用点：`orchestration/research_run.py`（显式 `codes` 不过滤，自动宇宙过滤 `load_start=request.start`）、`orchestration/incremental.py`（`warmup_days=request.warmup_days*2`）、`data/assembler.py`（`ts_codes is None` 全市场并集）、`gui/engine.py`（`_sample_random_universe` + `_run_via_module` batch 分支）、`apps/cli.py`（batch 全市场池）、`game/data.py`（游戏候选池）。**关键教训**：第一版漏接 `apps/cli.py` 与 `gui/engine.py::_run_via_module` 的 batch 分支——它们才是 worker 真正跑全市场的路径；因此 `tests/test_universe_rules.py` 除穷举场景外增加**反向静态锁**：新增未接规则的全市场解析点会红灯；已用临时探针文件验证敏感度（红灯→删除探针→恢复绿），探针已删除。**测试**：`tests/test_universe_rules.py` 13 例；`tests/test_data_assembler.py` 新增 3 例；`tests/test_gui_workbench.py` 仅补桩签名 `start=None`（接口变化导致 TypeError，未改断言）；universe/assembler/workbench/lab_result/research_run/incremental 相关 **148 passed**。**真实库验证**：`2010-01-04~2026-10-21` 5852→5498、剔除 354 只且全部为 920 段；`2022-01-04~2026-10-21` 5768→5768、剔除 0 只。**文档**：`20_DATA_DICTIONARY_DAILY_MINUTE.md` §2.2、`06_DECISION_LOG.md` QRE-UNIVERSE-NEEQ-LEGACY、`14_LAUNCH_ROADMAP.md` §11.8（P0-4 沉到完成表，P0-5 升为当前第一项）已同步。**提交前验证（2026-11-01）**：`scripts/check-progress-docs.sh` 通过；`scripts/git-finalize-check.sh` 通过；**全量 `uv run pytest -q -p no:randomly` → 3260 passed, 34 skipped**（无 failed/error）。**提交**：`e6785e9 feat(data): 宇宙侧设闸排除北交所三板残留代码（QRE-UNIVERSE-NEEQ-LEGACY）` 已 push；`qre-saas-worker.service` 已重启（MainPID 8124）。**P0-4 只改 worker/引擎侧，不需要 ECS SaaS 部署。** 注：`deploy/saas/public-beta-audit/seed.json` 为既有未跟踪文件，不属于 P0-4 提交范围。

### 2026-10-28 HELP-SIDEBAR-GLASS-PILL-V2 竞稿已部署，等待用户在 V1/V2 间择优，未 commit/push

V1 上线后用户反馈「不满意」（未给具体点），本稿为重做竞稿。**同一份 CR 内追加「V2 竞稿（step-5，2026-10-28）」一节，文件与选择器全部不变**（`static/help-nav.js` / `lab-theme.css` / `night-mode.css` / `help.html` 的 `.help-pill` 与 `aria-current="true"`），两版可在生产直接对调；`help.html` 本轮未改（V1 的胶囊元素与脚本引入原样够用）。**玻璃**：V1 是一层实底 `rgba(103,80,164,.12)` + 纯色 1px 边框 + 顶/底两条 inset 白线；V2 改成五层叠成——半透明紫底 `.13` + 顶部受光渐变（白 52%→透明 48%）+ `::before` 配 `mask-composite:exclude` 的 **1px 渐变描边环**（顶 100% 白→两侧 32% 紫→底 16% 紫，四圈一圈细高光）+ 顶部 1px 高光与底部 1px 压深（玻璃厚度）+ 贴地接触影与环境投影；`backdrop-filter:blur(7px) saturate(1.35)`；`@supports not` 降级仍为不透明 `--tint`。**位移**：V1 是 5 段 WAAPI 关键帧；V2 改为 **rAF 弹簧数值积分**（半隐式欧拉，子步 1/240s），角速度恒定 12.25 rad/s、**阻尼比随距离在 0.62→0.80 自适应**，绝对过冲稳定 3~6px；连点中断从当前速度续滑。**拉伸/回弹**：V1 按**位移量**算 `scaleY`（`1+clamp(|dy|/h*.09,0,.18)`）且恒定 `scaleY` + `top/bottom center` 切换——**≤760px 双列 grid 里横向移动却仍做纵向拉伸，方向与形变相反**；V2 由**速度在移动方向上的投影**导出（`|投影|/1500` 归一，上限 12%），朝目标飞是拉伸、过冲回冲时投影转负自动翻成压扁，并按主轴做**体积补偿**（垂直轴反向收窄 34%），`transform-origin` 固定 `center`；到位另有一条**闭式阻尼振荡** `amp·sin(ω_d t)·e^{-ζωt}` 补压扁，相位锁在积分器**实测穿过目标那一帧**，幅度按距离给（有下限），短距移动也有清晰回弹。**辅助视觉**：当前项 `--lav-deep`/600；hover 只作用于非当前项且不画描边（V1 悬停当前项会再描一个边框与胶囊高光抢戏）；`:focus-visible` 改 `--lav-deep`；首次出场用闭式阶跃响应从 0.82 弹到 1。**顺带修复**：① 滚动监听改 rAF 节流；② `#hash` 打开先锁 1.5s；③ 点击锁定释放时若被点节仍在可视区则保持它（否则滚到页面最底部高亮会跳回上一节）。**测试**：`tests/test_saas_help_nav.py` 仍 7 例、覆盖扩充（五层玻璃 token、mask 合成、`moveParams`/`springStep`/`oscillate`/`stepResponse`/`impactScale`/`deformScale`/`axisFor`/`scaleFor`/`crossedTarget`）；相关 127 passed；全量 2988 passed, 24 skipped。**生产（R-DEPLOY-001）**：MainPID 522582，回滚副本 `/tmp/qre-deploy-20261028T050502Z.bak`；无头 Chromium 按 25ms 采样 `getComputedStyle().transform`：139px 位移峰值 `scaleY 1.060`（`scaleX` 0.980）→ 过冲 5.6px → 压扁 `scaleY 0.961`（`scaleX` 1.013）→ 回冲 1.010 → 725ms 整定归 1；278px 远跳峰值 1.097、压扁 0.953；375 横向跨列峰值 `scaleX 1.066`（`scaleY` 0.978）、压扁 `scaleX 0.966`；夜间五层 token 全生效、文字 `rgb(200,172,214)`/600；375 无横向滚动、跨列对齐 148 vs 147.5；reduced-motion `anims=0`/`sy=1`；焦点环 `solid 2px rgb(74,58,120)`；`#hash` 与末项锁定均正确；零 pageerror/console error。截图与采样表 `.tmp/help-pill-v2/`，V1/V2 并排对比 `.tmp/help-pill-v2/ab/`。**未 commit/push**：等待用户择优；若选 V1，恢复 V1 三个静态文件并同步回退测试与 CR。

### 2026-10-28 DATA-INCIDENT 已恢复待人工复核，未 commit/push

**主 Agent 操作失误造成的数据事故，已完整恢复。** 清洗 26 只 920xxx.BJ 的上游坏 tick（79 行）时，UPDATE 漏掉 `low < 0.2*close` 守卫，条件退化为 `low < LEAST(open, close)`——这是「当天跌破开盘价与收盘价」的**正常行情**描述，全市场命中 13,292,037 行。污染：`stock_daily.low` 13,292,072 行 + `open` 38 行；`high/close/vol/amount` 未动。**无备份可用**（PITR off、无 tushare_data dump、ECS dump 是 SaaS 库）。**恢复**：Tushare `pro.daily(ts_code=...)` 按 symbol 全量重拉，5779/5779 成功 0 失败、16,907,061 行进影子表 `stock_daily_repair_20261028`（69 分钟）；先验证「重拉值与我备份的 79 行逐列一致」+「20 只 76,602 行上 high/close/vol/amount 与现有数据 100% 吻合」，再回写 open/low，影响 **13,292,072 行（与污染数精确相等）**；最后用正确作用域清洗 open 38 行 / low 79 行。**校验全绿**：清洗后 `open<0.2*close`/`low<0.2*close` 均 0；全市场 OHLC 不变量违反 0；未污染样本上 low 偏差 79（即已知坏 tick）、pre_close/change/pct_chg 偏差 225/1,580,772（0.014% 上游 revision）。**残留风险**：1329 万行原值不可恢复，现为 Tushare 当前值；按未污染样本的 revision 率估计最多数百行 `low` 为上游 revision 值而非库内原值。**纪律已写入 AGENTS.md「Data Mutation Discipline」四条**：①生产表 UPDATE 前必须跑同 WHERE 的 COUNT 并与已知量级对账，差一个数量级即中止；②数据修复一律先影子表 + 审计表 + 人工换名（参考 `quant_ts/rebuild_daily_raw.py`）；③备份范围必须覆盖改动范围；④分析到落地的条件逐字核对。影子表 `stock_daily_repair_20261028`（17,378,586 行）暂留作审计，用户确认后可 DROP。详见 `docs/agent/change_requests/CR-2026-10-28_data_incident_low_overwrite.md`。

### 2026-10-28 HELP-SIDEBAR-GLASS-PILL 已部署待人工验收，未 commit/push

DeepSeek 实施、Kimi 复核部署。`/saas/help` 侧边栏原**无当前项高亮、无任何 JS**，本轮全新实现。**实现**：`static/help-nav.js`（IIFE，导出 `window.QREHelpNav`：纯函数 `clamp/round/direction/stretchScale/transform3/transformFor/motionKeyframes` + `init()`，带 `typeof document` 守卫供 Node vm 断言）；`help.html` nav 内加单个 `<span class="help-pill" aria-hidden="true">` 并在 `{% block scripts %}` 引入；`lab-theme.css` 追加 `.help-jump{position:relative}` 与 `.help-pill` 玻璃/高光/`@supports not (backdrop-filter)` 降级/`prefers-reduced-motion` 规则；`night-mode.css` 末尾覆盖 4 个 token + 当前项文字色。**动画**：用 `Element.animate` 播 5 帧关键帧（外层 `easing:'linear'`，每帧自带 easing，避免二次平滑）：0%(起点 scaleY=1) → 46%(路程 55% 处 scaleY=stretch) → 72%(终点压扁) → 88%(终点过冲) → 100%(终点 1)；前段 `cubic-bezier(.22,1,.36,1)` 缓出、后段 `cubic-bezier(.34,1.56,.64,1)` 回弹；`stretchScale(dy,h)=1+clamp(|dy|/h*0.09,0,0.18)`（上限 18%，由位移距离驱动）；`transform-origin` 按上移/下移切 `bottom center`/`top center` 保证朝移动方向拉伸。**玻璃**：`rgba(103,80,164,.12)` + `1px rgba(103,80,164,.22)` + `backdrop-filter:blur(6px) saturate(1.15)`；**细高光**：`inset 0 1px 0 rgba(255,255,255,.78)` + `inset 0 -1px 0 rgba(255,255,255,.18)`。**功能**：`IntersectionObserver` 追踪七个 `.help-sec`（点击锚点立即移胶囊 + 平滑滚动；带 hash 打开正确定位；resize 重算不播动画）；`aria-current="true"` 写当前项；`:focus-visible` 焦点环。**降级**：`prefers-reduced-motion` 关闭全部动画（实测 `anims=0`、`transitionDuration=0s`）；`@supports not (backdrop-filter)` 用不透明 `--tint`；窄屏 ≤760px 双列 grid 下按 `offsetLeft/offsetTop` 定位（375 实测 `scrollWidth==innerWidth`、跨列定位正确）。**测试**：新增 `tests/test_saas_help_nav.py` 7 例（模板合同/无新增灰字/CSS 胶囊合同/布局锁定规则未动/夜间 token/JS 接线/Node vm 纯函数）；相关 127 passed；**全量 2988 passed + 24 skipped**。**生产（R-DEPLOY-001）**：MainPID 520962，回滚副本 `/tmp/qre-deploy-20261028T040519Z.bak`；Kimi 用无头 Chromium 独立复测（采样 computed transform，非内联样式）：点击跨 5 项时 `scaleY 1→1.18`（t=25~251ms 移动中持续拉伸）、到位先压扁至 0.90 再过冲 1.048 最后归 1.0，位移 0→231 平滑收敛；夜间 `rgba(155,132,216,.2)`/`rgba(200,172,214,.34)`/高光 `rgba(241,237,248,.26)`/文字 `rgb(200,172,214)`；375 无横向滚动；reduced-motion 零动画；全程零 pageerror/console error；截图 `.tmp/help-pill/`。**未 commit/push。** 建议提交 `feat(ui): 使用说明侧边栏玻璃胶囊当前项指示器`。详见 `docs/agent/change_requests/CR-2026-10-28_help_sidebar_glass_pill.md`。

### 2026-10-28 ANNUAL-FLOOR 已部署待人工验收，未 commit/push

job#66 的 920556 个股详情「持仓期年化收益 5051142288902.57%」已修。**根因**：该股 3 笔交易全在 2015-03~05，持仓暴露度仅 1.05%（约 24/2295 交易日），区间收益 945.61%；原公式 `(1+9.456117)^(252/24)−1` 属**外推**，指数把收益放大到失真。上一轮 a1516f0 只把分母从「equity 条目数」换成「实际持仓交易日」，对本例反而让指数更大。**修复**：`lab-ui.js` 新增 `ANNUAL_MIN_TRADING_DAYS = 252` + `holdingAnnualized(sRet, heldDays)` + `holdingAnnualNote(heldDays)` 单点实现（`sRet` 非有限 / `1+sRet<=0` / `heldDays<252` 一律 null，结果非有限也 null）；`symbol.html` 与 `job.html` 的 `exposureCards()` 改调 helper 并**删除模板内自带的 `Math.pow(1 + sRet, 252 / heldDays)` 公式**（收敛单点防漂移）；tooltip 补明年化下限。**测试**：`tests/test_lab_ui_holding_days.py::TestAnnualFloor` 覆盖 920556 复现数、251/252/253 边界、两年几何年化、null/NaN/Inf/-100%/-200%/0 天等非法输入、达到下限后的极大收益有限；源码合同要求两模板必须用 helper 且不得再自带公式；相关 7 passed；**全量 2975 passed + 24 skipped**。**生产（R-DEPLOY-001）**：MainPID 519969，回滚副本 `/tmp/qre-deploy-20261027T023846Z.bak`；920556.BJ 显示「—」且悬停为「持仓期不足一个完整年度（24 < 252 交易日），年化不成立」，爆表值消失；920932.BJ `350.70%`、920284.BJ `121.65%`、job#66 策略页（暴露度 80.91%）`-2.38%` —— 长持仓年化仍生效。**数据体检（未修，待用户决断）**：`stock_daily` 中 `low < 0.2×close` 的异常行全市场仅 **79 行 / 26 只**（占 5860 只的 0.44%），**26 只全是 `920xxx.BJ`**，年份集中 2015(51)/2016(19)/2017(8)/2020(1)——与「新三板-era 数据质量差」判断一致；920556.BJ 有 9 行（如 2015-03-16 low=0.01 / close=19.1）。只污染 `low`（个别 `open`），收盘价类信号不受影响，intrabar 止损与 ATR/波动率因子在那些日期失真。**未改任何数据、未跑回测。** 建议提交 `fix(saas): 持仓期年化加完整年度下限，修复 920556 爆表`。详见 `docs/agent/change_requests/CR-2026-10-28_annual_floor_and_neeQ_ticks.md`。

### 2026-10-28 B 路 LWC 试点阶段 0–2 已部署待人工验收，未 commit/push

TradingView 化 B 路（Spike 续篇）。**阶段 0 决断**：产品负责人提供品牌资产（`/home/van/logo/A股回测台-brand-assets/`），attribution 采用「保留 LWC 默认文本链接 + 自绘品牌水印」（`attributionLogo:false`），其余 UI 设计由 DeepSeek 子代理决断；LWC 5.2.1 vendored 进 `static/chart-core/vendor/`（禁 CDN，与 echarts.min.js 同级），Apache-2.0 LICENSE 随包分发，版本锁死 sha256 `e21cc5caa0226ef30bd8549c50b9ef926615f2a4ee6b4e486353477a55f598cf`，升级必须重跑 Spike 基准。**阶段 1**：`static/chart-core/kline-lwc.js` 的 `QRELwcAdapter` 纯函数适配层（不碰 DOM、不依赖 LWC 全局，Node 可断言）：OHLC 合同序 open/close/low/high → LWC open/high/low/close、日期升序去重（后写覆盖）、`null` → `{time}` 空点、成交量/overlay/histogram 逐点正红负绿、marker 红买绿卖（arrowUp/belowBar、arrowDown/aboveBar、size:2）、阈值线挂 pane 第一条 line、主题双套（红绿色相恒定 + 暗色紫系提亮，与 night-mode.js 映射一致）、高度公式与 replay.js 同源。**阶段 2**：`symbol.html` 新增 `renderKlineLwc()`、引擎开关 `localStorage['qre.kline.engine']`（默认 `echarts`，ECharts 路径逐字节保留作回滚）、DOM 图例 `#kline-legend`（LWC 无图例）、attribution 行 `#kline-attrib`（品牌水印 24px + TradingView 链接）；三处渲染调用点走 `renderKlineDispatch`；「指标设置」模态底部加引擎切换按钮；重播进入前 `lwcDispose()` 防同容器双 canvas；`document.addEventListener('qre:themechange')` 给 LWC 换肤。**API 三处实测校正（勿再凭记忆）**：standalone 构建无 `addCandlestickSeries/addLineSeries/addHistogramSeries`，必须 `chart.addSeries(LWC.CandlestickSeries, opts)`；`createChart` 用 `autoSize:true` + 容器显式高度（固定 width 会 375 溢出）；`qre:themechange` 是 non-bubbling CustomEvent，必须监听 `document`（window 收不到）；`createSeriesMarkers` 首参必须是 series。**阶段 3 未做**：重播仍走 ECharts。**测试**：新增 `tests/test_lwc_kline_adapter.py`（适配层纯函数 + 源码合同）；四个 Node harness 补 `localStorage`/`document.addEventListener`/`setChipState`；三处源码抽取正则放宽为 `klineResizeBound → load() 前`；`test_no_forbidden_deps` 改为禁 CDN/绝对 URL 资源并允许 attribution 外链；相关 132 passed；**全量 2972 passed + 24 skipped**（2 例存量 ConsoleOps 失败与本次无关）。**生产（R-DEPLOY-001）**：MainPID 518848，回滚副本 `/tmp/qre-deploy-20261028T015314Z.bak`；真实浏览器验证蜡烛红绿/成交量/MACD 副图（DIF/DEA + 正红负绿柱 + 0 轴阈值线）/买卖三角 marker/右侧标尺/图例 4 pill/顶部信息区全因子值/TradingView 链接 + 品牌水印（深色自动换白版）/图例隐藏恢复/主题换肤/切回 echarts 后 attribution 与图例正确隐藏/重播进出无双 canvas/375 `scrollWidth==innerWidth`，全程零 pageerror 与 console error；截图 `.tmp/replay-bench/shot-lwc-final-dark.png`。**未 commit/push、未跑回测、未改 job.html/lab/游戏。** 建议提交 `feat(chart): LWC K 线受控试点阶段 0-2（适配层 + 双引擎开关）`。详见 `docs/agent/change_requests/CR-2026-10-28_lwc_kline_pilot.md`。

### 2026-10-28 TV-INDICATOR-SETTINGS 已部署待人工验收，未 commit/push

TradingView 化第二阶段。**A 路增量 append 经实测论证不做**：真实生产文件受控基准（`.tmp/replay-bench/bench.py`，route 指向仓库真实 echarts/replay.js，4000 点/3 grid/6 series/200 帧）显示单帧 `setOption` 均值 2.03ms、p95 2.8ms，`windowDisplayData` 0.022ms/帧、`frameMetrics` 0.007ms/帧——Spike 记录的 40.7ms/帧是 `visibleWindow` 裁剪上线前的全量重绘口径，裁剪后总成本 ~2ms，相对 16.7ms 预算有 8× 余量；增量 append 收益 ≤2ms/帧却要改重播热路径，风险收益比不成立，结论写入长期文档防重复立项。**指标设置与面板管理**：工具栏新增 `kt-ind` 入口 → 模态面板（`role=dialog`/`aria-modal`）集中切换因子呈现方式（叠加K线/独立面板/隐藏）、副图上移/下移、单独收起、恢复默认；`factor-layout.js::plan()` 新增可选第三参 `paneOrder`（列出的键前置并去重，未列出的保持相对顺序置后，只动 panes），缺省/空/null/非数组行为逐字节不变；副图顺序持久化在单一 localStorage 键 `qre_pane_order`，非法输入一律降级空数组。`renderKline` 与 `mountKlineReplay` 都传 `paneOrder()`，静态图与重播同序。**边界**：只管理详情产物内已有因子（ECS 无行情库，任意指标取数需另立项）。**测试**：`plan()` 第三参 6 组断言 + DOM 源码合同 + Node harness 交互流（持久化/越界/未知键/hidePane/第三参透传），harness 补 `localStorage` 与 `setChipState`；相关 162 passed；**全量 2964 passed + 24 skipped**（2 例存量 ConsoleOps 失败与本次无关）。**生产（R-DEPLOY-001）**：部署 `symbol.html` + `factor-layout.js`，新 MainPID 512078，回滚副本 `/tmp/qre-deploy-20261027T175206Z.bak`；真实浏览器验证面板开合、MACD 切换隐藏后面板节显示空态、恢复默认后 K 线重建、Esc 关闭，全程零 pageerror/console error；job58/920832、job58/301308、job66/300308 回归 200 正常。**过程教训**：机械移动函数区块时误删 `renderFactorChips` 的 `const slot = $('#kline-chips');`，`ReferenceError` 被 `load()` catch 吞成「加载失败」——VM 单测全绿但生产炸（harness 从不跑 `renderFactorChips`），已用真实页面逐段复现定位；今后对模板的机械移动必须额外跑一次真实页面渲染。**未 commit/push、未跑回测、未改 lab/游戏。** 建议提交 `feat(chart): 指标设置与面板管理`。详见 `docs/agent/change_requests/CR-2026-10-28_indicator_settings_panel_management.md`。

### 2026-10-28 QRE-SAAS-SYMBOL-REFRESH-HTMLCOLLECTION 已部署待人工验收，未 commit/push

job#78 个股详情「加载失败」第二根因已修复。**根因**：`symbol.html::showSymbolDetailRefresh()` 用 `(host.children || []).some(...)` 去重，而真实 DOM 的 `Element.children` 是 `HTMLCollection`（无 Array 的 `some`/`find`），浏览器必抛 `TypeError`，被 `load()` 的 catch 吞掉 → 整页「加载失败，请稍后重试」。**触发条件**：`factor_basis !== 'qfq_anchor_v1' && !readonly`，即「私人 job + 2026-10-27 前写入的旧产物」；经典策略 58/66/74 是 showcase 只读，入口被跳过，所以上一轮只验证只读页面全部通过仍未暴露。**测试盲区（已修）**：`tests/test_gui_saas_pages.py::_SYMBOL_JS_HARNESS` 用普通数组冒充 `element.children`（数组有 `some`），把线上必抛的写法测成绿灯；现改为 `htmlCollectionView()` 的 HTMLCollection 形态（`length`+索引+`item`，无数组方法），并新增 `childById()` 与 `calls.failure === 0` 断言。**修复**：`Array.prototype.some.call(host.children || [], fn)`。**测试**：harness 改完先 RED（复现线上：刷新入口不出现），源码修复后 GREEN；`test_gui_saas_pages.py` 94 passed；**全量 2960 passed + 24 skipped**（2 例存量 ConsoleOps 失败已在 pristine HEAD 复现，与本次无关）。**生产（R-DEPLOY-001）**：部署 `symbol.html`，新 MainPID 510277，回滚副本 `/tmp/qre-deploy-20261027T165032Z.bak`；真实 DOM 断言 `children` 为 `[object HTMLCollection]`、`children.some === undefined`，调用函数不再抛错且幂等（count=1）；用**真实 job#78 产物**（缺 `factor_basis`、`readonly=false`）灌进 `apiFetch` 端到端跑 `load()` → `showSymbolLoadFailure` 0 次、K 线 canvas 渲染、`sym-note` 正常、无「加载失败」文案；job58/920832、job58/301308、job66/300308 回归 200 正常。**未 commit/push、未重写历史产物、未跑回测。** 建议提交 `fix(saas): 修正刷新入口 HTMLCollection 误用导致的个股详情加载失败`。详见 `docs/agent/change_requests/CR-2026-10-28_symbol_detail_refresh_htmlcollection.md`。

### 2026-10-28 QRE-SAAS-SYMBOL-JSON-FINITE 已部署待人工验收，未 commit/push

线上「打开个股回测详情显示加载失败，请稍后重试」已定位并修复。**根因**：`job_58/_symbol_details/301308.SZ.json.gz` 等历史产物因子序列含裸 `NaN`（MACD/EMA warm-up 段在 PG 存的是 `double precision NaN` 而非 NULL）；SaaS 读取出口 `_jsonable` 不过滤非有限浮点，Flask `json.dumps` 默认 `allow_nan=True` 把 NaN 原样写进响应体——非法 JSON，浏览器 `resp.json()` 抛 `SyntaxError`，`symbol.html` 走 catch 显示加载失败。同类问题 2026-10-12 只在 worker 写产物侧修过（`_json_sanitize`），读取出口与历史产物不在保护范围，故复发；job58 抽样 40 只中 8 只失败（全部 301xxx.SZ / 001309.SZ，上市晚、warm-up NaN 占比高）。**修复**：`lab_result.json_safe()` 成为唯一实现（datetime/date→ISO 串、NaN/±Inf→None、dict/list 递归），lab 详情路由、SaaS `_jsonable`（全量 JSON 出口）、worker `_json_sanitize` 三处共用，杜绝「写时干净、读时带毒」；`_fetch_factor_panels` 两处因子查询加 `math.isfinite` 过滤，DB NaN 按缺口处理，新产物自身干净。**测试**：新增 `tests/test_json_finite_contract.py` + SaaS/lab 两处回归，TDD 先 RED 3 例后 GREEN；相关 152 passed；**全量 2960 passed + 24 skipped**（另 2 例 `test_saas_public_beta_ops.py::TestConsoleOps` 为存量失败，已在 pristine HEAD worktree 复现，与本次无关，window=today 口径）。**生产（R-DEPLOY-001）**：`deploy/saas/deploy-ecs.sh app.py lab_result.py`，新 MainPID 508963，回滚副本 `/tmp/qre-deploy-20261027T163118Z.bak`；原始 API `NaN` token 归零；无头 Chromium 打开 job58 的 301308/001309/301018/920832.BJ 全部 200、K 线 canvas 正常、console 干净；job58 + job66 各 80 只严格 JSON 扫描 bad=0。**未 commit/push、未重写历史产物、未跑回测、未改前端交互。** 建议提交 `fix(saas): JSON 出口非有限浮点硬化，修复个股详情加载失败`。详见 `docs/agent/change_requests/CR-2026-10-28_symbol_detail_json_finite.md`。

### 2026-10-27 QRE-FACTOR-ZH-COVERAGE 已部署待人工验收，未 commit/push

剩余 341 列中文显示名维护完成，**341/341 全部维护、未维护 0 列**，中文名覆盖 **554 → 895/895（100%）**，`deploy/saas/metadata.json` 902/902 项带 zh。**命名依据（无一条凭感觉翻译）**：alpha191 191 条逐条对照 `indicators_tushare/alpha191/formulas.py` docstring（GTJA191 编号口径 + DolphinDB 实现口径与 errata 注释）；alpha101 31 条逐条对照官方 486 文档表达式表（`change_requests/factor_specs_p4p5p7.md` §三）；quality 87 / growth 16 逐条对照 `panel_factors/quality.py::compute_all`、`panel_factors/growth.py` results 与 `change_requests/factor_specs_p1p3.md` §三/§四；`_pit_financial_panel` 14 列按 `panel_factors/pit_panel.py` FAMILIES（inc=利润表/bs=资产负债表/cf=现金流量表/fi=财务指标，流量列 `_ttm` 后缀）+ Tushare 标准字段语义；`cdl_doji_10_0_1` = `factors/candle_factors.py` 的 ta.cdl_doji 十字星；`etp5_rank` 与既有 `etp5` 同源。**实现**：`scripts/gen_factor_registry.py` 新增 `ALPHA191_ZH`(191)/`ALPHA101_ZH`(31)/`FINANCIAL_ZH`(119) 与 `_coverage_zh(table, column)`，在 `build_registry()` 的 `if manual.get("zh")` 后以 `elif not entry["zh"]` 挂载——只补空不改名；FAMILY_RULES/MANUAL_ENTRIES/别名/common/core/display 逻辑零改动。`_rank` 列统一「·排名」后缀，未新增别名。**三处口径注记**：`gpm_q` 实现与 `gpm_ttm` 同为 TTM 口径 → 「毛利率(TTM口径)」；`ar_ap_to_revenue` 含 contract_liab 兜底并扣预付款项 → 「预收预付净额/营业收入(TTM)」；`npm_tsh` 按官方语义（非笔误文本）→ 「归母净利润/平均总股本」。**零漂移**：重新生成前后逐字段比对，除 zh 外 0 差异；341 条 null→中文名、0 条覆盖既有条目；与生产旧版（554 zh）比对同样只有 341 处 zh 差异，display 合同未回归。**测试**：注册表/呈现/相关 10 文件 321 passed；**全量 2890 passed + 6 skipped**（与基线一致）；两处测试随覆盖状态更新但契约更严（`test_no_fabricated_zh` 改为「不得空串/不得英文列名冒充 + 覆盖须 100%」；`test_build_factor_groups_zh_falls_back_to_none_for_unregistered` 改用未注册列 `alpha999_unregistered` 验回退）。**真实浏览器（本地 staging 8099 + 生产 SSH 隧道 9090 各一遍）**：902/902 带 zh 且无英文列名冒充；`/saas/new` → 自选因子交易 → 因子弹窗三栏逐级进「Alpha191 量价因子」因子列 30 条全中文名；中文搜索命中（毛利率 13 / 十字星 1 / 五年盈利价格比 2 / 产权比率年度变化 2）；英文列名搜索仍可用；空态正常；零 JS error；证据 `.tmp/factor-zh-coverage/`。**ECS（R-DEPLOY-001）**：核对生产两文件 SHA256 与上一轮基线一致并拉回本地逐字段比对 → 备份 `/tmp/qre-factor-zh-pre-20261027/`（configs/factor_registry.json + deploy/saas/metadata.json）→ scp 两文件并改回 deploy 属主 → **仅重启 qre-saas（新 MainPID 491196）**，`qre-worker` inactive 未触碰 → 两文件生产 SHA256 与本地逐一相等；generator 为开发工具不同步生产。应用层验证（ECS 上 `curl -H "Host: www.aguhuice.com" http://127.0.0.1:8090/...`）：`/api/saas/factors` 902/902 带 zh，`/saas/new`、`/saas/`、`/saas/help`、`/saas/login` 均 200。**未 commit/push、未跑真实回测、未碰游戏与 8092；不通过恢复 `/tmp/qre-factor-zh-pre-20261027/` 两文件重启 qre-saas。** 建议提交 `feat(factors): 维护剩余 341 列中文显示名`。

### 2026-10-27 QRE-DATA-CLEANUP-EXECUTION DONE，未 commit/push

用户批准后删除 `akshare_data`、`aguhuice_test`、`quant_hub`、`aguhuice_local` 和指定旧回测/实验产物；`qre-outputs` 27G→536M，磁盘可用 386G→418G。留档 `/home/van/quant-workspace/backups/local-cleanup-20261027/`：aguhuice_local 全量 dump、akshare 结构+行数（本体不可恢复）、旧文件 manifest。`refresh` 活配置、`saas_uploads`、`market_risk`、`video_packages` 及两个待验收 staging 库保留。8080/8092 HTTP 200；8081 staging 下次使用前必须重建/替换 aguhuice_local。新增 20261019/20/21 三份分钟 CSV 只读检查通过，审计和分钟表仍至 10-16、三日 pending；timer enabled/active，2026-10-27 17:20 CST 自动入库、校验、删 CSV。本轮未手动入库、未清洗、未压缩。M10.4 依赖已批准且 `.venv-ml` 已有 scikit-learn 1.9.0 / pandas 3.0.5 / numpy 2.5.1，未重复安装。

### 2026-10-27 QRE-DATA-CLEANUP-AUDIT 历史只读盘点（当时未清理任何文件/表/库）

**任务书两项前提与事实不符（已如实记录）**：`/home/van/mindata` **已空**（0 文件/24KB，只剩 `mindata/` 与 `mindata/2026/` 两个空目录 inode）；任务书提到的 `qre_saas`/`dbg` **均不存在**。**三项高风险（待用户决定，均未动手）**：①`public.stock_daily_qfq_legacy` **已不存在**（全 schema 搜 `%legacy%`/`%qfq%`=0 条），本地无 `tushare_data` dump ⇒ 方案A（qfq→原始价+adj_factor）**回滚能力永久失去且不可恢复**；②**分钟线压缩缺口 140GB**——922 chunk 中 708 已压缩仅 396MB、214 未压缩 140GB（压缩比 350:1），其中 **213 个早于 T-7 未压缩**（2022-09-01→2026-10-08），违反 20 §3.4；未压缩 chunk 内部 ID 高于已压缩集合，说明是 10-11 那次压缩后新建、再未压；重跑 `compress_minute_chunks.sh` 预计回收 ~139GB；③**分钟线落后日线 10 天**（分钟 2026-10-16 vs 日线 2026-10-26），定时器每天空转。**「已入库」≠「可安全删除」实证**：日志只记录 5 个 CSV 走过先校验后删除；`import_minute_csv.py` 无删除代码 ⇒ 4308 个历史 CSV 属脚本外删除（`mindata/` mtime 23:19 晚于审计最后写入 20:10，顺序对但无轨迹）；数据侧完整（审计 4318 条全 `rows_csv==rows_db`、双向差集 0、抽查 8 日期含磁盘打满重试的 2022-08-22/25/29 → 8/8 MATCH），**但源 CSV 不可恢复**。**可删候选（待确认）**：`aguhuice_test`(7.5MB,0 表)、`quant_hub`(10MB,0 public 表)、`aguhuice_local`(8.9MB,3 users/15 jobs)、`qre-outputs/refresh/incremental` 17G、`gui-console/runs` 5.4G、`backtests` 4.3G、`gui-run` 442M 及约 20 个 7 月 `*_check` 目录。**勿动**：`refresh/registry.json`/`state.json`/`delta/`（活配置）、`saas_uploads`、`market_risk`、`video_packages`、`.tmp/ms-playwright`+`.tmp/browser-venv`、两个上一任务 staging 库。**高风险单项**：`akshare_data` 5.8GB（4 月 tick、无消费者）。**备份缺口**：本地无 `tushare_data` 逻辑备份。**文档修正**：20 §3.6 日志名 `minute_daily_ingest.log` → 实际 `minute_import.log`；20 新增 §7 盘点与 7 项待确认清单、§6 新增 3 条硬规则。**未 commit/push、未跑真实回测、未碰生产/WSL 数据与游戏。** 建议提交 `docs(data): 盘点遗留数据并修正数据字典（qfq_legacy 已失、分钟线压缩缺口）`。

### 2026-10-27 QRE-ECS-SSH-HARDENING 已生效待人工验收，未 commit/push


root SSH 直连已禁，deploy+sudo 为唯一运维入口。**审计先行且抓出锁死风险**：`deploy` 密码锁定（`L`）且 sudoers 仅放通 `systemctl`/`docker` ⇒ `sudo -n` 改动前不可用；直接禁 root 会失去文件安装、PG 备份恢复、证书、防火墙能力。先补 `/etc/sudoers.d/90-qre-deploy`（`deploy ALL=(ALL:ALL) NOPASSWD: ALL`，0440，`visudo -c` 全绿）并修 `sudoers.d/deploy` 0644→0440，之后才动 sshd。deploy 五项实证（改 SSH 前）：密钥登录 uid=1000、`sudo -n`→uid=0、业务文件可读、`/tmp→sudo install→sudo rm` 链干跑成功、deploy 隧道 9091 应用层 200 且 factors 902/902 带 zh。**sshd**：新增 `/etc/ssh/sshd_config.d/99-qre-hardening.conf`（`PermitRootLogin no`/`PasswordAuthentication no`/`KbdInteractiveAuthentication no`/`PubkeyAuthentication yes`/`AllowTcpForwarding yes`，TCP 转发显式保留供 9090 隧道）。**机制记录（防误判）**：sshd 同关键字取先出现者、drop-in 按字典序展开，`99-aguhuice-hardening.conf` 排在前，其 `PermitRootLogin prohibit-password` 会遮蔽新文件的 `no`（实测证明），故该行改 `no`（另两行未动）。`sshd -t` 通过 → `systemctl reload ssh`（不断会话）。**验证**：root 新连接 `Permission denied (publickey)`；既有 root 隧道 reload 后仍 200；deploy 新连接/`sudo -n`/qre-saas active/qre-worker inactive/nginx/ssh 全过；deploy 隧道 9092 与 `admin-tunnel.sh`(deploy@) 起的 9090 均 `/saas/new` 200、`/saas/console` 200；`sudo -n fail2ban-client status sshd` 正常；陈旧 root 隧道已停，现网无 root 会话。**脚本**：新增 `deploy/saas/deploy-ecs.sh`（deploy+sudo 唯一部署入口，`--dry-run`，自带 /tmp 回滚副本，只重启 qre-saas），已用与生产 SHA256 相同的 metadata.json **真实端到端跑通**（MainPID 493988、api 200、生产字节未变），并修掉两个真 bug（scp 远程嵌套目录、内联 `bash -c` 二次转义）；`admin-tunnel.sh`/`pull-ecs-backup.sh` 默认改 `deploy@`；`sync_saas_metadata.py` 注释同步。**测试**：无 `src/` 改动、无测试引用这三脚本；`bash -n` 全过；**全量 2890 passed + 6 skipped**（零回归）。**备份/回滚/救援**：`/tmp/qre-ssh-hardening-pre-20261027/`；回滚两步（删 99-qre-hardening.conf + 改回 prohibit-password → reload ssh；删 90-qre-deploy）均不断业务；云控制台 VNC 救援见 `16_ECS_DEPLOYMENT.md` §6。**未 commit/push、未跑真实回测、未碰 WSL 数据库/worker/因子/UI/游戏。** 建议提交 `chore(ecs): 禁 root 直连并落地 deploy+sudo 部署纪律`。

### 2026-10-26 QRE-SAAS-NL-A1 DONE（DeepSeek 裁判，用户验收发布）


用户批准提交，自然语言规则前置校验与 DeepSeek 裁判已部署 ECS，本次以 `feat(saas): 增加自然语言输入校验与 DeepSeek 裁判` commit/push。最终专项 67 passed、全量 2840 passed + 6 skipped；真实 DeepSeek 分层 12 条评估 0 失败，生产缓存命中零裁判、裁判拒绝占配额、admin 同样裁判、force 与 DB 回退路径一致。游戏内容不纳入本提交。下一主线：P2 重播边界（同日聚合、orders 事件源、多因子副图页）；挂起任务放最后。

### 2026-10-26 QRE-SAAS-NL-A1 复核修正（主 Agent 3 项 Required Fixes 已解决，实施过程）

①领域语境门槛：`DOMAIN_WORDS`/`STRONG_TRADING_WORDS`/`_has_domain_context`——有入出场词但无股票/价格/指标/交易语境至少 review 不得 pass（修「我想买房，之后卖房」「今天买菜后卖给邻居」在无 Jev 生产直接放行）；54 条样本（含 4 条对抗）规则层 54/54，50 条合法样本零误杀。②strategy.html 重编译区隐私/校验 tip-trigger 与 new.html 同源；new.html review 模态补 role=dialog/aria-modal/aria-labelledby。③`force = data.get("force") is True`，字符串 "false"/"true" 不视为确认。TDD RED=8→GREEN；guard 60 passed；相关 6 文件 230 passed + 1 skipped；**全量 2833 passed + 6 skipped**；Chromium 6/6（对抗样本 review 模态；截图几何稳定后拍摄）。ECS 备份 `/tmp/qre-nl-a1-review1-pre-20261026/` 后同步四文件仅重启 qre-saas；公网两条对抗文本 422 review、force 字符串 422、合法 MACD cache_hit=true 不回归；9090 隧道两页 200 且新标记齐全。整任务回滚点仍为 `/tmp/qre-nl-a1-pre-20261026/`。**未 commit/push，待用户人工验收。**

### 2026-10-27 QRE-FACTOR-DISPLAY-CONTRACT 已部署待人工验收，未 commit/push

Step 5 实现，Kimi 复核与部署收尾：canonical 注册表新增完整 display 数据成员（chart_type/panel_id/role/series_type/axis/precision/color/price_basis/render_order），所有页面统一消费；EMA/BOLL 必须 overlay，MACD/PPO/PVO 同副图，panel_id 含价格口径。专项与注册表 59 passed，全量 2890 passed + 6 skipped；真实 Chromium 验证 replay 与夜间切换、375 无横溢。Step 5 两次 2 小时超时后由 Kimi 完成验证部署；ECS 备份 `/tmp/qre-factor-display-pre-20261027/`，仅重启 qre-saas，未跑真实回测、未 commit/push。建议提交 `feat(factors): 统一因子呈现属性与图表合同`。

### 2026-10-27 QRE-SAAS-NIGHT-MODE 已部署待人工验收，未 commit/push

SaaS 全部页面（含 9090 console）新增夜间模式，浅色 token/配色/视觉/排版/文案/数据零变化，唯一新增交互是主题切换按钮（文字 + aria），红涨绿跌保留。7 个产品文件：新增 `gui/static/night-mode.css`（270 行，`html[data-theme="dark"]` 作用域下 8 token：bg `#17153B`/card `#2E236C`/line `#433D8B`/text `#F1EDF8`/muted `#C8ACD6`/accent `#7E60BF`/accent-deep `#C8ACD6`/accent-soft `#2E236C`）与 `night-mode.js`（275 行，`QRETheme` 三态 + `localStorage('qre-theme')` + `prefers-color-scheme` 跟随 + meta theme-color 同步 + `themeChart`）；`static/replay.js` 加图表主题挂钩；`saas/templates/base.html`、`login_callback.html`（内联防闪 + `tt-btn tt-float` 浮动按钮 + 深色 `:root` 兜底）、`job.html`、`symbol.html`。默认跟随系统偏好、手动选择后持久；首帧内联脚本防 FOUC；ECharts 背景/轴/文字/tooltip/系列色随主题改、保留红绿与数据、切换不重算不重排；`#guest-note` 深色告警（`#B4761F`/`#3D3118`）刻意保留；8080/8081 未改。测试：新 `tests/test_saas_night_mode.py` 24 passed，相关 6 文件 148 passed，**全量 2871 passed + 6 skipped**（与基线一致）；真实 Chromium 审计 **138 ok / 0 FAILURES**（exit 0，浅/夜 × 1280/1000/375、切换、reload 持久、系统偏好、无白底岛屿、正文与按钮焦点可读、375 不横溢）；两处判据修正为工具层修正（`<details>` 关闭时 `content-visibility:hidden` 读到过期值 → 先展开再断言；job `tagChart` 为 treemap 无笛卡尔轴 → 仅对含笛卡尔系序列断言轴色）。ECS：5 文件与生产基线 diff 仅夜间模式行 → 备份 `/tmp/qre-night-mode-pre-20261027/` → scp 7 文件（SHA256 与本地逐一相等）→ **仅重启 qre-saas（MainPID 487122）**，worker 未触碰、无 schema 变更；应用层（`Host: www.aghuice.com` → `127.0.0.1:8090`，因域名 DNS/代理不可达，TLS/nginx 未改）new//saas//help/login/console 与 css/js 全 200 且标记齐全。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-night-mode-pre-20261027/` 七文件重启 qre-saas。** 建议提交 `feat(saas): 新增夜间模式（浅色不变）`。

### 2026-10-27 QRE-SAAS-REPLAY-BOUNDARIES 已部署待人工验收，未 commit/push

重播边界核验完成（先证明再修，只改 4 个文件）。**核验已完整（零改动）**：展开/收起、seek 回退、重播重置、重复初始化、markPoints 无未来事件、symbol orders 优先+兜底、多因子 overlay/MACD 同面板/chip 三态/动态 grid·height/接管退出/末帧与静态一致——补 7 例回归锁定。**修复 1**：replay.js 聚合头部原按事件数计「只」（symbol 6 笔同日买单误显示「6 只」）→ `aggHead` 按 sym 去重计「只」+「（M 笔）」披露，`evChipText` 统一 chip 文案（缺字段不拼装）。**修复 2**：`lab_result._trade_points` 在 round_trips.csv 有价量列时补足 quantity/entry_price/exit_price（缺列不加键、仅新 run 生效、不回填）；job/symbol 事件带 sym+价量；旧产物降级纯标的 chip。测试：TDD RED=5→GREEN，新 7 例，相关 6 文件 188 passed，**全量 2863 passed + 6 skipped**；Chromium 10/10 零 JS error 零横溢（job「当日入场 5 只（6 笔）」+6 笔价量明细；symbol「1 只（6 笔）」+末帧 478.00 强一致；375 不破版）。ECS 备份 `/tmp/qre-replay-boundaries-pre-20261026/` 后 scp 四文件仅重启 qre-saas；无 schema 变更。公网匿名 job58 重播全程零 JS error。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-replay-boundaries-pre-20261026/` 四文件重启 qre-saas。** 建议提交 `fix(saas): 修正重播同日聚合计数并补足事件价量`。

### 2026-10-26 QRE-SAAS-NL-A1 路径一致性复核修正已部署待人工验收，未 commit/push

主 Agent 复核 2 个路径一致性 Required Fixes 已解决：①删除 admin 裁判豁免（`if not force`）——管理员不限编译配额，但与会员一样经过 DeepSeek 裁判（原绕过是未经要求的新权限差异）；②DB 故障回退路径仅 `not force` 时裁判（原无条件裁判导致 force 用户在 DB 故障时又被拦回），规则硬拒仍在最前不可绕过。回归：`test_admin_also_refereed`、DB 故障+force 跳过裁判/裁判拒绝拦截/乱码硬拒。TDD RED=2→GREEN；guard 67 passed；相关 6 文件 237 passed + 1 skipped；**全量 2840 passed + 6 skipped**；Chromium 7/7（裁判 prompt 未变，未重复真实评估）。ECS 备份 `/tmp/qre-nl-a1-deepseek-review1-pre-20261026/`（app.py）后仅重启 qre-saas；公网最小复核：MACD 缓存命中 200 零裁判零配额（配额 5→5）、乱码+force 仍 422、jobs/cache 不变、公网三页与 9090 隧道 200。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-nl-a1-deepseek-review1-pre-20261026/` 并重启 qre-saas。**

### 2026-10-26 QRE-SAAS-NL-A1 DeepSeek 方向落地已部署待人工验收，未 commit/push

用户明确暂不配置 Jev，改用现有 DeepSeek（`QRE_NL_LLM_*`）。**删除** Jev/TypeSafe 客户端、环境变量、requests 依赖与 `scripts/nl_jev_eval.py`（无死代码）；裁判复用 `nl_compiler.call_llm` 注入独立裁判 prompt（严格 JSON 三分类 strategy/not_strategy/unclear，无置信度不伪造），故障降级规则层。**编排**：规则层（reject 不可绕过/review 可 force）→ 缓存快路径+锁内复检（**命中零裁判**）→ 配额计数 → **DeepSeek 裁判**（仅 cache miss + 配额后；force 不再裁判；admin 豁免已于同日复核删除，见下条）→ 编译；裁判 not_strategy/unclear → 422 review（不硬拒）且占配额；DB 回退路径同序（`_referee_gate` helper）。缓存 key/YAML/配额数值不动；隐私 tip 改 DeepSeek 措辞。测试：TDD RED=29→GREEN，guard 67 passed，相关 6 文件 237 passed + 1 skipped，**全量 2840 passed + 6 skipped**；Chromium 7/7（新增裁判 review 场景）。真实评估：ECS 生产凭证跑 ≤12 条分层小样本，deepseek-flash 0 失败、延迟 533–1590ms、not_strategy 4/4、strategy 3/4。ECS 备份 `/tmp/qre-nl-a1-deepseek-pre-20261026/` 后同步四文件仅重启 qre-saas；公网计数 jobs 10→10、cache 3→4、events 5→7、guest 配额 3→5（裁判拦截占配额不写缓存；缓存命中零裁判）。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-nl-a1-deepseek-pre-20261026/` 四文件重启 qre-saas。** 建议提交 `feat(saas): 增加自然语言输入校验与 DeepSeek 裁判`。

### 2026-10-26 QRE-SAAS-NL-A1 已部署待人工验收，未 commit/push

NL 编译入口前置校验落地（规则层 + 可选 Jev 第二裁判）。**合同**：`POST /api/saas/nl/compile` 在 empty 检查后执行纯规则校验——reject=422 `nl_input_rejected`（<6 字符/无中英文字符/纯数字/乱码率≥40%/无交易语义且<16 字符）**不可绕过**；review=422 `nl_input_review`（缺入场 missing=entry/缺出场 missing=exit/无交易语义长文本）可由用户确认后 `force=true` 重发（**force 只豁免 review，reject 仍硬拒**）；pass=其余。guard 位于 prompt/缓存/配额/LLM 之前，不占配额、不写缓存、不调 LLM、不建 job。**Jev**：官方 `POST https://api.typesafe.ai/v1/systemone`（Bearer + Choice input_kind=strategy/not_strategy/unclear），`TYPESAFE_API_KEY` 环境读取、`QRE_NL_JEV_MODEL` 缺省 jev-latest、阈值 0.7，直接 requests 无 SDK；strategy 高置信维持结论、not_strategy 高置信/unclear/低置信只升级 review、未配置/超时/非 2xx/结构异常降级规则层；不记录策略文本与密钥。**未真实运行 Jev**（无凭证，评估标记 not_run_missing_credentials，未伪造）。测试：新 `tests/test_nl_input_guard.py` 48 passed；相关 6 文件 265 passed + 1 skipped；全量 **2821 passed + 6 skipped**（基线 2773+6 零回归）。真实 Chromium 5/5 零 JS error 零横溢（`.tmp/nl-input-guard/`）。ECS 备份 `/tmp/qre-nl-a1-pre-20261026/` 后 scp 四文件仅重启 qre-saas（无 schema 变更）；公网 reject/review/force/合法编译合同全部符合，jobs 10→10，nl_compile_events 2→4；9090 隧道两页 200。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-nl-a1-pre-20261026/` 并删除 nl_input_guard.py 重启 qre-saas。** 建议提交 `feat(saas): 增加自然语言输入前置校验与 Jev 可选裁判`。下一主线：按灰度反馈继续修正公网体验；小游戏暂停。

### 2026-10-26 QRE-SAAS-PUBLIC-BETA-OPS DONE（用户验收发布）

用户批准提交，公测运营指标、反馈分类闭环与关键浏览器自动化资产已部署 ECS，本次以 `feat(saas): 新增公测运营指标与反馈分类闭环` commit/push。发布前聚焦 20 passed，全量 2773 passed + 6 skipped；游戏内容不纳入本提交。下一主线：P2 NL A1 输入校验与 Jev 小样本评估；小游戏、移动端/App、压测性能、硬件上云继续挂起。

### 2026-10-26 QRE-SAAS-PUBLIC-BETA-OPS 实施与验收过程

按批准计划完成 §11.3 条目 4「运营反馈闭环」：9090 管理台新增「公测运营」tab（`GET /api/saas/console/ops`，窗口 today/7d/30d/all，admin 门禁不变）——NL 编译次数/成功率/缓存命中率/失败原因 Top5/统计起点（新表 `nl_compile_events`，只存 ok/cache_hit/error_class/scope/created_at，**不存策略文本/API key/原始 IP**，自功能上线起统计、上线前显示「—」）；回测（kind='full'，smoke 与 canceled 不计入）成功率/平均排队/平均执行/失败原因 Top5；游客到注册转化（游客独立会话=guest_key 去重——仅覆盖提交过任务的游客、未提交访客不可见；新增注册=users.created_at；**二者无关联，不计算转化率**——ratio=null + measurement=unlinked，未扩展用户追踪 schema）；反馈按类型/状态计数；分母为 0 → null → 「—」，不编造历史；**today 窗口按 Asia/Shanghai 自然日**。**反馈分类闭环（最小可用）**：feedback 增 category（bug/experience/factor/other，缺省 other）/status（open/doing/done/closed，缺省 open）；提交 allowlist、本人列表透出、console 筛选 + `POST /api/saas/console/feedback/<id>/status` 流转；用户隔离/每日 20 条/admin 鉴权全保留。**NL 编译事件**在四个终态记录（超限 403/429 不计入）。**测试**：TDD RED=17 errors → GREEN；新 `tests/test_saas_public_beta_ops.py` 17 passed；相关 5 文件 227 passed + 1 skipped；**全量 2770 passed + 6 skipped**（基线 2753+6 零回归）。**浏览器自动化资产**（可重复执行）：`deploy/saas/public-beta-audit/`（seed/browser_audit/run_audit，复用 `.tmp/browser-venv` Playwright + `.tmp/ms-playwright` Chromium，未进生产依赖）；真实 Chromium 9/9 零 JS error 零横溢（游客/登录、新建页、NL 编译 stub、任务等待/失败恢复、结果只读与权限、反馈分类、管理台运营指标、375 不破版），证据 `.tmp/public-beta-ops/`。**生产缺陷热修**：feedback_id_seq 缺 USAGE → 提交反馈 500（该特性此前从未部署 ECS；同 share_links 序列坑），已 GRANT 并写入 schema 幂等 DO 块。**ECS**：四文件与 HEAD 基线 SHA256 一致 → 备份 `/tmp/qre-public-beta-ops-pre-20261026/` → postgres apply → scp 五文件 → 仅重启 qre-saas（worker 在家未动）。**生产验证**：临时 admin/member 会话完成 ops 鉴权三态/空口径/反馈闭环；游客真实 DeepSeek 编译两次 cache_hit false→true 且 YAML 一致（A2A3 无回归）；ops all 窗口 nl.total=2/first_event_at=2026-10-26；临时数据清理后 temp_users=0/feedback=0、真实 sessions 未动；9090 隧道 console 200 含 ops 标记、ops API 无 token 401；公网五页 200、/saas/console 仍 404。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-public-beta-ops-pre-20261026/` 并重启 qre-saas。** 建议提交 `feat(saas): 新增公测运营指标与反馈分类闭环`。下一主线：按灰度反馈继续修正公网体验；小游戏/Steam、移动端/App、压测性能、硬件上云继续挂起。

### 2026-10-26 TRADING-GAME-V1-CORE WSL 可玩 Demo 已跑通（未 ECS/未 commit/push）

Kimi 完成 `game/engine.py`、`session.py`、`data.py`、`web.py`、`templates/game.html`：纯交易状态机、随机窗口、匿名逐日揭盲、前复权与现有因子、最小 Web API 和可玩页面。开盘只显示 open，收盘才显示完整 K 线/指标；真实代码/日期/未来数据不下发。复用 core.models、AShareMarketProfile、现有因子和淡紫 UI，ema_250 替代库内不存在的 ema_200。专项 22 passed，全量 2753 passed + 6 skipped；真实 DB 抽样和真实 Chromium 开盘买入通过，1280/375 无横溢/无 JS error，证据 `.tmp/trading-game/`。试玩 `http://127.0.0.1:8092/game`。后续持久化与公网中继另做；不做美术/分时/财报/杠杆/扰动/Steam。主线 9090 NL 可视化已完成并仍待用户验收提交。

### 2026-10-26 TRADING-GAME-V1 长期文档已立项（Kimi 负责，WSL Demo）

用户批准双轨并行：Step 5 继续主线 backlog，Kimi 负责《我不是股神》。长期权威文档为 `docs/agent/22_TRADING_GAME.md`，已写明 V1 随机股票/随机窗口、匿名逐日揭盲、真实前复权数据、限价成交、T+1/整数手/费用、总权益结束条件、复用边界、WSL 环境、公网中继、测试矩阵、Token/工期估算和未来独立化边界。Demo 不做专门美术、分时、财报、杠杆、数据扰动、排行榜或 Steam；先完成 WSL 可玩一局，再考虑公网。主线 9090 NL 可视化仍由 Step 5 推进，A2/A3 未 commit/push。

### 2026-10-26 QRE-SAAS-NL-A2A3 已部署待人工验收，未 commit/push

按批准计划 `mister-terrific-echo-vision.md` 完成 NL 持久限频（A2）与版本化编译缓存（A3）并直接部署 ECS（R-DEPLOY-001，未跑真实回测）。**Schema**：`cloud_schema.sql` 新增 `nl_rate_limits`（scope/subject_hash/window_start/hits/updated_at，PK 三元组；scope=guest_daily 游客每日 10 次 / member_minute 会员每分钟 6 次；admin 不计数）与 `nl_compile_cache`（cache_key PK/description/result JSONB/model/prompt_hash/cache_version/created_at/last_hit_at/hit_count + last_hit_at 索引）；两表无序列，按 share_links 模式角色存在时幂等 GRANT aguhuice CRUD；生产已 postgres apply 并核实表结构与授权。**新模块 gui/saas/nl_compile_support.py**：normalize_description（NFKC+trim+空白折叠）、build_cache_key（规范化描述+model+规范化 base_url+完整 build_system_prompt 哈希+NL_COMPILER_CACHE_VERSION="2026-10-26.1"）、consume_quota_on（单条 INSERT…ON CONFLICT DO UPDATE…WHERE hits<limit RETURNING 原子计数）、cache get/store/touch、pg_advisory_xact_lock(hashtext(key)) 同 key 防重复 LLM（不同 key 不串行）、游客 subject 复用 _guest_key(ip)、会员 sha256("nl:user:"+uid+salt) 截断不落原始 IP。**app.py 编排**：快路径缓存→同 key 咨询锁+复检→配额（游客超限 403/code=guest_nl_limit 原文案不变；会员超限 429/code=nl_rate_limited+scope+reset_seconds，每日仍不限；admin 放行）→compile_nl→仅 ok=true 写缓存→响应补 cache_hit；不改 nl_compiler 编译/纠错/YAML 校验，not_configured 仍 503 且不缓存，`_guest_nl_hit` 文件计数保留为 DB 故障回退（会员 503 fail-closed）。**测试**（TDD 先 RED 后 GREEN，证据 `.tmp/nl-a2a3/` 与 `.tmp/nl-console/`）：RED=24 errors（A2A3 表缺失）+ console 4 failed；GREEN=新 `tests/test_saas_nl_compile_cache.py` 23 passed + 1 skipped（本地无 aguhuice 角色跳过 grants 断言）；console +5 例（常量一致/改动跟随/两表计数/鉴权/页面卡）；相关 4 文件 206 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2731 passed + 6 skipped**（基线 2703+5 零回归）。**临时 PG+8099 staging 真实 HTTP**（stub LLM，不触真实 DeepSeek、不跑回测）A2A3 10/10 + console 3/3（含 Node harness 渲染核验）。**ECS**：基线 SHA256 一致 → 备份 `/tmp/qre-nl-a2a3-pre-20261026/` 与 `/tmp/qre-nl-console-pre-20261026/` → postgres apply → scp app.py/nl_compile_support.py/cloud_schema.sql + app.py/console.html → 仅重启 qre-saas（active，worker 未动）。**公网验证**（临时游客会话，真实 DeepSeek）：经典 MACD 描述纯编译两次，第一次 cache_hit=false（真实调用 LLM），第二次 cache_hit=true 且 YAML 逐字节一致；jobs 表 10→10 未创建回测；缓存行无 API key、model=deepseek-flash、hit_count=1；guest_daily hits=1（命中未占额度）。**管理台同步（R-ADMIN-001）**：`api_console_overview` 新增 `nl` 对象（guest_daily/member_minute 直接读执行常量、admin=不限、cache_version、两表 rate_limit/cache 真实计数），console.html 总览在 Worker 资源卡前新增「自然语言编译」卡（metric 卡 + tip-trigger，无灰色小字）；9090 隧道临时 admin session 验证 overview nl 字段与常量/两表计数一致（匿名/错 token 401），临时 admin 与会话已清理、未输出 token。**踩坑**：①SQLAlchemy 2.0 `engine.connect()` 退出不提交，锁事务须用 `engine.begin()`；②持锁事务内再取连接（配额独立事务）会耗尽连接池死锁——配额改锁事务内同连接执行；③同会员同分钟共享配额行，行锁使该会员并发编译自然串行（原子计数固有属性），「不同 key 不串行」用例改用两个会员验证。**未解决/遗留**：缓存版本覆盖 prompt 与因子目录，后处理变化须手动 bump；同会员同分钟并发按行锁串行；缓存表无自动清理（仅索引）。**未 commit/push，待用户人工验收；不通过立即恢复 `/tmp/qre-nl-a2a3-pre-20261026/` 与 `/tmp/qre-nl-console-pre-20261026/` 并重启 qre-saas。** 验收通过后建议提交 `feat(saas): 增加持久编译限流与策略缓存`。下一主线：公测运营反馈与关键浏览器自动化；小游戏/Steam、移动端/App、压测性能、硬件上云继续挂起。

### 2026-10-26 QRE-SAAS-CLASSIC-ACTIONS-UI + SHARE-HOTFIXES DONE（用户验收发布）

用户批准提交，实现 `e6f4f77` 已 push + ECS。经典策略与结果操作卡精修、分享序列权限热修、分享完整公网 URL 热修均验收通过。最终全量 2703 passed + 5 skipped；生产创建返回完整公网 URL，公开页面与撤销均 200，临时数据清理，app.py/schema/模板/CSS 均已部署。以下同任务实施记录保留作历史。下一主线：NL A2 持久限频与 A3 编译缓存，随后公测运营反馈与关键浏览器自动化。

### 2026-10-26 QRE-SAAS-SHARE-ABSOLUTE-URL 已部署待人工复验，未 commit/push

用户认为新建分享链接无效。核查其实际 summary=200、readonly_kind=share、真实 Chromium 只读渲染正常，token 与权限均有效；问题是创建响应只有相对路径。`api_share_link_create` 改为 `SAAS_PUBLIC_BASE_URL`（缺省 request.url_root）+ 分享路径，生产固定 `https://www.aguhuice.com`。新增绝对 URL 回归，access_hardening 68 passed，全量 2703 passed + 5 skipped。生产创建返回完整公网 URL、公开页面 200、撤销 200，临时数据清理，app.py 哈希一致。备份 `/tmp/qre-share-absolute-url-pre-20261026/`（app.py + 0600 env），未跑真实回测。既有相对链接仍有效，无需撤销。

### 2026-10-26 QRE-SAAS-SHARE-SEQUENCE-GRANT 已部署待人工复验，未 commit/push

用户点击分享结果报 HTTP 500。生产日志确认 `share_links_id_seq` 缺 USAGE（postgres 建表，aguhuice 表 CRUD 已有、序列权限遗漏）。生产 GRANT 后真实创建/撤销 API 均 200；`cloud_schema.sql` 写入角色存在时幂等表+序列 GRANT，新增静态回归。全量测试另暴露 showcase 新库懒建表时序问题，将既有 showcase/showcase_daily 同构定义纳入权威 schema，最终全量 2702 passed + 5 skipped。ECS 已 apply 并验证序列 USAGE=true、两表存在、schema SHA256 一致；临时 session/link 清理，share_links=0。备份 `/tmp/qre-share-sequence-grant-pre-20261026/`，未跑真实回测。请用户再次点击分享结果复验，通过前不提交。

### 2026-10-26 QRE-SAAS-CLASSIC-ACTIONS-UI 已部署待人工验收，未 commit/push

按批准计划 `amadeus-cho-cannonball-cyborg.md` 完成并直接部署 ECS（R-DEPLOY-001，未跑真实回测）：①showcase 删除页头灰字备注/`#sc-hint`/底部灰字长文与弱链接，页头信息移入 H1 旁问号提示，底部改「复现经典策略」tip +「新建同款策略」`btn-primary`（链接仍 `/saas/new`），subtitle 保留；②job 将 `#box-actions`/`#box-share` 合并进 `#result-actions-card`「结果操作」卡（标题 + 问号提示），保存/确认信号=主按钮、信号/分享=次按钮，`action-status`/`share-status` 改 `result-action-status`，信号面板 T+1 风险提示移入扫描范围问号提示；新增空安全 `syncResultActionCard()`（任一组可见才显示外层；游客/只读/无 strategy 整体隐藏），init 两函数全分支同步，不重复绑定；③lab-theme.css 仅加局部规则（按钮 ≥44px、≤768px 纵排/全宽、375px 不横溢）。TDD 先 RED（新 11 + access_hardening 2 失败）后 GREEN：新 `tests/test_saas_classic_actions_ui.py` 12 例（静态断言 + Node 可见性矩阵四形态/连续初始化/失败重试/空安全），3 处既有断言随行为更新；相关 10 文件 289 passed、access_hardening 66 passed、**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2701 passed + 5 skipped**（基线 2689+5 零回归）。真实 Chromium（临时库 `qre_readonly_share_browser` + 8099 临时 staging，worker 协议模拟 completed，未启动真实 worker/未跑真实回测）9/9 零 JS error 零横溢：showcase CTA 与删除标记、三操作按钮层级 44px、信号面板三 scope、confirm 端到端、分享模态、375px 登录态、游客与 showcase 只读整体隐藏；证据 `.tmp/classic-actions-ui/`（7 截图 + browser-evidence.json + red/green/public-verification）。ECS 三文件与 HEAD 基线 SHA256 一致，备份 `/tmp/qre-classic-actions-pre-20261026/` 后 scp 同步 `showcase.html`/`job.html`/`lab-theme.css`，仅重启 qre-saas（worker 未动）；公网 showcase 200（主按钮/删除标记为零/仅剩 subtitle 一处 `.opt`）、job58 200（新卡/sync/只读清单）、`/static/lab-theme.css` SHA256 与本地一致、`/saas/` help login new symbols 两页均 200。**未 commit/push，待用户人工验收；不通过立即恢复 `/tmp/qre-classic-actions-pre-20261026/` 并重启 qre-saas。** 验收通过后建议提交 `refactor(saas): 精修经典策略与结果操作按钮`。小游戏/Steam 继续挂起；下一主线：NL A2 持久限频与 A3 编译缓存，随后再做公测运营反馈与关键浏览器自动化。

### 2026-10-26 QRE-SAAS-UI-DECLUTTER-001 DONE（已发布）

Kimi 按用户三项要求直接完成并发布 `8accb66`：①job/showcase/个人回测记录的结果合同、验证徽标、版本与新旧口径全部隐藏，系统内 `result_contract`、verified 门与分享权限不变；②job/symbol 所有 `/saas/help#...` 模块深链删除，tip-trigger 与曲线口径提示保留；③help 改 190px sticky 侧边栏目、20px 标题，≤760px 双列静态导航，并删除验证状态文案。相关 138 passed，全量 2689 passed + 5 skipped；真实 Chromium 6/6 零 JS error 零横溢，证据 `.tmp/ui-declutter/`。ECS 备份 `/tmp/qre-ui-declutter-pre-20261026/`，六文件哈希一致，公网五个页面 200 且删除标记为零。仅重启 qre-saas，未重启 worker、未跑真实回测。小游戏/Steam 挂起；下一主线为经典策略按钮与结果操作卡 UI 精修。

### 2026-10-26 QRE-SAAS-READONLY-SHARE DONE（P1 第三切片已发布）

用户批准 commit + push + ECS；实现 `08b4a27` 已推送并发布。最终全量 2688 passed + 5 skipped，真实 Chromium 12/12。ECS 备份 `/tmp/qre-readonly-share-pre-20261026/`，postgres apply `share_links`（owner=postgres）后同步六个文件，仅重启 qre-saas；未重启 worker、未跑真实回测。公网用临时哈希链接完成创建→匿名只读→撤销验证，job74 撤销 401；生产复核并修复“显式失效 share 在 showcase job 上回退公开通道”边界，job58 无参数 showcase=200、bogus/撤销 share=401，有效 share=200。临时链接全部删除，share_links=0。下一项：经典策略按钮与结果操作卡 UI 精修；移动端/App、压测性能、硬件与云迁移仍挂起。

### 2026-10-26 QRE-SAAS-READONLY-SHARE IMPLEMENTED（P1 第三切片：默认私有的可撤销只读分享，待用户验收）

只读分享已落地。**范围铁律**：不改回测引擎、worker 执行逻辑、结果数值、配额、NL A2/A3、策略库与默认私有语义；不跑真实回测；不做压测/性能/硬件；不做移动/App 专项（仅 375 验证不破版）；未 commit/push、未部署 ECS。**Schema**：`cloud_schema.sql` 新增 `share_links`（id/token_hash UNIQUE/job_id ON DELETE CASCADE/owner_id/expires_at/revoked_at/created_at + 两索引；无明文/前缀/guest_key/last_used）；应用层 `_ensure_share_links` information_schema + 进程 guard 懒自愈，CREATE 失败按「分享不可用」降级（不报错、不放权）；**生产须先由 postgres 幂等 apply `cloud_schema.sql` 再发代码**（owner 踩坑同 results.result_contract）。**令牌**：`secrets.token_urlsafe(32)`；库中只存完整 `sha256("share:"+token+SAAS_AUTH_SALT)`；明文仅创建响应一次；URL `/saas/jobs/<id>?share=<token>`；校验=未撤销+未过期+job 一致。**API**：`POST /api/saas/jobs/<id>/share-links`（登录+本人+completed；游客 401、他人/不存在 404、未完成 409；有效期整数 1/7/30/0 默认 7）；`GET /api/saas/share-links`（仅本人 50 条，状态 active/expired/revoked，不回 hash/token）；`POST /api/saas/share-links/<id>/revoke`（仅创建者，重复/他人/不存在 404，立即失效）。**公开只读通道**：`_require_completed_result` 有效 `?share=` 绑定单 job 放行（`readonly_kind="share"`，不看登录/游客会话；未验证结果同样放行、徽标保留）；无效/过期/撤销/错 job 不降级（匿名 401、登录他人 404，错误体与不存在逐字节一致）；范围仅 7 个结果 GET，不开放 jobs/results 列表、策略/信号/me/console/worker；generate 对 share/showcase 都 403；写端点原权限。**前端**：job.html 分享卡+自定义模态+只读 input+复制（Clipboard API 回退手动选择）+「只显示一次」+不写 localStorage；分享视图 chip「只读分享」+「← 返回首页」，showcase 仍「经典策略展示 · 只读」+「← 返回经典策略」；取消/保存/信号/下载/游客引导全隐藏；profile「我的分享」+撤销二次确认；symbols/symbol token 随行。**测试**（TDD 先 RED 后 GREEN，证据 `.tmp/readonly-share/`）：RED=65 errors；GREEN=`test_saas_access_hardening.py` 65 passed（P0-2 31 例零回归 + 新增 34 后端 + 10 前端 Node）；`test_gui_saas_pages.py` 三 harness 加透传桩；相关 22 文件 655 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2688 passed + 5 skipped**（基线 2651+5，零回归）。**真实 Chromium**（`.tmp/browser-venv`+chromium，临时库 `qre_readonly_share_browser`+8099 临时 staging，seed/worker 协议模拟，未启动真实 worker/回测）：12/12 通过、零 JS error、零横溢——创建+复制+localStorage 零痕迹；游客无入口；匿名只读全渲染（chip/返回/徽标/无操作入口）与个股两页；异 job/过期/撤销统一无权；撤销二次确认；未验证徽标保留；375 零横溢。**踩坑与修复**：①`_ensure_share_links` 失败后不能永久报可用——拆「已尝试/可用」两状态；②`int(1.5)` 静默取整——allowlist 改严格 isinstance；③审计脚本三处（相对 URL 补 BASE、异 job 断言须匿名上下文、撤销行按 job_id 定位）。**主 Agent 截图复核 2 项 Required Fixes 已聚焦修正**：①公开只读页（share 与 showcase）隐藏 base 全局游客条 `#guest-strip`（分享视图解析时即隐藏，symbols/symbol 同步；base 逻辑与无权页零改动）；②创建 modal 与 profile 我的分享的时间统一走 `LabUI.fmtLocalTime`（本地 YYYY-MM-DD HH:mm，无微秒；缺失回退原值；NULL=永久）。复跑 access_hardening 66 passed、相关 23 文件 656 passed、真实 Chromium 12/12（新增 showcase 游客条用例，share-job-1280.png 顶部已无游客条）。**未解决/遗留**：链接为持有即读（bearer 语义，只能整体撤销）、无访问审计、单 job 可多条链接、salt 轮换使历史链接失效（预期）。建议提交 `feat(saas): 增加可撤销的只读结果分享`，commit/push/ECS 待用户批准。详细报告 `.tmp/readonly-share/report.md`（04/08/09/10 同节）。

### 2026-10-25 QRE-SAAS-RESULT-UNDERSTANDING IMPLEMENTED（P1 第二切片，待用户验收）

结果理解与集中帮助已落地。**范围铁律**：不改 schema、收益/风险/费用数值、回测引擎、worker 执行逻辑、配额、NL A2/A3；不跑真实回测；不做压测/性能/硬件；未 commit/push、未部署 ECS。**新增公开帮助页** `GET /saas/help` + `gui/saas/templates/help.html`（游客与登录用户均可访问，无新增 API/表）：七锚点小节 contract/metrics/benchmark/fees/risk/attribution/replay，表格化极简可扫描；两种收益口径由 `result_contract` 常量同源注入；主导航「使用说明」入口沿用 active 与移动样式；`lab-theme.css` 仅加 `.help-sec`/`.help-jump`。**结果页深链 + 合同同源**：job/symbol 模块标题「说明 →」跳对应锚点，个股数据截止链 `#contract`；`renderContract` 用合同口径更新 `#curve-tip`，无合同保留静态回退；**主指标卡保持 6 张**（`renderMetrics` 6 个 card 被测试锁定），盈亏比只在帮助页与重播解释。**口径提示**（全部复用 `LabUI.helpTips` 事件委托）：job/symbol 五类磨损卡卡级 tip + 毛/净标签 tip、job 费率 chip 默认/自定义 tip、`bench-bar` 基准含义 tip、`replay.js` 盈亏比/暴露度/当前持仓 tip；费率与风险数值零改动。**symbol 数据截止与符号统一**：`api_result_symbol_detail` 两路径注入 `data_until`（不改 gzip 产物、不回填）；`#sym-note` 显示数据截止 + 口径链接（缺字段「未声明」）；VaR/ES 改损失正数展示（仅显示符号，风险原值与计算不动）。**测试**（TDD 先 RED 后 GREEN，证据 `.tmp/result-understanding/`）：RED=19 失败；GREEN=新 `tests/test_saas_result_help.py` 17 例 + help_copy +2 + symbol_ux +2 + pages +1；相关 502 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2651 passed + 5 skipped**（基线 2629+5，零回归）；P0-2 权限与 P0-1B 结果合同语义回归全保留。**真实 Chromium**（`.tmp/browser-venv`+chromium-1248，临时库 `qre_result_help_browser`+8099 临时 staging，seed/worker 协议模拟，未启动真实 worker/回测）：10/10 通过、零 JS error、零横向溢出——帮助页七锚点+跳转+导航 active；模块深链全部到达正确小节；磨损五卡+费率 chip+毛净标签连续 hover/focus 完整说明；重播三卡 tip；symbol 真实 data_until 且 VaR/ES 与 job 同号（2.13%/3.05% 正数）；移动 375 登录态三页零横溢、导航单行（末项 368≤375）、tap 出完整说明。**踩坑与修复**：①移动模拟下内容过宽会撑大 innerWidth（布局视口扩展），溢出断言必须对比固定视口宽——据此发现并修掉真实缺陷：第 5 个导航项使 375px 登录态顶栏溢出 14px（lab-theme `.mainnav{gap:4px}` 后加载压制 base 内联规则），≤400px 断点补 `header.topbar .mainnav{gap:0}`+logo 24px+11.5px；②worker 认领正确路径是 `/api/worker/jobs/claim`（`/api/worker/jobs/lease` 不存在）；③页面 raw fetch 不带 Bearer，登录态提交须显式加 Authorization 头。**未解决/遗留**：帮助页为文字口径页，不含图表（符合极简定位）；例外表演进、console 展示列仍未做（既有范围外）。建议提交信息 `feat(saas): 增加结果指标帮助与费用口径说明`，commit/push/ECS 待用户批准。详细报告 `.tmp/result-understanding/`（09 号文档同节）。

### 2026-10-25 QRE-SAAS-FIRST-SUCCESS-UX-001 IMPLEMENTED（P1 首切片，待用户验收）

P1 首次成功路径首切片（等待状态、离线提示与失败恢复）已落地。**范围铁律**：不改 schema、回测引擎、worker 执行逻辑、结果数值、配额、NL A2/A3；不跑真实回测；不做压测/性能/硬件；未 commit/push/部署 ECS。**后端**（`app.py`）：新增只读 helper `_queue_position` / `_worker_online` / `_job_runtime_fields`（排队位置与 worker <3 分钟在线判定单一口径，GET job 与 summary 409 共用；只回布尔 `worker_online`，不暴露 worker 名称/地址/资源）；`GET /api/jobs/<id>` 在既有 `queue_position`（仅 queued）基础上补 `worker_online`（未终态）；`_require_completed_result` 的 409 体按现有任务数据增补 `queue_position`（仅 queued）/`worker_online`/`strategy_id`/`error_class`/`error_message`/`cancel_requested`——failed 从此返回真实 error_message/error_class，不再只有「任务未完成（failed）」；匿名 401/他人 404/不存在同体/showcase verified 公开只读语义零变化。**游客取消**：`POST /api/jobs/<id>/cancel` 复用 P0-2 `_guest_identity`/guest_key 归属——同会话可取消（queued 直接 canceled、running 置 cancel_requested），异会话/无 Cookie 401 且与不存在同体，登录用户他人 404，终态 409，401 响应顺手签发会话 Cookie。**new.html**：`pollJob` 每次成功轮询把 queued/running、queue_position、worker_online、已等待时间渲染进 wait-mask（queued N>0「排队中，前面还有 N 个任务」/N=0「排队中，等待计算节点领取」；worker_online=false「计算节点暂时离线，任务已保留，恢复后会继续；无需重复提交」；不虚构百分比/预计完成时间）；单次 15s AbortError 归为临时刷新超时继续下一轮，HTTP 500/无权限/终态仍立即 fail-fast；80 轮上限改为独立 `PollTimeoutError`（「任务仍在后台执行，请前往任务页查看」+ 任务页入口，不自动提交全量、不再写「策略在小样本上没跑通」——该文案仅保留给真实失败）；`createJob` 包裹 15s 提交超时，超时给可重试明确错误（提示避免重复提交）。**job.html**：`#status-card` 内新增操作区（不新叠卡片）——队列位置/离线提示/已等待时间（`#job-status-extra` 纯视觉无 aria-live）；活跃任务「取消任务」走既有自定义模态二次确认（非原生 confirm），queued 取消后停轮询，running 显示「取消请求已发送，最终状态以服务端为准」，cancel_requested 时「正在取消」+ 禁用重复取消；failed/expired 展示真实 error_message，登录用户有 strategy_id 显示「按原策略重新回测」跳 `/saas/new?strategy=<id>`（既有回填链路），游客仅「返回新建页」；completed/readonly 隐藏操作区且取消按钮禁用（showcase 只读零取消入口）。**wait-mask**：title/sub 挂 `aria-live="polite"`，新增 `.wm-meta` 秒数行（tabular-nums、aria-hidden、无 aria-live，避免每秒朗读）；禁 ESC/禁背板/keepMask/spinner 停转/reduced-motion 语义不变；`lab-theme.css` 仅加 `.wm-meta` 一条规则，未动 token/8080/18080。**测试**（TDD 先 RED 后 GREEN，证据 `.tmp/first-success-ux/test-evidence.txt`）：RED=新增 15 + pages 14 失败；新增 `tests/test_saas_first_success_ux.py` 21 例（运行态字段/409 契约/failed 真实错误/权限语义不变/游客取消矩阵/无 worker 泄露）+ `tests/test_gui_saas_wait_mask.py` 3 例（aria-live/meta/keepmask/CSS）+ `test_gui_saas_pages.py` 新增 25 例 Node harness（AbortError 重试、500/终态 fail-fast、PollTimeout 独立错误、queue/offline 文案、createJob 超时、job 409 渲染、取消模态全流程、登录/游客恢复链接、readonly 零取消）；改写旧 `test_new_login_url_and_poll_job_fail_fast` 的 body-pending 预期为「本次请求超时后继续轮询」、旧 job API 断言精确到 `/result` 旧嵌套路径。相关 231 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2627 passed + 5 skipped**（基线 2590+5，零回归）。**真实 Chromium**（`.tmp/browser-venv` + chromium-1248，临时库 `qre_first_ux_browser` + 8099 临时 staging，seed/协议模拟 queued/running/failed/worker 心跳，未启动真实 worker/回测）：10/10 场景通过、零 JS error、零横向溢出——游客排队 N=2 + 离线提示 → worker 上线离线消失 → running + 已等待 → failed 真实原因 + 游客返回新建页；游客同会话取消（模态二次确认）→ 已取消停轮询；同 IP 异会话看/取消他人任务 401 不泄露；登录用户取消；登录用户 failed「按原策略重新回测」回填策略名；15s 临时超时→重试恢复；移动 375 取消按钮 44px 可点可取消。证据 `.tmp/first-success-ux/`（report.md、browser-evidence.json、13 截图、seed.py、browser_audit.py、run_audit.sh）。**未解决/遗留**：wait-mask 冒烟段文案由 Node harness 覆盖（真实浏览器跑冒烟需真实回测，属明确不做）；80 轮前台超时在真实浏览器需 ~4 分钟，未在浏览器复现（harness 已覆盖）；建议提交信息 `feat(saas): 完善回测等待状态与失败恢复`，commit/push/ECS 待用户批准。

**主 Agent 复核修正（同日，4 项 Required Fixes 已聚焦修正 + 回归 + 证据替换）**：①`pipeStopAt` 中性化（去掉 fail 类，「后台等待中」文案，失败红态仅归 `pipeFailAt`）；②`jobWaitStatus` 离线提示覆盖 queued/leased/running/uploading 全活跃态，`pollJob` 终态抛后端 `error_message`；③wait-mask `apply` 文本未变不写 DOM（aria-live 不再被轮询重复触发，API 不变）；④浏览器取消模态证据改为等待可见+动画稳定后断言 computed display/bounding box/按钮可见再截图（桌面/移动/登录用户三处，截图已肉眼复核）。文档 04/08/09/10 历史标题层级已恢复与 HEAD 一致（纯新增无格式化 churn）；09 归档 P0-2 Release Status 同步为已发布 `0799890`。测试证据与全量结果见 `.tmp/first-success-ux/test-evidence.txt`。

### 2026-10-25 QRE-SAAS-ACCESS-HARDENING-001 IMPLEMENTED（待用户验收）

P0-2 已落地。**ECS 测试账号移除**：只读核查确认存在（活跃键、移除前 bypass 实测 200、users 表 1 行遗留）；备份 `/etc/qre-saas.env.bak-access-hardening-20261025-173458`（0600）后注释两键、restart qre-saas active；正式登录 8 项验证全过（登录页 200 / Authing 302→demo.authing.cn / callback 假 code 400 / me 401 / 测试账号正确密码 401 / worker 错 token 401 / 游客越权 400 / showcase 200）；env 增补 `SAAS_GUEST_COOKIE_SECURE=1`（下次重启生效）。全程未输出凭证。**IDOR 矩阵**：`tests/test_saas_access_hardening.py` 31 例覆盖全部用户侧 job/result/symbol GET（匿名 401、他人 404、本人 200、不存在与他人错误体逐字节一致不泄露存在性、showcase verified 公开只读 200、未验证白名单 401-404）+ 写表面（delete 矩阵、showcase generate 403、worker token 不变）+ 游客 NL 限流仍按 IP。**游客归属改随机会话 Cookie**：`qre_guest_sid`（43 位随机/HttpOnly/SameSite=Lax/30 天/Secure 可配），归属键 `sha256("gsess:"+sid+salt)[:32]` 同形同列**无 schema 变更**；`_guest_identity` 缺失才签发绝不轮换；`_migrate_legacy_guest_jobs` 旧 IP 归属结果在新会话首次创建任务时一次性迁移（先迁移后计数、幂等+进程级 guard）；接入 POST /api/jobs（403 也带 Cookie）、GET /api/jobs/<id>、`_require_completed_result`（8 结果端点）、DELETE /api/results/<id>。**历史迁移语义**：只读不迁移；原访客下次创建任务恢复连续性；第二个同 IP 新会话见空档 401；迁移后旧 key 不归属不可访问；新会话彼此隔离。**不变式**：默认私有、Authing、worker token、结果合同、showcase verified、409/404 语义全不变；主动分享不做（P1）。**测试**：RED=collection ImportError → GREEN=31 passed；改写 2 个旧 IP 语义用例；相关 329 passed；**全量 2590 passed + 5 skipped**（基线 2559+5 零回归）。**真实 Chromium** 三上下文全部来自 127.0.0.1：A 提交得 HttpOnly/Lax 随机 Cookie，任务页与迁移来的旧游客结果完整渲染；B（同 IP 新会话）看 A 的任务与迁移后旧任务均显无权兜底零泄漏；B 自己任务正常且 A 回看被拒；showcase 仍只列 verified；移动 375 零 JS error 零横溢；证据 `.tmp/access-hardening/`。**未 commit/push、未 ECS 代码部署、未跑真实回测**；ECS 仍跑旧代码（纯 IP 归属）直到部署批准。遗留：游客清 Cookie 可重获当日配额（软限额，P1 A2）；users 表测试账号行未清；真人 Authing 登录待用户验收。详细报告 `.tmp/access-hardening/report.md`。

### 2026-10-25 QRE-SAAS-RESULT-CONTRACT-001 IMPLEMENTED（待用户验收）

P0-1B 结果合同已落地。**单一权威** `src/quant_research_engine/gui/saas/result_contract.py`：合同版本 `2026-10-25.1`、两种收益口径文案（曲线=日收益累乘交集口径剔注入；总收益=初始资金加权 Σfinal/Σinitial−1）、验证状态、**显式例外表**（58/66 verified、74 unverified、其余历史默认未验证）；分类函数无时间入参（签名被测试锁死），不存在按当前日期动态猜新旧。**注入点在 worker 回传接收层**（`api_result_meta` / `api_report_result_legacy`），worker/引擎零改动；`results.result_contract` 可空 JSONB + 懒自愈 ALTER + `cloud_schema.sql` 同步。**API 只增字段**（`/api/results`、`/api/results/<id>/summary`、`/api/saas/showcase`、`/api/saas/console/showcase`）。**公开展示只放行 verified**：`/api/saas/showcase` 与 showcase 公开只读通道对 74 关闭（匿名/他人得到与未挂白名单相同的 401/404），但 showcase 白名单行、job、产物全部保留，属主本人照旧可见自己的 74；默认私有、游客 guest_key、dev 后门、409/404 语义均未变。**前端**复用 badge + data-tip：`job.html` 合同徽标（已验证口径=绿 / 旧口径·未验证=红）+ 合同版本与数据截止 + 两种口径提示；`showcase.html` 页头与每行已验证徽标；`_records_scripts.html` 记录行合同标签。TDD 先 RED 后 GREEN：新测试文件 21 例 + `test_gui_saas_pages.py` +2 例（含 harness `renderContract` stub 修复 3 例旧失败）；相关 180 passed + 1 skipped；**全量 `pytest tests/ --ignore=tests/data_test` → 2559 passed + 5 skipped**。真实 Chromium 桌面 1280 与移动 375 各 3 页通过（showcase 只列 verified 且 74 不公开、新结果/74 徽标与口径提示可见、零 JS error、零横向溢出），证据 `.tmp/result-contract/`。**未 commit、未 push、未部署 ECS、未跑真实回测、未回填历史数值**；ECS 需 DBA apply `cloud_schema.sql` 新列，worker 不改不动。详细报告 `.tmp/result-contract/report.md`。

# Agent State

This file is the source of truth for single-agent workflow recovery.

> **当前权威交接文档：`docs/agent/30_WEEKLY_HANDOFF_2026-11-03.md`**（2026-11-03 主 Agent 切换前）。
> 基线：HEAD `a4ea695`、全量 3385 passed + 34 skipped、本地 worker PID 430787、
> ECS `QRE_AGENT_API_ENABLED=1` 已打开（回滚见该文档 §1）。
> 任务流水在 `26_WEEKLY_HANDOFF_2026-11-02.md` §7；主线 todolist 在 `14_LAUNCH_ROADMAP.md` §11.8（含 F 节 32 项）。

### 2026-10-25 QRE-SAAS-FACTOR-PICKER-MODAL DONE（待用户验收）

自选因子条件行的三个堆叠下拉已改为「当前因子选择按钮 + 三栏弹窗 + 搜索」。`.wz-left`/`.wz-rfield` select 降级为隐藏数据字段但仍是唯一值来源，YAML、`usedFactors()`、`readGroup()`、`snapshotWzArea()`、固定值切换、策略还原、price basis 归一零改动；弹窗复用 `FACTOR_OPTIONS`/`factorGroups()`/`factorSubs()`，不新增 API 与依赖。TDD 先 RED 后 GREEN；真实 Chromium 桌面 1280 与移动 375 共 64/64 项通过（三级选择、搜索/清空/空态、连续三次开关、Esc/遮罩/关闭按钮、焦点返回与 Tab 焦点锁、按钮与 YAML 一致、固定值、条件增删、AND/OR、零 JS error、零横向溢出）。目标 10 passed、相关 242 passed、全量 2474 passed + 5 skipped；证据 `.tmp/factor-picker-modal/`。已部署 ECS（仅 new.html + lab-theme.css，重启 qre-saas，未重启 worker，未部署测试/文档），备份 `/tmp/qre-factor-picker-pre-20261025-124220/`，SHA256 与公网 200/弹窗标记已核对。**未 commit、未 push**，等用户实机验收后由用户批准提交。

### 2026-10-25 QRE-NL-HOLDING-DEFAULT-001 IMPLEMENTED（待用户验收）

真实 NL 抽查发现模型漏 holding/编造 999，非因子别名错误。已按用户要求统一未说明期限 `max_holding_days: 0`（不限），明确期限保留，其他 YAML 原文不动。staging 已配置真实 NL 编译（现有 OpenAI 兼容配置，凭证不入仓）；MACD/RSI/BOLL/KDJ/MA 五例均编译成功、holding=0、canonical 正确，未创建回测。全量 2534 passed + 5 skipped；未 commit/push/ECS。

### 2026-10-25 QRE-GUI-FACTOR-REGISTRY-001 IMPLEMENTED（待用户验收）

单一因子语义来源已落地：`configs/factor_registry.json`（v1.0，895 字段条目 + market_fields/
tables/families/extra_aliases）+ 只读加载层 `gui/factor_registry.py` + 生成器
`scripts/gen_factor_registry.py`（规则生成 + 特殊人工维护）。canonical/YAML/回测/隐藏 select/
条件快照/策略还原零改动；`/api/saas/factors` 只增 `zh/canonical/price_basis/aliases`。
弹窗按钮/三栏/搜索中文名为主 + 价格口径可见 + canonical 悬停对照；搜索匹配中文名/canonical/
列名/全部别名。NL 解析四级：canonical 精确 → 归一化别名 → family+params → 同名多口径默认
close 并 notice（显式 typical_price/average_price 可选），其他歧义返回 candidates 不猜；
MACD 三输出不混淆（DIF=macd / DEA·信号线=macds / 柱=macdh）。`COMMON_FACTOR_TARGETS`
由注册表 core 25 条派生，Prompt 不注入全量别名。防漂移校验接入
`gen_factor_catalog_llm.py` 与 `sync_saas_metadata.py`（当前均「校验通过」）。覆盖
554/895（61.9%），341 列未维护（Alpha191/Alpha101/`_rank` 族/少量财务报告期），展示回退
canonical、不伪造中文名。TDD 四阶段 RED→GREEN；注册表 40 passed、向导 38、弹窗 13、
saas pages 74、组合回归 95、全量 2533 passed + 5 skipped。真实 Chromium 8091 桌面 1280
与移动 375 各 13 项通过，零 JS error、零横向溢出，证据 `.tmp/factor-registry/`。
`deploy/saas/metadata.json` 已本地重新导出（367052 bytes / 因子 902 项）。
**未 commit、未 push、未部署 ECS、未跑真实全量回测、未调用真实 LLM**，等用户验收。
待复核：族名未给参数按族默认周期处理并提示（MACD 12,26,9 为批准项，其余族为同口径延伸）。

### 2026-10-24 QRE-SAAS-ACCESS-FALLBACK-FINAL-REVIEW DONE

已覆盖公共无权卡、next 安全回跳、job/symbol/records 有限轮询与重试、showcase 公开只读及 `can_generate` 业务 404。最终补齐 job 请求/响应体超时与 epoch、symbol 暂停语义、交互监听幂等、showcase readonly 和 new expired 终态；提交检查仅扫描新增行并有正反回归。相关测试 228 passed，未运行真实全量回测或真实浏览器自动化；实机矩阵留待部署后人工验收。

### 2026-10-24 FRM 缺失收口

已修复并回填，不再属于待办。重要教训：所有关键小文件（FRM 等）必须显式设置回传优先级，不能依赖文件名字典序；全市场任务 20MB 上限会静默截断。本地产物 Windows 路径为 `\\wsl.localhost\Ubuntu-24.04\home\van\qre-outputs\gui-console\runs`；仓库 `outputs` 是指向 `/home/van/qre-outputs` 的软链接。

### 2026-10-25 QRE-SAAS-HELP-COPY-002 DONE

001 已回退。002 由 Kimi 完成：事件委托 + 单例提示框，动态节点无需 refresh；全面清理表单和结果页灰色备注。真实 Chromium 连续 3 次 hover、指标卡正文、移动 tap 与 375px 已验收；相关 230 passed，全量 2462 passed + 5 skipped，证据 `.tmp/help-copy-v2/`。已部署 ECS，`qre-saas` active；用户批准通过并允许本地 commit，不 push。

### 2026-10-25 QRE-SAAS-ACCESS-HARDENING-001 RELEASED

实现 `0799890` 已 commit/push 并部署 ECS。发布前全量复跑 2590 passed + 5 skipped；ECS 仅同步 app.py 与 cloud_schema.sql 注释并重启 qre-saas，未重启 worker、未跑真实回测。公网双游客会话 Cookie 独立且 Secure/HttpOnly/Lax，私有 74 匿名 401、verified 58 匿名 200、showcase 仅 58/66、Authing 302；备份 `/tmp/qre-access-hardening-pre-20261025-release/`，证据 `.tmp/access-hardening-production/`。真人 Authing 登录留用户实机验收。

### 2026-10-25 QRE-SAAS-FIRST-SUCCESS-UX-001 RELEASED

实现 `a84a9a3` 已 commit/push 并部署 ECS。发布前全量复跑 2629 passed + 5 skipped；ECS 备份 `/tmp/qre-first-success-ux-pre-20261025/` 后仅同步 app.py、new.html、job.html、wait-mask.js、lab-theme.css 并重启 qre-saas，未重启 worker、未跑真实回测。公网五文件 SHA256 与仓库一致，新运行态/取消/恢复/ARIA 标记齐全；58 verified 200、74 匿名 401、Authing 302。生产证据 `.tmp/first-success-ux-production/`。

### 2026-10-25 QRE-SAAS-RESULT-UNDERSTANDING RELEASED

实现 `9fd3b3d` 已 push 并部署 ECS。全量 2653 passed + 5 skipped；ECS 备份 `/tmp/qre-result-understanding-pre-20261025/`，公网 `/saas/help` 200、七锚点齐全、58 个股详情返回 data_until=2026-10-09、74 匿名 401，文件 SHA256 与仓库一致。生产证据 `.tmp/result-understanding-production/`。DeepSeek 生产配置保持 `deepseek-flash`。

## Current Phase

P3 数据治理盘点中：**QRE-DATA-CLEANUP-AUDIT 只读盘点完成，未清理任何文件/表/库**（2026-10-27；3 项高风险 + 7 项待用户确认）。当日 QRE-ECS-SSH-HARDENING 已生效待人工验收（root 直连已禁），QRE-FACTOR-ZH-COVERAGE 已部署待人工验收（341 列中文名全覆盖）。下一项：按用户对数据清理各项的决策逐项立项。游戏继续由用户在 WSL 本地试玩，优化反馈另列，不与主线提交混合。移动端与 App 端按用户要求暂时跳过（挂起）。

## Current Task

见 `14_LAUNCH_ROADMAP.md` §11。**2026-10-25 用户最新范围约束：不做任何压力测试、深度性能测试、硬件扩容或硬件相关推进，只做公网用户直观可见、可感知的产品体验。移动端、App 端与可访问性深化暂时挂起，不主动启动。** 当前顺序：
1. ~~P0-2 权限加固~~ 已发布 `0799890`。
2. ~~P1 首次成功路径首切片~~ 已发布 `a84a9a3`；NL A2/A3 仍仅作减少等待和重复编译的体验支撑，另行立项。
3. ~~结果理解、集中帮助、数据截止与费用口径说明~~ 已发布 `9fd3b3d`。
4. [挂起] 移动端、App 端与可访问性深化（用户 2026-10-25 明确暂时跳过）。
5. ~~默认私有的可撤销只读分享~~ 已发布 `08b4a27`；~~经典策略及结果操作 UI 精修~~ 已验收发布 `e6f4f77`。
6. ~~NL A2 持久限频与 A3 编译缓存（含 9090 管理台同步）~~ 已验收发布（2026-10-26；发布前全量 2753 passed + 6 skipped）。
7. **公测运营反馈与关键浏览器自动化，依据真实用户反馈继续修正公网体验。**
8. 容量实测、磁盘/备份演练、深度性能、硬件扩容和整体上云全部暂停，仅保留在长期 backlog；第四入口外部 AI Agent API 仍排最后。

DATA-REBUILT-2026-10-11 **数据侧已全部完成**（2026-10-12 10:45 链条收官）：
- 分钟线入库 `public.stock_minute_1m` 4313 天全量（TimescaleDB 压缩已开）；WSL 侧 /home/van/mindata CSV（324G）待用户确认后删除
- stock_daily 已换名为原始价（旧表 `stock_daily_qfq_legacy` 留作回滚，验收后删）
- 因子 10 表全历史重算 5853 只零失败；alpha191 全量 191 因子 1608 万行
- 抽查通过：000001.SZ sma_20 与手工 close×adj_factor 一致；920195.BJ MACD 已修复全期无空值
- alpha149/181/182 "benchmark missing" 告警系误报（000300.SH 数据完整），实测覆盖率正常，无需补救
- **坑（已修复）**：表重建 RENAME 后 GRANT 不随迁 → qre_worker_ro 失 stock_daily SELECT 致 job 56 失败；已重新授权
- **剩余**：小样本回测对账验收（用户侧跑一次即可）→ quant_ts / indicators_tushare 两仓库 commit（代码已改完待提交）

SAAS-SYMBOL-2026-10-12（已部署 ECS，commit 93cb0eb + de3cc23）：
- 个股级 FRM 模块（risk 节随详情产物，VaR/ES/EWMA波动/状态/夏普/压力测试）
- 个股详情按需生成链路（kind=symbol_detail 轻量任务，幂等，产物落父 job 目录）
- 板块/标签榜单列头排序；FRM 修复 run 级回传（risk_report.json 登记 artifacts）
- NaN→null 序列化修复（前端 JSON.parse 卡死根因）

## Current Owner

KIMI_CODE (sole development agent; user is final approver)

## Current Task

详见上方 Current Phase（2026-10-12 已更新）。以下为历史任务存档：

**（存档）DATA-REBUILT-2026-10-11 实施步骤**：
1. **分钟线入库**（后台）：`quant_ts/import_minute_csv.py` 6 worker 把 /home/van/mindata（2009→2026，4313 天，324GB CSV，原始价）入库 `public.stock_minute_1m`（hypertable 7天chunk，量/额已换算手/千元），审计表 `stock_minute_1m_audit` 幂等断点续跑。预计 3-4 小时。
2. **方案A 日线重建**（后台）：`quant_ts/rebuild_daily_raw.py` 按 trade_date 拉 pro.daily 原始价+adj_factor 建影子表 `public.stock_daily_raw`（4372 天，含 2009 扩展段），预计约 2 小时。**验收后人工换名**（SQL 在脚本尾注释）。
3. **代码已改未生效（flag 门控，默认旧行为）**：
   - quant_ts `handlers/daily_handler.py`：fetch_data 弃 qfq 改 pro.daily 原始价（fetch_snapshot 本就是原始价——混合锚点根因）
   - indicators `core/db_manager.py`：`_adjust_prices`（IND_PRICE_BASIS=raw 激活，价格列×adj_factor）
   - indicators `alpha191/panel_loader.py`：同样 flag 门控复权
   - QRE `data/settings.py` + `data/postgres.py`：`price_basis`/QRE_PRICE_BASIS=raw 时 load_daily_bars 复权并携带 raw_open/raw_pre_close
   - QRE `portfolio/{shared,single_symbol,single_symbol_vectorized}.py`：涨跌停判定优先用 raw_open/raw_pre_close（交易所规则必须原始价）
   - QRE `gui/lab_result.py`：区间收益 ×adj_factor；K线展示锚定最新价
   - 验证：QRE 测试 2330 passed 零回归
4. **换名后待办**：systemd 各服务加 IND_PRICE_BASIS=raw / QRE_PRICE_BASIS=raw 环境变量并重启 → 因子 11 表全量重算 → 小样本回测对账 → ECS 同步。

上一任务：QRE-SAAS-SMOKE-INCIDENT (DONE 实现完成、**未 commit 待用户批准** — CR-2026-10-11 job 54 smoke
全市场超时事故四 bug：①apply_precheck 空 codes 按 run_id seed 随机抽样不再放行全市场 +
worker smoke 跳过全量后处理；②max_holding_days 0/null=不限（校验/编译/三引擎执行层全链）
顺带 risk.*_pct=0=不启用；③心跳连续失败 3 次判 lease 丢失终止子进程释放槽位；
④build_symbol_detail_files O(n²) 改一次解析逐股复用；测试 +9，`-k saas` 238 passed 零回归；
commit 批准后 push+ECS 部署+重启本机 qre-saas-worker，无 DB 迁移)

上一任务：QRE-NL-FACTOR-PIPELINE (DONE 实现完成、**未 commit 待用户批准** — CR-2026-10-09 NL 编译
因子名四层防线：真实目录快照注入 prompt（configs/factor_catalog_llm.txt + gen 脚本）/
别名字典（factor_aliases.json + auto_fix_column 第 0 层）/compile_nl 修复回路
（回喂最多 2 次，fix_attempts 透出）/兜底报错补申请新因子指引；测试 +12 全绿含
macd_signal→macds 精确案例；顺手修信号测试日期 flake；`-k saas` 237 passed 零回归；
commit 批准后再 push+ECS 部署（快照入仓库即生效，无 DB 迁移）；2026-10-10 已部署 ff0e39e + 生产实测 hotfix（平铺目录 + 快照 lookup 回退）另 commit)

上一任务：QRE-SHARED-COST-BREAKDOWN (DONE 已部署 — 交易磨损卡佣金/印花税 0 值 bug：
shared.py 四路径改 calculate_cost_breakdown + lot 级组件分摊 + _trade_row 补 6 拆分列
（键名同 vectorized）+ full_market_report shared_cash 补读聚合；存量不回填；
真库实测 fees_summary 佣金 70/印花税 32.88/过户费 1.31（修复前为 0）；
`-k saas` 237 passed + portfolio 族 482 passed 零回归；06+CR 已登记；
站立批准有效 → commit+push+ECS 部署+重启本机 qre-saas-worker)

上一任务：QRE-SAAS-RESULT-ACTIONS (DONE 已部署 — CR-2026-10-05 结果页显式入库+信号入口：
核心语义=没超额收益的策略不进策略库；jobs FK 约束下用 strategies.in_library 旗标
（提交建行不入库，显式保存/建 watch 才入库；存量一次性 backfill true）；
结果页末尾「下一步」卡（保存三态 + 信号面板三 scope）；游客整卡隐藏；
/api/results/<id>/summary 补 strategy_id（轮询走它）；测试 +2 + 断言 4，
`-k saas` 237 passed 零回归，staging 双端实测通过；站立批准有效 → commit+push+
ECS 部署+手工 apply in_library 列)

上一任务：QRE-SAAS-TIER-BETA-RELAX (DONE 已部署 — 内测期两层权限调整（用户 2026-10-05 拍板）：
游客 10 只随机补齐（云端 codes_auto_fill 标记 + worker fill_guest_codes）/近 10 年/
随机 N≤10，每日 1 次与次日清空不变；member/paid 三值全 0 不限；tier_policies 种子
不随代码更新的运维坑登记 19 号文档；测试重写+worker +4，`-k saas` 235 passed 零回归；
staging 8092（bypass=0 游客态）双端实测通过；已 push（4b1c083）+ ECS 部署 +
生产库 tier_policies 三行 UPDATE 验证 + 生产游客探针 job 43（3 自选+补齐，10 年区间）
completed、8 只不同股票成交证明补齐执行；本机 qre-saas-worker 已重启加载新 runner)

## 挂起 backlog（用户确认知悉，非进行中）

1. **深度性能优化**（用户指示"放最后"）：回测详情缓存已做过一轮；剩余为更深的
   引擎/前端性能项 + 引擎压力测试（每小时可处理多少全期全量回测/并发上限实测）。
2. **信号监控「板块」范围二级选择 UI**：当前监控范围支持 最近回测快照/全A/自定义，
   板块名单选择器未做（spec 留待细化项）。
3. **重播已验证边界**（非缺陷，首次真实场景出现时再处理）：全市场任务「同日几十只
   入场」聚合展开、orders 明细事件源路径（现走 round trips 兜底）、多因子副图页。
4. **付费体系**：信号监控 scan_enabled / max_watches 已入 tier_policies 占位；
   积分制 vs 会员制未定（用户明确暂缓）。
5. **分时策略回测**：依赖分时数据源选型（用户曾寻找稳定便宜的 A 股分时数据源，未决）。
6. **小程序/APP 端**：移动 web 适配已完成（2026-10-04）；原生端为远景项。

上一任务：QRE-SAAS-REPLAY-LAYOUT-FIX (DONE — 重播速度档换行 bug 系统性调试：根因=base.html:56
全局 select{width:100%} 使 .rp-sel 恒独占整行（五档宽度探针 width=bar 全宽实证，
与视口无关）；修复=.rp-sel 显式宽度+36px 等高 + 控制条两语义分组
（.rp-group-main 播放/单步/速度 nowrap 恒同排 / .rp-group-aux 允许折行）+
去除重复「起始日」label；同一探针五档宽度中心 y 差 0px 前后对照证明修好；
`-k saas` 235 passed；已部署 ECS，生产 asset_v 缓存破除确保用户端自动拿到新版）

上一任务：QRE-SAAS-WAIT-MASK + QRE-SAAS-REPLAY-LAYOUT (DONE — ①长等待遮罩组件 wait-mask.js
（禁 ESC/背板/全锁、z-95、护栏弹层级冲突已处理）+ new.html 生成策略与运行回测两段式
接入（「继续等待/后台运行」分流，踩坑 keepMask 短路已修）；②重播布局：倍速与播放
同排、进度条移至图表正下方（.rp-slider-row，两端生效）；staging 锁定探针/两段式
临时 worker 真执行双路径/布局断言/移动 375 全过，`-k saas` 235 passed 零回归；
awaiting git approval（站立批准有效）→ 部署 ECS)

上一任务：QRE-SAAS-REPLAY-POLISH (DONE — 重播组件两项优化（用户批准）：①接管模式——replay.js
opts.chartEl + destroy(keepDom)，symbol/job 删独立重播卡接管原 K线/收益曲线容器，
退出内存重建静态+缩放/基准条/区间卡恢复（踩坑 classList.add 链式抛错已修）；
②控制条打磨——SVG 图标+文字标签、cursor/hover/:focus-visible 紫环、transition 0.2s、
prefers-reduced-motion 降级、36px 等高 8px 网格；staging 单容器 DOM 断言/退出还原/
末帧 0.59% 强一致/UI 探针/reduced-motion 仿真/移动 375 全过，`-k saas` 235 passed；
awaiting git approval（站立批准有效）→ 部署 ECS)

上一任务：QRE-SAAS-REPLAY-S2 (DONE — CR-2026-10-04 切片2 K线级重播：replay.js 向后兼容扩展
（series type/extra 透传、ev.price 定位、initialCursor/height、yAxes pct:false 修全轴%
bug）；symbol.html #box-kreplay——K线/量/因子副图逐日推进、侧边信息卡（OHLC/因子/
持仓/浮动盈亏·毛随帧跳动/已实现累计）、默认近 2 年起播；staging 全链路实测——
浮动盈亏 −18.00==手算、末帧已实现 587.45==静态 total_pnl、切片1 回归 0.59% 不变、
移动 375 零横滚零报错；模板断言 +5，`-k saas` 235 passed 零回归；
awaiting git approval（站立批准有效）→ 部署 ECS)

上一任务：QRE-SAAS-REPLAY-S1 (DONE — CR-2026-10-04 切片1 策略级回测重播+可复用重播引擎组件：
static/replay.js（core 纯逻辑+attach UI：播放/单步/速度档/日历起始日/拖拽/空仓快进，
[0,cursor] 截断渲染+rAF 节流）+ lab-theme.css .rp-* 样式族；job.html #box-replay——
曲线逐日生长/事件流弹入聚合/8 卡指标随帧重算/「信」T 与「入出」T+1 相隔呈现；
staging 全操作链路实测 + **末帧强一致性断言（重播累计收益==静态总收益）** +
core 探针/日历联动/事件流 16 行/桌面+375 零横滚零报错；模板断言 +5，
`-k saas` 235 passed 零回归；awaiting git approval（站立批准有效）→ 部署 ECS；
切片2（symbol K线级）留待后续，组件已全参数化)

上一任务：QRE-SAAS-SIGNAL-CONSOLIDATE (DONE — 模块二 UX 收编（用户拍板：信号集成进「我的策略库」，
不做独立栏目）：顶栏「信号」项移除、未读红点改挂「个人信息」导航；策略列表 API 聚合
watch/latest_signals/signal_unread（两查无 N+1，最近信号日口径=max(trade_date) 当日
entry/exit 计数）；策略库行加监控徽标/最近信号摘要/未读红点 + 卡标题「查看全部信号 →」；
详情页加「该策略信号记录」分页区（进入即 mark-read）；/saas/signals 保留不进主导航；
测试 +2，`-k saas` 235 passed 零回归；staging 桌面+375 红点闭环与三态实测零报错；
awaiting git approval（站立批准有效）→ 部署 ECS)

上一任务：QRE-SAAS-SIGNAL-CENTER (DONE — CR-2026-10-04 模块二 策略信号监控+站内信号中心：
新表 strategy_watches/signal_events + users.signals_last_read_at + tier_policies
scan_enabled/max_watches（懒自愈+cloud_schema 同步）；用户侧 watch CRUD（默认
last_run_universe 快照/上限 403/scan 关闭 403/他人 404）+ signals 筛选分页 +
unread-count/mark-read；worker 侧 watches 下发 + signals 幂等回传；扫描脚本
deploy/saas/signal_scan.py（复用 evaluate_expression_signal，按股分组求值防 shift
跨股，挂 qre-refresh ExecStartPost=-）；strategy.html 监控卡做实 + 新页 /saas/signals
信号中心 + 顶栏「信号」红点（信号中心页跳过查询防竞态）；测试 +15，staging 全链路
实测（watch→回传→红点→mark-read 灭点）；awaiting git approval（站立批准有效）→
ECS 新表手工 apply + 生产扫描实跑)

上一任务：QRE-SAAS-STRATEGY-ASSETS (DONE — CR-2026-10-04 模块一 策略库→策略资产：strategies 加
entry_mode/wizard_state（懒自愈+存量推断+06 决策）；保存与 job 提交链路落模式与向导快照；
新页 /saas/strategies/<id> 三模式源文件还原（nl 重编译/wizard 快照+跳向导编辑/yaml 编辑）+
操作区+历史回测表+模块二占位注释；策略库行入口标签+详情链接；new.html 回填按
entry_mode/mode 还原入口并修 staging bypass 回填失效；测试 +10，`-k saas` 218 passed 零回归，
Playwright 桌面+移动截图零报错、向导回填逐键实测正确；awaiting git approval（站立批准有效）
→ 部署 ECS 需手工 apply strategies 新列)

上一任务：QRE-SAAS-MOBILE-ADAPT (DONE — 移动端 web UI 适配：Playwright 375×812 逐页审计
（records/job/symbol 三页页级横滚，根因=表格溢出/长 chip nowrap/磨损块固定宽）→
修复全集中在 base.html 新增 @media(max-width:768px) 规则块（表格块级横滚、chip 折行、
触达 44px、输入 16px/44px 防 iOS 放大、磨损块 2 列+grid 三段）；踩坑 lab-theme.css
后加载压掉同优先级覆盖 → .chart-box 前缀，登记 12 号新 §10；全页零横滚零 JS 报错 +
移动端交互冒烟（三入口/日历/提交流水线）通过 + 桌面 1280px 回归无破坏；
`-k saas` 208 passed 零回归；awaiting git approval（站立批准有效）→ 部署 ECS 后
公网 375px 复测)

上一任务：QRE-SAAS-R3-SLICE2 (DONE 已部署 — R3 切片2 资源调配封装（方案 C=A+B 混合，用户批准）：新表
worker_configs（worker_id 主键/期望四值/version+1/updated_by，懒自愈+cloud_schema 同步）；
status 响应回带 desired_config，worker _check_desired_config 比对记日志（同 version
一次/恢复一致记「已生效」）；console Worker 卡「当前 vs 期望」高亮 + 可复制
worker-tune.sh 命令 + 设为期望表单（POST /api/saas/console/worker-config admin 门禁）；
deploy/saas/worker-tune.sh sed 更新 /etc env+备份+重启 qre-saas-worker（本机 tmp 实测）；
测试 +11（saas 7 + worker 4），`-k saas` 207 passed 零回归，闭环冒烟通过；
awaiting git approval（站立批准有效）；部署：ECS 首次手工建 worker_configs 表)

上一任务：QRE-WORKER-CONSOLIDATION (DONE — worker 单例收敛：R2 调试期用户级 qre-worker(home-pc)
与系统级 qre-saas-worker(wsl-home-pc) 双跑，收敛为唯一系统级 qre-saas-worker；
/etc env 并入槽位/闸门/代理置空/QRE_MARKET_DB_URL 新密码；MemoryMax 16G→26G；
用户级 unit/env 退役 *.retired；ECS workers 表 home-pc 僵尸行已清；
收敛后 smoke job#35 completed(attempts=1) 端到端验证通过；docs 04/05/16 已同步；
awaiting git approval（本会话用户已站立批准 commit+push）)

上一任务：QRE-SAAS-R3-SLICE1 (DONE 已部署 — worker 实时状态上报 + 管理台「Worker 资源」卡)

上一任务：QRE-CALENDAR-YEAR-PICKER (DONE — 共享日历组件年→月→日钻取：点 .cal-title 标题上钻年份九宫格（12 年/页 ±12 年翻页）→月份视图→日视图，Esc 逐级返回/关闭；新增可选 opts.minDate 下界，年/月超界格子置灰禁点，maxDate 禁未来与「数据截至」页脚不变，调用方零改动兼容；.cal-cell.sel 紫底与选中日一致；仅改共享 lab-ui.js + lab-theme.css，lab/SaaS 模板零改动两端同步升级；全量 2212 passed + 4 skipped 零回归（复跑确认）；staging 8091 Playwright 三视图/禁未来/选值/Esc 实测零 JS 报错；12 号文档 §3.7+变更记录已登记；未 commit 未部署；awaiting git approval)

上一任务：QRE-SAAS-EXPOSURE-METRICS (DONE — 区间信息卡加持仓暴露度/持仓期年化两张随滑块联动卡：round trips entry/exit 展开逐日持仓掩码（同日重叠去重），暴露度=持仓日数/区间日数，持仓期年化=(1+区间收益)^(252/持仓天数)−1，无持仓显示「—」口径入 title；#range-strip 改 auto-fit minmax(130px,1fr)；job.html/symbol.html 同步，lab 侧零改动；全量 2212 passed + 4 skipped 零回归；staging 8097 宽+窄屏 Playwright 探针实测联动与数值正确、零 JS 报错；12 号文档已登记；未 commit 未部署；awaiting git approval)

上一任务：QRE-SAAS-DETAIL-CARD-UI (DONE — 公网详情页卡片 UI 四项验收修改：区间五卡 repeat(5,1fr) 整行均分、job.html 交易磨损+FRM 移到收益曲线后、symbol.html 顶部 7 卡 auto-fit 舒展布局、总结性卡片统一 --tint 淡紫底；仅改 saas/templates 的 job.html/base.html，lab 侧零改动；全量 2212 passed + 4 skipped 零回归；staging 8097 宽+窄屏 Playwright 截图验证零 JS 报错；12 号文档变更记录已登记；未 commit 未部署；awaiting git approval)

上一任务：QRE-SAAS-SYMBOL-UX-SHARED-FIX (DONE — shared 模式 per-symbol 产物缺陷修复：runner._enrich_shared_symbol_detail 从任务级产物补齐 orders/failed_orders/wear/单票净值；job 21 存量产物已重算覆盖 ECS；公网 demo01 job 23 全链路验证全模块渲染；测试 +5 全量 2212 passed + 4 skipped 零回归；已 scp 临时部署；awaiting git approval)

上一任务：QRE-AUTH-MEMBERSHIP (DONE — Authing OIDC 登录接入 A2-A6：schema 加 authing_id/avatar_url/member_*、新 authing.py 换票+JWKS 验签+自动建档+绑定旧账号、login.html 托管页主入口+邮箱密码折叠降级、测试 +22 全量 2207 passed + 4 skipped 零回归；env 已写 ECS/本地 0600、ECS venv 依赖已装；代码未部署；awaiting git approval + Authing 控制台回调白名单确认)

2026-09-27：细节见 04_TASK_HANDOFF.md 与 05_PROGRESS.md 同名条目。要点：
授权码+托管登录页流程（替代 §6 原 Guard 方案，已注记）；/saas/login/authing 302 →
/saas/login/callback 验签建档发本地 session；POST /api/saas/auth/bind 迁移旧账号。
**遗留用户操作**：Authing 控制台「登录回调 URL」白名单需含
https://www.aguhuice.com/saas/login/callback（实测报 redirect_uri_mismatch）；
部署待办：commit 批准后 ECS git pull + psql apply cloud_schema.sql + restart qre-saas。

上一任务：QRE-SAAS-FEEDBACK-FACTOR-REQ (DONE — 内测意见反馈页 + 申请新因子页 + 缺因子拦截跳转 + 全站统一侧边栏；全量 2185 passed + 4 skipped 零回归；仅本地+staging 验证未部署 ECS；awaiting git approval)

2026-09-27：细节见 04_TASK_HANDOFF.md 与 05_PROGRESS.md 同名条目。要点：
base.html 新增 .sidenav 侧边栏（意见反馈 / 申请新因子两入口，全页面自动获得）；
新表 feedback（仅登录用户提交，日 20 条上限，决策见 06）+ console「反馈」tab
（只读）；新页 /saas/factor-request（factor_requests 幂等补 formula/purpose 列）；
new.html 缺因子弹层改「当前数据库中不含此因子」+ 跳转申请页按钮（预填），
向导/YAML 提交前 unknownYamlFactors 兜底校验。测试 +21
（tests/test_saas_feedback.py）。未 commit、未部署 ECS（schema 需先 apply）。

上一任务：QRE-SAAS-LARGE-UNIVERSE-GUARD (DONE — 公网大范围板块/全市场提交耗时护栏，阈值口径同 lab 版 3000；全量测试零回归；仅本地+staging 验证未部署 ECS；awaiting git approval)

2026-09-27：细节见 04_TASK_HANDOFF.md 与 05_PROGRESS.md 同名条目。要点：
全部 A 股计数补为元数据字段 all_a_count（universe.py 新 all_a_count() =
reference.stock_basic 行数；sync_saas_metadata.py 生成逻辑更新，metadata.json
已重生成 5531 只）；/api/saas/universes 双路径透出（缺失降级 None）；
new.html 流水线第③步提交前按 LARGE_UNIVERSE_THRESHOLD=3000 判定，
超阈弹 #big-univ-modal（规范 .modal-mask 组件）说明预计股票数与耗时，
确认才提交。lab 侧零改动。测试 +3，全量零回归。未 commit。

上一任务：QRE-SAAS-SYMBOL-UX (DONE — 股票代码规范化+显示脱敏、超额收益 vs 持有不动修复、worker per-symbol 产物回传打通公网个股详情、板块弹层列补齐+点击跳转；已 rsync 临时部署 ECS 并公网验证；全量测试零回归；awaiting git approval)

2026-09-27：四项改动（细节见 04_TASK_HANDOFF.md 与 05_PROGRESS.md 同名条目）。
要点：新 gui/saas/symbol_norm.py；worker runner 新增 _fill_excess_return +
build_symbol_detail_files（_symbol_details/<ts_code>.json.gz 随 result/files 上传，
15MB 截断）；ECS api_result_symbol_detail 优先读上传 gzip；saas 模板
base/job/symbol/symbols/new 五处渲染层改动。顺手修 ECS workers 表缺授权导致的
claim 500 生产事故（已 GRANT）。测试 +31（tests/test_saas_symbol_ux.py），
test_gui_saas.py 一处断言更新。未 commit。

上一任务：QRE-SAAS-ADMIN-TUNNEL + QRE-SAAS-UI-ALIGN-FIX (DONE — 管理台撤公网改 SSH 隧道 + PG 每日备份 ECS→本地 + 公网顶栏/入口卡选中态/回测区间日历对齐 lab 版并已部署；全量 2130 零回归；awaiting git approval)

2026-09-27（方案 A，用户拍板）：nginx 对 /saas/console 与 /api/saas/console/* return 404
（仓库 deploy/landing/nginx-aguhuice.conf 同步线上）；base.html 删顶栏管理台入口注入
（断言反转，注意注释含 "/admin" 子串会撞禁链）；新增 deploy/saas/admin-tunnel.sh
（ssh -N -L 9090:127.0.0.1:8090）与 deploy/saas/pull-ecs-backup.sh；ECS cron 03:17
pg_dump 留 7 天 + 本地 cron 04:23 scp 拉取留 7 份，两端验证落地。决策入 06 日志，
运维速查入 16 号文档第 5 节。同日追加 UI-ALIGN-FIX：base.html 覆盖块对齐 lab 版
顶栏/选中态/日历（探针提取计算样式，禁用字「lab 版」代称），rsync gui/ 部署后公网
管理台入口消失、console 404 保持。未 commit。

上一任务：QRE-SAAS-ADMIN-E1E3 (DONE — SaaS 后台管理三件套：/saas/console 总览+用户/因子审核+worker 运维；users+role/status、workers 表；测试 +12 全量 2130 零回归；awaiting git approval)

2026-09-27：按 15 号文档 E 阶段落地 SaaS 管理后台（本地开发不部署）。users 加
role/status 幂等迁移、新 workers 心跳表；_require_admin 门禁；/api/saas/console/*
八端点（overview/users tier+status/factor-requests review/workers/jobs retry+cancel）；
console.html 五 tab 页面遵守 12 号设计系统；顶栏管理台入口仅 is_admin 注入。
前缀弃 /admin 改 /console（禁链纪律含注释），E3 指令下发/家里 PG 状态卡裁剪留后续，
决策入 06 日志。未 commit。
上一任务：QRE-UI-DESIGN-SYSTEM-DOC (DONE — 纯文档：12_UI_STYLE_GUIDE.md 重写为完整设计系统 25.3KB，每条规范标注源码 文件:行号；8081 lab 代码零改动；check-progress-docs.sh 通过；awaiting git approval)

2026-09-27：应用户要求把 8081 UI 设计知识从源码蒸馏进文档（根因：UI 对齐工作反复重读源码烧 token）。通读 lab-theme.css/lab-ui.js/lab.html/lab_result.html/lab_symbols.html/lab_symbol.html + SaaS base.html 复刻方式后重写 12 号文档：新增文件地图、36px 行内控件等高硬规则、ECharts 图表约定（纠正初版过时的 SVG 手绘描述）、treemap 三档显隐与 zr.off 陷阱、SaaS 复刻约定、禁链含注释教训。文档头部加「新页面开发前必读、改动规范需用户批准」。未 commit。

上一任务：QRE-LAB-UI-LANDING-R6 (DONE — OOM 限额 2G→8G + 僵尸 run 自愈 + 重提 5 年全量回测；awaiting git approval)

2026-09-08（R2 纠偏，用户驳回 R1 适配改写）：以 synthesis.html 为唯一真相源 1:1 移植——lab-theme.css=设计稿 CSS 全量+母板类映射，模板区块/类名逐段对齐，数据全走真实 API（fees_summary/symbols 路由沿用 R1 新增），echarts 图按规则 4 保留但配色/区间卡/tooltip/三级显隐对齐设计稿。测试 2067+4 绿。R1 细节（已部分被 R2 覆盖）：把已定稿设计稿 synthesis.html（docs/agent/12_UI_STYLE_GUIDE.md 为其规范）
原位落地 8081 lab 版（qre-gui-lab），8080 管理台零改动（git diff 仅 lab_* 模板 +
gui/lab_result.py + lab 两个测试文件 + 新增 lab-theme.css/lab-ui.js/lab_symbols.html）。
新建策略页：三入口并列卡 + PCB 排线（static/lab-ui.js）、预览栏（#strategy-yaml
迁入参数区之后成唯一 YAML 真相源 + 参数合并行 + 复制）、策略 ID 公共项
（param-sname，提交时 applyNameToYaml 写入 name；用户手改后不再自动覆盖）、
日历选择器（LabUI.attachCalendar，最大可选日 = /api/admin/refresh 的
state.last_data_date，禁今天及以后防未来函数）、唯一「运行回测」流水线
（①/api/validate 含 ID 校验 → ②saveToSandbox+smoke+waitForCheck → ③/api/run
沿用原参数 payload 与 >3000 只护栏；后端零改动；失败红字停留定位）。
回测记录：「股票数量」列 + 状态徽章 + 删除改二次确认弹层（API 不变）。
策略详情页：模块顺序 概述→收益曲线→交易磨损（新 box-fees，chart-data 新增
fees_summary：round_trips.csv 真实费用列聚合，缺失则整块隐藏）→FRM→归因热力图
→「查看个股回测明细 →」大入口卡；dataZoom 区间卡重算 rAF 节流；echarts 配色换
淡紫规范（策略 #6750A4 / 基准虚线 #8B7FBE / 直方图 #B7A6E8，红绿只给涨跌）。
新页 /lab/runs/<id>/symbols（lab_symbols.html + lab_result.py 新路由）：归因 A 层
聚合成全量个股表，点列头排序、搜索框模糊过滤、完整代码回车直跳个股详情。
个股详情页：顺序 概述→收益曲线（补区间卡五卡 + 滑块 rAF 重算）→交易磨损（该股
orders/trades 聚合）→K线→交易明细→下单记录；配色同步规范。
可见文案纪律：「沙箱/晋升」仍禁止；「冒烟测试：单股票 × 短期区间」为本轮用户
批准的流水线文案（test_gui_lab 去术语断言同步放行冒烟一词）。
测试：lab 两测试文件更新断言 + 3 新用例（fees 聚合、symbols 页、symbol 页结构）；
lab 65 全绿；全量 `pytest tests/ -q` → **2067 passed + 4 skipped**（2065 + 2 净增）
零回归。验证：restart qre-gui-lab 后 /、结果页、symbols、symbol、两个静态文件、
chart-data 全 200；chart-data.fees_summary 真值（18,346 笔，佣金 133.05 万 +
印花税 111.22 万 + 过户费 4.44 万 = 总磨损 248.70 万，毛收益 1,348.69 万）。
未 git commit，等用户审批（commit message 需先出示）。
上一任务：QRE-WORKER-ARTIFACT-PERSIST (DONE — 2065 tests green；awaiting git approval)

2026-09-08 QRE-UI-STYLE-GUIDE（规范文档 + 性能审计已 commit：127200b）。

2026-09-07（用户决策）：**8081 = SaaS staging（预发），ECS aguhuice.com = 生产**。
发布流程约定：改动 → 8081 验证 → 用户验收 → 部署 ECS。
8081 服务（qre-gui-lab，沿用服务名）ExecStart 已切换为 `qre saas --port 8081`
（lab*.py 代码保留在仓库，仅不再起服务；8080 qre-gui 不动）。环境变量在
`.env.saas-staging`（0600，gitignore .env.* 覆盖）：SAAS_DB_URL=本地库
aguhuice_local、SAAS_AUTH_CHANNEL=stub + SAAS_STUB_LOG + SAAS_STUB_ECHO=1
（staging 专用，生产严禁）。新系统服务 qre-saas-worker（轮询 8081，5s，
只读账号连本地大库）。新 `qre saas` CLI 子命令。端到端已验证：
dev_code 登录 → smoke job → worker done（65s）。全量 2054+4 绿。
未 git commit。
上一任务：QRE-SAAS-007 (DONE — 2052 tests green + 4 skipped；awaiting git approval)

2026-09-05: NL 编译链路因子名自动纠错层（用户直接指派；8081 gui/lab*.py
冻结页零改动，改动全在 8080/8081 共用的引擎/编译器侧）。痛点：DeepSeek
编造库中不存在的因子列名（rsi14/MACD 等），YAML 因缺因子失败、用户
只见红错。新 `gui/factor_correction.py` 纯函数层（零 DB 零 IO）：
auto_fix_column 保守三规则——归一化（小写+去下划线）等价 / 唯一候选
编辑距离 1 且次优差距 ≥3 / 唯一前缀（macd 系列多列并列则不纠正给候选）；
suggest_similar_columns Top-5；correct_factor_fields（同表候选优先、
同表空跨 8 个标准因子表兜底、列名对表写错直接换表，就地改写 target，
alias 与信号表达式不动）；COMMON_FACTOR_TARGETS 18 条常用已落库列。
compile_nl 在 missing_factors 判定前先纠错：全纠正成功重写 YAML 正常
返回（warnings 标「已自动纠正 X→Y」+ corrections 字段）；仍有未解决项
照旧入补因子队列，error 改 actionable（Top-5 候选 + 常用因子清单 +
suggestions 字段）。build_system_prompt 注入「严禁编造因子名」硬约束 +
常用已落库列。strategy_lab_routes 手工 YAML 通道（/api/strategies/create
mode=manual）同逻辑生效。测试 tests/test_gui_factor_correction.py +17。
未 git commit。
上一任务：QRE-GUI-POOL-MOM-007 (DONE — 1943 tests green + 4 skipped；awaiting git approval)

2026-09-04: 「聚类动量」页 v7 前端渲染性能（用户反馈卡顿，排查确认
瓶颈纯在前端 DOM：concept 1066 行 × 20 列 ≈ 2.1 万单元格 + 首列
sticky 重绘）。纯前端优化，API/数据/pool_momentum.py 零改动：
①默认 Top/Bottom 50 截断（MOM_EDGE_N=50 + momShowAll，.mom-gap 行
「显示全部 N 行」/「收起」按钮）；②精简列模式不再输出 mom-col-x
td/th（原 display:none 删除，展开更多列时才渲染）；③CSS 行级
content-visibility: auto + contain-intrinsic-size；④首列 sticky 仅
展开模式启用（.mom-scroll.mom-sticky）；⑤展开/收起只重渲本分区
（renderMomentumTable(poolType)），排序两表共享键仍同刷。单元格数
21,656 → 默认 ≈1,091（−95%）。改动 admin.html + style.css +
tests/test_gui_pool_momentum.py（+1，79 总；v5 断言同步删
mom-compact、加 v7 标记）。qre-gui 已重启 active；curl /admin 200
含新标记，overview API 200（988KB/0.12s）。未 git commit。
上一任务：QRE-GUI-POOL-MOM-006 (DONE — 1942 tests green + 4 skipped；awaiting git approval)

2026-09-04: 「聚类动量」页 v5 榜单可读性（用户反馈两 UI 问题）。
①concept 榜单 17+ 列横向溢出 → momTable 包 .mom-scroll 横向滚动 +
首列池名 sticky（热力行 background:inherit，行仅 heat 非空才输出
style）+ 默认精简列（池名/股票数/当前窗口 fwd/速度/加速度/共振/
⚠回避/事后×3），扩展列标 mom-col-x、.mom-compact 隐藏，
「#btn-mom-cols 展开更多列」开关切全量列。②点池名详情不再落页面
底部 → 删底部 data-section="mom-detail" 折叠区，新 #mom-detail-panel
固定于 #mom-summary 之下、榜单之上（标题 + 关闭按钮 + scrollIntoView，
点其他池原地替换）；成员明细 .mom-members-scroll 限高 420px 内部滚动
（表头 sticky 沿用全局）。改动集中 admin.html + style.css +
tests/test_gui_pool_momentum.py（+2，78 总）；pool_momentum.py 零改动。
qre-gui 已重启 active；curl /admin 200 含新标记，overview（真库
2026-09-03：concept 1066/state 14）与 detail API 200。未 git commit。
上一任务：QRE-GUI-POOL-MOM-005 (DONE — 1940 tests green + 4 skipped；awaiting git approval)

2026-09-02: 「聚类动量」页 v4 底部减速回避名单（M7 全历史结论：
fwd_ret_3 最弱 Bottom10 未来 3-5 日继续跑输约 0.2%/日，NW t=−3.86，
FDR q=0.001，20 日后消失；顶部信号全部无效）。纯函数
compute_bottom_avoid（组内最低 10 个标 avoid，None 与 n_stocks<10
剔除）+ avoid_list；overview payload 加 avoid 三键；榜单行「⚠ 回避」
徽章（白底红框区别于热力背景，title 注依据）+ 顶部 #mom-avoid 汇总卡
（点击跳详情）+ 声明卡补「顶部无选股价值，主要价值=底部回避名单」。
历史回看按选中日截面 point-in-time。测试 +11（76 总）。qre-gui 已重启
active；真库 2026-08-31 concept 回避居首「申万L3:疫苗」−5.73%，state
14 有效池取最低 10（跳空:低开 −2.35% 居首）。未 git commit。
上一任务：QRE-GUI-POOL-MOM-004 (DONE — 1929 tests green + 4 skipped；awaiting git approval)

2026-09-01: 「聚类动量」页 v3 历史回看。overview 加 trade_date 参 + fwd
可选日期下拉（249 日，point-in-time 榜单）；事后验证列 post_3/5/20
（compute_post_returns 纯函数，∏(1+fwd_ret)−1 over (T,T+w]，未满窗口→
NULL）；验证摘要条（accel_top_summary 纯函数，加速度 Top10 post_5 均值/
中位/胜率 vs 全体）；detail 加 end_date、members 传选中日期。测试 +11
（65 总）。qre-gui 已重启 active；真库 2025-09-05 concept 加速度 Top10
post_5 +0.19% vs 全体 +0.88%（该日无超额，如实呈现）。未 git commit。
上一任务：QRE-GUI-POOL-MOM-003 (DONE — 1918 tests green + 4 skipped；awaiting git approval)

2026-09-01: 「聚类动量」页升级 M7 v2 前瞻口径。速度/加速度/热力/共振全切
fwd_ret_w（compute_acceleration/compute_heat 加 metric 参、resonance 判
fwd）；回看 ret_w 降级对照列；overview 默认展示最近 fwd 已补齐日
（fwd_lag 红色提示末日 NULL=正常 T+1 滞后）；state 分区 8 个 artifact
池加事件 4 列（次日溢价/存活/胜率，对标同花顺涨停复盘）；详情主线 fwd、
回看浅色辅线；声明卡改写。测试 +9（54 总）。qre-gui 已重启 active；
真库榜单日 2026-08-31，concept fwd_ret_3 榜首「昨日打二板以上表现」。
未 git commit，等用户审批。
上一任务：QRE-GUI-POOL-MOM-002 (DONE — 1909 tests green + 4 skipped；awaiting git approval)

2026-09-01: 「聚类动量」页三项优化。①池内个股明细：新 API
/api/admin/pool-momentum/members（concept=company_tags 快照、state=当日
daily_tags；compute_member_metrics 纯函数即时算 stock_daily，口径与 M7
管线逐位一致——成员等权 ret_3 与池表值完全相等、有效成员数==n_stocks；
名称 reference.stock_basic 降级可选），详情区新增可排序成员表。②主榜单
全数值列+成员表点击表头排序（▼/▲、None 恒末位）。③行热力 compute_heat
（ret_w 截面分位 heat∈[-1,1]，红涨绿跌）随窗口重算；长弱短升改左侧绿边
+加粗。测试 +21（45 总）。qre-gui 已重启 active，curl 全 200。
未 git commit，等用户审批。
上一任务：QRE-GUI-POOL-MOM-001 (DONE — 1888 tests green + 4 skipped；awaiting git approval)

2026-09-01: 8080 管理台新增「聚类动量因子研究」tab（data-tab="mom"），
只读 cluster.pool_momentum_daily（cluster-ashare M7 产物）。新
gui/pool_momentum.py（market_risk.py 同款只读数据层 + 纯逻辑
rank_desc/compute_acceleration/resonance_flag/sort_by_acceleration）；
app.py +/api/admin/pool-momentum[/detail]；admin.html +tab（偏差声明
卡 + 窗口 3/5/20/50 切换 + concept/state 双榜单 15 列 + 长弱短升高亮 +
点击池名 250 日 inline SVG 详情）；style.css 纯追加。8081 零改动。
测试 tests/test_gui_pool_momentum.py +24。qre-gui 已重启 active，
真库 curl 三端实测 ok（2026-09-01：concept 1066 / state 14）。
未 git commit，等用户审批。
上一任务：QRE-GUI-LAB-RESULT-030 (DONE — 1840 tests green + 4 skipped；awaiting git approval)

2026-08-31: B 层关键词换代（cluster-ashare 东财+同花顺概念板块成分替换 jieba
碎片词，旧数据已删 97,838 行）+ 8080 总览「概念标签源（B 层）」卡片
（admin.py overview_concept_tags / app.py payload / admin.html 卡片）；
8081 归因端零改动实测受益（B 层真概念词：华为概念/CPO概念/PCB 等）。
cluster-ashare 204 passed。遗留：东财接口当日断连，504 板块入库 290，
网络恢复后重跑幂等补齐。未 git commit，等用户审批。
上一任务：QRE-GUI-LAB-RESULT-023~026 (DONE — 1824 tests green + 4 skipped；awaiting git approval)

2026-08-24: ①NL 示例编译失败无法复现（curl 4/4 + jsdom 点击流均成功，
疑 DeepSeek 抖动/缓存旧页）②高级选项七输入补 change+input 监听即时刷新
YAML 预览 ③向导页加「存入沙箱+冒烟测试」主按钮（saveAndSmoke 共用流程），
「去高级 YAML」降为次按钮，向导全程鼠标闭环不强制跳 tab。8080 零改动。
上一任务：QRE-GUI-LAB-ENTRY-021 (DONE — 1809 tests green；见 05/09)
两步确认显性化：晋升按钮改「正式回测（晋升）」confirm 带冒烟摘要。
selectedFactors 改由条件行使用推导（usedFactors），删除 #wz-factor-groups。
style.css 纯追加；零新前端依赖；API 契约零变化。测试 test_gui_lab.py +1。
冒烟：qre-gui-lab 重启 active，8081 / 200 含三 entry-tab 标记，8080 / 200；
node 语法自检三个 script 块全过。无 CR。未 git commit，等用户审批。
上一任务：QRE-GUI-LAB-PORT-017 (DONE — 1807 tests green + 4 skipped；见 05/09)

2026-08-23: 回测台新端口移植——「新增策略」+「回测管理（策略状态）」
两页面原样移植到独立 Flask 应用 @8081（纯移植零优化）。路由共享：
新 gui/strategy_lab_routes.py::register_strategy_lab_routes(app)，
create_app 与 create_lab_app 共用；新 create_app 路由表与 git HEAD
逐条相等（59/59）。try_acquire_run_slot/release_run_slot/run_backtest
在 app.py re-export 并经 gui.app 调用时解析（兼容既有测试 monkeypatch）。
新 gui/lab.py + templates/lab.html（两 tab 内容脚本切片组装，含排序
JS/搜索/toggle/删除/gate 徽标；附 /runs 页面）。CLI：qre gui --lab
（默认 8081）。systemd：deploy/hardened/qre-gui-lab.service 已安装
enable --now（enabled/active，SyslogIdentifier=qre-gui-lab）。
测试 tests/test_gui_lab.py +12。冒烟：8081 / 双 tab、/api/admin/refresh
stopped 118/118（8080 一致）、策略详情 200；8080 / 与 /admin 200。
两个 service 均已重启。无 CR（纯移植）。未 git commit。
上一任务：QRE-GUI-SORT-016 (DONE — 1795 tests green + 4 skipped；见 05/09)

2026-08-23: 策略状态表客户端排序（回测起止/股票数量/超额收益/最大回撤
四列可点击，升降序切换，null 恒排末位；纯模板 JS）。下游补跑链验证：
四 service 补跑 exit 0，stock_daily/factors/cluster.daily_tags/
market_risk.daily watermark 全到 2026-08-21，周五事故清零。qre-gui 已重启。
上一任务：QRE-GUI-DERIV-FRESH-015 (DONE — 1795 tests green；见 05/09)

2026-08-23: 风向标 M3 落地（CR 状态改「✅ M1–M3 已完成」）。
deploy/hardened/qre-barometer.{service,timer}（Mon..Fri 18:30、Persistent、
默认最近交易日，未 sudo）；barometer_job latest_trade_date 默认日期 +
`qre barometer` CLI；admin TIMER_UNITS/PIPELINES 登记；/admin 新「大盘
风险」tab（gui/market_risk.py 只读 market_risk.daily + 仪表盘/五序列
SVG/双口径热力表/预警详情，复用现有样式）；阈值首轮校准观察入 06
（red 11/1850=0.59% 全为已知风险事件，初值保留）。真库冒烟 ok。
1778 tests green（+14）。未 commit、未重启 qre-gui、未装 timer。
详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-BAROMETER-M2-009 (DONE — 1764 tests green；commit b0713d7)

2026-08-23: 大盘/板块风险风向标 M2 落地（CR_2026-08-23_market_risk_barometer
§5 M2 阶段；M1 = commit 64addd7）。新 risk/barometer_job.py（risk 包唯一
读写 DB 层：pct_chg/100 收益 + total_mv 市值 + industry 行业 +
daily_tags 当日簇 <5 跳过 → M1 纯函数 → 独立 schema market_risk.daily
表（PK (trade_date,scope)、ON CONFLICT 幂等 upsert）+ JSON 产物
outputs/market_risk/<date>.json；年分块 + 312 交易日 buffer）。真实回填
2019-01-02→2026-08-20：220,034 行 / 1,850 日 × 120 scope，~21min。
方向性验证全过：2020-02-03 red（突破 85.2% P100）、2024-02 微盘连续
red（总分 P99–100）、常态 green；全样本 red 11 天均为已知风险事件。
1764 tests green（+10）。未 commit、未重启 qre-gui。详见
09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-BAROMETER-M1-008 (DONE — 1754 tests green；commit 64addd7)

2026-08-23: 大盘/板块风险风向标 M1 落地（CR_2026-08-23_market_risk_barometer
§5 M1 阶段）。risk 包新增 cross_section.py（纯函数零 DB、向量化：EWMA
方差面板与 volatility 单列口径 atol 1e-15 一致、截面波动率中位/90 分位、
等权/市值加权离散度、滚动 60 日平均两两相关等权 + w_i·w_j 偶权近似、
VaR 突破计数/占比、summary 一把梭 σ shift(1) 防前视）与 barometer.py
（组合法 100% 复用 volatility/tail、252 日滚动分位分数 warmup 降级
None、红/黄/绿双判据预警、build_barometer 全市场+板块统一 dict、分组
映射调用方传入）；constants.py 加 BAROMETER_CORR_WINDOW=60/
SCORE_WINDOW=252/ALERT_CORR_LOOKBACK=20/ALERT_CORR_JUMP=0.10/
ALERT_BREACH_RATIO_MAX=0.03/BREACH_CONFIDENCE=0.99/
CROSS_SECTION_SIGMA_QUANTILE=0.90 全回显（阈值初值待 M3 校准）。
1754 tests green（+30：cross_section 17 + barometer 13）。全量首跑
test_gui_risk_report.py::test_post_conflict_409 flake，复跑全绿。
未 commit、未重启 qre-gui。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-PORTFOLIO-007 (DONE — 1724 tests green；awaiting git approval)

2026-08-23: FRM 风险模块 R7 落地（CR_2026-08-23_risk_derivatives_extension
R7 阶段，CR 状态改「R5–R7 已完成」；R5=5472832、R6 待审批）。新
risk/portfolio.py（纯函数零 DB，summarize_mixed_portfolio：股票腿沿用
R1–R4 收益序列法、债券/转债腿 DV01 可加 + D/C 市值加权 + 可选 KR01 按
节点加总、期权腿组合 Greeks 加权求和、config 显式给 dgv.spot_shock_sd
才计算 DGV-VaR；仅股票退化为仅 equity 节）；risk/report.py 显式传入
bond_positions/option_positions/bond_kr01 才追加 portfolio 节 +
markdown「组合与衍生品风险」渲染；GUI run_detail 有节才追加「衍生品风险
（组合层）」卡片（_risk_display + risk-card 模式）；constants.py 加
GATE_DV01_MAX/GATE_GREEKS_MAX（默认 None=不启用），evaluate_gate_risk
启用时追加组合 DV01/Greeks 限额判据、默认关闭时返回与 R4 逐键一致。
1724 tests green（+28：portfolio 14 + report 7 + gui 7）。默认 run 产物
零变化，老格式 report 向后兼容专项测试覆盖。未 commit、未重启 qre-gui。
详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-OPTIONS-006 (DONE — 1696 tests green；awaiting git approval)

2026-08-23: FRM 风险模块 R6 落地（CR_2026-08-23_risk_derivatives_extension
R6 阶段；R5=5472832）。risk 包新增 options.py（BSM 式 15.6–15.9 无股息/
q/离散股息 S₀−D、Black's 式 15.12/15.13、隐波 brentq IV_BRACKET、CRR
式 14.4–14.7 欧式+美式含 q + 第一层 delta + 可选全节点网格、美式 Greeks
数值差分（书4 Ch16）、Greeks 解析全组 Table 16.2 含 q 版与期货期权版
rho=−f·T、组合 Greeks 加权）与 derivatives_var.py（DGV 近似 P&L
式 2.3+vega 项、非中心卡方累积量解析矩、正态/Cornish-Fisher 分位 VaR、
VaR 序列对接 backtest_var_summary 复用 HIT/LR）；constants.py 加
IV_BRACKET/DEFAULT_TREE_STEPS=50/GREEK_SHOCK_*（全部 dict 回显）。
教材数值全复现：BSM 例 c=8.3069/p=7.9715+parity、隐波 7.00→25.14%、
美式 put 节点 3.058/0.494/5.699（欧式 2.838，参数 S=29,K=30,r=3%,σ=25%,
T=1 经教材原文 p193 核对）、收敛 3.082/3.067/3.059/3.055、PDE 恒等式
1e-10、纯 gamma 解析二阶矩、CF-VaR 对 MC rel 5%、VaR 序列回测违约率
≈1% 不拒绝。自审修正 Black76 theta 符号（有限差分自检发现）。
纯函数零 DB 零行情，既有 risk 模块零行为改动。1696 tests green（+39）。
未 commit、未重启 qre-gui。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-RATES-005 (DONE — 1657 tests green；awaiting git approval)

2026-08-23: FRM 风险模块 R5 落地（CR_2026-08-23_risk_derivatives_extension
R5 阶段；R1=96db59d / R2=f52c0f4 / R3=6852eaa，R4 待审批）。risk 包新增
rates.py（式 16.1–16.5 复利换算、PV/FV、spot↔折现因子、书4 Ch9 附息债
bootstrap 零息曲线、线性/对数线性插值、远期利率、par yield 式 16.7/10.4）
与 bonds.py（YTM brentq、actual/actual+30/360 应计利息、式 12.6 久期凸性、
effective duration/convexity、DV01 与 D↔DV01、组合聚合与对冲配比、
式 12.4 二阶近似、书4 Ch13 KR01（ΣKR01=DV01 自检）、书3 Ch16/17 转债
债底+spread duration）；constants.py 加 DEFAULT_DAY_COUNT/
CURVE_INTERPOLATION/KEY_RATE_TENORS/RATE_SHOCK_BP/YTM_BRACKET（全部
结果 dict 回显）；pyproject.toml 补 scipy 显式依赖。教材数值全复现：
bootstrap d=0.991909/0.980944/0.969406/0.956909、par yield 2.2103%、
年金解析解 P/D/C、ΣKR01=DV01、+100bp 二阶近似 rel 偏差 1.9e-5。
纯函数零 DB 零行情，既有 risk 模块零行为改动。1657 tests green（+52）。
未 commit、未重启 qre-gui。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-GATE-004 (DONE — 1605 tests green；awaiting git approval)

2026-08-22: FRM 风险模块 R4 落地（R1=96db59d / R2=f52c0f4 / R3=6852eaa）。
晋升全量回测闸加入风险判据：risk/constants.py 加 GATE_ES99_MAX=0.03 /
GATE_VAR_CONFIDENCE=0.99；gui/risk_report.py 加 evaluate_gate_risk（读
runs/<run_id>/risk_report.json，ES99 超阈或 99% 覆盖率 Kupiec LR 拒绝 →
risk=warning，缺失 → unavailable 不阻断）；finalize_promotion_gate 写
gate json risk 节（主判据照旧）；gate_blocks_daily 扩展 failed 或
risk=warning 非 forced 即阻止日更（force 照评估不阻断）；admin.html
闸列 warning 追加「⚠ 风险警示」徽标（tooltip ES99 + VaR 回测结论）
+ style.css .gate-risk。存量 gate json 无 risk 节行为不变。1605 tests
green（+6）。未 commit、未重启 qre-gui。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-INTEGRATION-003 (DONE — 1599 tests green；awaiting git approval)

2026-08-22: FRM 风险模块 R3 落地（R1=96db59d / R2=f52c0f4）。risk 包集成进
回测报告与 GUI：risk/report.py + render_risk_markdown（汉化风险分析节，
两位小数，分布与尾部/VaR回测/波动率/压力/绩效分区，error 降级）；
新 gui/risk_report.py（组合级 equity_curve.csv daily_return 提取 +
benchmark_close 可选 + finalize 钩子写 runs/<run_id>/risk_report.json +
幂等追加 summary.md 风险节 + daily_jobs 按需 job bootstrap 开）；
engine.py:354-361 收尾钩子（try/except 兜底同 smoke/promotion_gate）；
app.py run_detail risk 视图 + POST/GET risk-report 端点（404/400/409）；
run_detail.html 风险分析六卡片 + 老 run 按需生成按钮。#4 admin badge
未加（refresh_overview 无 risk_report，硬塞超范围）。真实 E2E：mr01a
5 股×2024-2025，n=484，99% VaR 1.50%/1.79%、ES 1.72%/2.19%，JB
p<0.0001，VaR 回测两级均不拒绝，summary.md 风险节落盘。未 commit、
未重启 qre-gui。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-CORE-002 (DONE — 1578 tests green；awaiting git approval)

2026-08-22: FRM 风险模块 R2 落地（R1 = commit 96db59d）。risk 包新增
backtest_var（书2 Ch6：HIT、覆盖率 Bernoulli LR + 精确二项、独立性
Christoffersen 转移矩阵 LR——摘要未点名 Kupiec/Christoffersen 如实标注、
多重检验假阳性 1−(1−α)ⁿ）、stress（书4 Ch8：A 股四情景库、回放累计损失/
峰谷/Peak/VaR + 相关性崩溃提示、reverse stress β 穿透反查市场冲击分位/
σ 倍数）、inference（书2 Ch13：arch CBB 块长 √n 给年化收益/夏普/最大
回撤 CI + iid 对照 + MC 标准误 σ/√b）；report.py 升 R2（var_backtest
默认开用 EWMA μ=0 VaR 防前视，stress/bootstrap config 可选开启）。
46 个新测试全为已知答案核对（LR 手算 4.13085、转移计数手算、回放
−0.119179/0.05/2.5、reverse β=2、bootstrap 固定 seed CI 含真值 +
AR(1) 下 iid 低估 CBB）。未 commit、未重启 qre-gui。详见
09_CODING_HANDOFF 顶部。
上一任务：QRE-RISK-CORE-001 (DONE — 1532 tests green；commit 96db59d)。

2026-08-20: deep-validate 501 骨架落地为真功能。cluster-ashare 新增薄脚本
analysis/pool_from_conditions.py（条件 JSON→逐日池 parquet，DB 全留 cluster
侧，表达式求值复用 QRE evaluate_expression_signal；未走 factor_executor——
其分位/tag 语义与 QRE 布尔 DSL 不匹配）；QRE 新增 gui/deep_validate.py
（spec_to_conditions 纯函数转换器/locate_strategy_yaml/parse_report_summary/
start_deep_validate_job，复用 daily_jobs 基建，lock_key=deep-validate:<name>，
price/eval 缓存键含区间断点续跑）；app.py POST/GET deep-validate 真实现
（404/400×3/500/409 分层，缺因子自动入队）；index.html 沙箱行按钮+通用
入口+10s 轮询不设放弃上限。真实 E2E：mr01a 全历史 → NO-GO（gate3 净超额
-0.130% t=-10.75），报告落 cluster outputs/factor_mining/validation/。
未重启 qre-gui，GUI HTTP 链路待重启验证。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-GUI-PROMO-GATE-001。

2026-08-20: 全量回测结果成为晋升后的状态闸。晋升 mark 加 promotion_gate/
promotion_forced（线程启动前预合并）；engine 收尾新钩子 →
strategy_create.finalize_promotion_gate（写死判据：交易≥30 且超额>0 →
passed）原子写 outputs/refresh/gates/<name>.json（catalog 不动）；refresh_batch
日更跳过 gate=failed 非 forced（日志 + config.gate_skipped），refresh_overview
行加 gate 字段；admin.html 策略状态表加「全量回测闸」四态列（绿/红+tooltip/
灰/橙强制在库）；force 晋升评估照跑不阻止日更（API gate_note 注明）；新增
POST /api/strategies/<name>/deep-validate 501 骨架（策略→信号池转换器待实现）。
未重启 qre-gui，真实 E2E 待重启验证。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-GUI-CREATE-GAPS-001。

2026-08-20: GUI 新增策略/因子闭环四缺口补齐——①策略冒烟 sidecar 闭环
（engine 终态钩子 + mark 预合并消竞态 + list_sandbox 自愈 + 前端三色渲染）；
②晋升冒烟状态闸（promote/promote_factor 加 force，smoke_not_passed → 409）；
③因子冒烟同步改异步（复用 daily_jobs lock_key 机制，POST 返回 job_id +
GET 轮询端点 + 前端轮询）；④删 .p3c-hidden 死代码。未重启 qre-gui，
真实 E2E 待重启验证。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-ADMIN-FACTOR-FRESH-001。

2026-08-19: dashboard 新增「聚类分析」tab（只读展示 cluster-ashare 因子工厂
产出）：gui/cluster_admin.py（QRE_CLUSTER_REPO，分区降级+TTL 300s 缓存），
app.py +/api/admin/cluster 与 /api/admin/cluster/artifact/<path> 下载白名单，
admin.html 第 6 tab 四分区（38 因子注册表/M4 轨迹+traj13 成员/衰减监控
9-23-5/13 个产物链接）。重启 qre-gui 实测全 ok。详见 09_CODING_HANDOFF 顶部。
上一任务：QRE-M5C-MINED-FACTOR-STRAT-001。

2026-08-18: 因子工厂 Top3（cluster.mined_factors MF_001/002/003）转译为
cs07a/b/c（catalog/cross_sectional/），截面分位由 cluster-ashare 物化表
cluster.mined_factor_flags 承载（QRE 三段式寻址 cluster schema，零引擎改动）。
闭环：沙箱 3/3 → 冒烟 20 股×半年 3/3 → 晋升 → 全市场 3820 股×近 1 年
（成本/止损 8%/universe 过滤/基准 000300.SH，批次 b21f1008ec98）3/3 ok →
report-audit 6/6 ok。结论：近 1 年未复现 M3b 超额（-11.1/-11.3/-11.6% vs
基准），建议三因子转「衰减观察」（cluster 侧 status 调整待用户确认）。
详见 09_CODING_HANDOFF 顶部。上一任务：QRE-ADMIN-TIMERS-001。

2026-08-12: GUI 首页三 tab → 两 tab（新增策略一页三入口 + 新增因子路径 A/B，fc-create 迁入首页，tab-builder 删除，app.py 零改动）。详见 09_CODING_HANDOFF 顶部。上一任务：QRE-ADMIN-STRAT-INCREMENTAL-FIX-001（策略状态 tab 增量合并）。

2026-08-12: GUI 新因子创建闭环 P2（/api/factor-create/* + indicators sandbox 冒烟 + 晋升 validate→backfill job）。真实 E2E：vidya 因子 DeepSeek 生成 → 冒烟过 → 晋升 job 20260812T030850074330。详见 09_CODING_HANDOFF 顶部。上一任务：QRE-ADMIN-CONSOLE-P3A-001 + QRE-ADMIN-FACTOR-HEALTH-FIX-001 (1264 tests green)。

2026-07-28: admin console read-only slice (dashboard/timers/query) + factor-health fix (managed-table whitelist from indicators config; vortex orphan table demoted to informational). quant_ts upstream fix: normalize_reference_frame numeric coercion (daily_basic text→NUMERIC staging conflict), daily rerun completed, watermark 2026-07-27. Health: green.

Earlier 2026-07-27: GUI workbench P1 (params form/async/precheck/compare) + P1.5 (factor-first wizard + factor-admin panel) + P2 (NL→YAML compiler). Design docs: gui_backtest_workbench.md, gui_factor_first_wizard.md, gui_admin_console.md.

## Pending Decisions (user)

1. GUI acceptance on `http://localhost:8080` (+ `/admin`); NL channel needs QRE_NL_LLM_* env.
2. Optional: drop orphan empty table `factors.stock_daily_vortex_close` (destructive, needs explicit OK).
3. P3b: manual daily-trigger buttons + integration center (refresh registration) + timer log tail; P3c: maintenance tab. qre-refresh.timer install needs sudo (user runs command).
4. TimescaleDB hypertable re-registration project — unscheduled.

Then (user-directed): output-file optimization based on user inspection of `outputs/backtests/full_history_check2/ef8006cb8f4d/` (2 strategies × full market × 2010-2026).

Progress:
1. Verified canonical project `/home/van/quant-workspace/indicators_tushare` and systemd timers (quant-ts 16:30, indicators 16:40, both enabled; yaml-config factors auto-join daily updates).
2. Edits made (indicators repo, no git action): `config/factors.yaml` sma periods += 7/9/26/50/52 + `atrraw` entry; `factors/volatility_factors.py` new `ATRRawFactor` class (raw `atr_{n}` naming; same values as existing `atrr_10`).
3. Project flow: validate (success, 0 failures) → plan (all 7 target columns present; superset: other pending config columns in overlap/volatility categories also covered) → small-sample backfill of 000001.SZ → value parity vs hand-computed SMA/Wilder-ATR within storage rounding, 100% non-null.
4. Full-history backfill (`backfill --categories overlap volatility --execute --max-workers 4`) RUNNING in background.

Next when backfill completes: `factor_request_queue.py recheck` → fulfilled; small-sample re-run of the 5 shelved strategies (R-QRE-009); then user decides on full re-run.

## Standing Instructions (user)

- 2026-07-19: No full-scale backtest runs until the core engine work is mostly complete; after that, full-history (M9.4) runs start with small samples (R-QRE-009). Current slices (M10.1 analysis of existing artifacts) comply — zero backtest execution.

Parent change request: `docs/agent/change_requests/CR-0002-strategy-research-validation.md` (Milestone 9: Strategy Research Validation).

## Last Completed Step

**QRE-ANALYTICS-CONCAT-001 (DONE, finalized 2026-07-19, commit `b72b9af`):** backtest stage 25.852s — M9.1b ≤30s target MET (66.5×).

**QRE-TRAILING-STOP-BATCH-001 (DONE, finalized 2026-07-19, commit `77b8897`):** stop family complete in batch path.

**QRE-MISSING-FACTOR-QUEUE-001 (DONE, finalized 2026-07-19, commit `5c60b8b`):** queue store + shelve semantics + auto-queue + CLI + `docs/handoff.md`; 7 pending requests tracked.

**QRE-PREFLIGHT-MISSING-FACTOR-ROBUSTNESS-001 (DONE, finalized 2026-07-19, commit `6628631`).**

**QRE-BATCH-FULL-VALIDATION-001 / M9.4 pilot (DONE, finalized 2026-07-19, commit `f90567c`):** handoff emitted (7 requests); small-sample full-history pilot OK; ~3h full-scale estimate. Full-scale trigger + upstream factors remain user decisions.

**QRE-CONTINUOUS-REFRESH-001 / M10.3 (DONE, finalized 2026-07-19, commit `1345471`):**

1. `orchestration/refresh.py`: watermark query, RefreshState, rolling window, per-strategy delta computation, delta report writer with manifest.
2. `scripts/refresh_batch.py`: check-only/force/window/codes flags; idempotent vectorized re-run; state + delta persisted.
3. `deploy/qre-refresh.{service,timer}` documented (daily 18:30), NOT installed; README 7b-2 with install commands.
4. Small-sample e2e on real data: first run 106 ok/111; check-only side-effect free; same-watermark no-op; delta manifest audit ok.
5. 1118 tests green (9 new). No full-scale execution (standing instruction honored).

**QRE-STOPS-BATCH-ENGINE-001 / M10.2b (DONE, finalized 2026-07-19, commit `24c284d`):**

1. stop_loss_pct/take_profit_pct honored in both engines: close-based evaluation vs fill price, next-open execution, precedence pending retry > expiry > stop_loss > take_profit > exit_signal; dense candidates in vectorized engine when enabled.
2. Opt-in wiring: `apply_stops` + request overrides (None = spec values); shared mode passthrough incl. trailing_stop_pct; runner `--apply-stops/--stop-loss-pct/--take-profit-pct`.
3. Verification: 50 new tests (40 randomized-with-stops equality seeds); real-DB dual-engine identity (tf01a, mr04a); A/B effect + real stop_loss exit observed; default runs unchanged.
4. 1109 tests green. Trailing stop remains follow-up (shared engine already has it).

**QRE-PARAM-OVERRIDE-001 / M10.2a (DONE, finalized 2026-07-19, commit `a16d6c5`):**

1. `portfolio/universe.py`: metadata loader (stock_suspend/stock_st as-of, daily-derived list_date) + `apply_universe_filter` with complete drop accounting and honest `unavailable_rules`; `validate_profile_overrides`.
2. research_run: `profile_overrides` (dataclasses.replace + validation) and `universe_filter` (opt-in) wired for batch/shared modes; `universe_report.json` backtest artifact; manifest records overrides + flag.
3. Runner flags: `--universe-filter`, `--commission-rate/--min-commission/--stamp-tax/--transfer-fee/--slippage-buy/--slippage-sell`.
4. Small-sample verified: overrides measurably change results; unavailable rules honestly reported on real data; default runs unchanged.
5. 1059 tests green (14 new). Stops split to M10.2b (engine exit logic, dual-engine equality).

**QRE-STRATEGY-FIT-ANALYSIS-001 / M10.1 (DONE, finalized 2026-07-19, commit `d514c4c`):**

1. `analysis/strategy_fit.py`: exact binomial significance tiers (90/99/99.9%), magnitude gate (net + excess vs buy-hold), free-rider accounting, strategy meta-test vs false-positive expectation, hypergeometric enrichment, BH-FDR, deterministic outputs + manifest.
2. `scripts/strategy_fit_report.py` + `strategy_fit_report_manifest` kind registered (report-audit passes); runner `--metadata-columns` passthrough.
3. Metadata reality: `reference.stock_basic` EMPTY upstream — metadata composed from `daily_basic` snapshot + `derive_board`; `industry_group` = unknown (gap documented).
4. Real batch (2024, 106 strategies): **all below 90% meta tier** (significant-stock counts below false-positive expectation — hand-verified true result); 25 stocks at 99% tier recorded as leads in `strategy_fit_stocks.csv`.
5. 1045 tests green (11 new); R-QRE-008 screening-evidence caveat in report.

**QRE-VECTORIZED-ENGINE-001 / M9.1b (DONE, finalized 2026-07-19, commit `c86441b`):**

1. Vectorized trade-level single-symbol engine: event-level loop on candidate bars, one-pass groupby pre-split, vectorized equity reconstruction; `position_sizing` (`full_compound`/`fixed_cash`).
2. Vectorized window/rolling analytics collectors (`risk.py` untouched, used as equality oracle); shared research frame between eval and backtest stages.
3. Equality evidence: 61 synthetic + 40 randomized tests, 106/106 catalog × 50 symbols byte-identical, full-market artifacts identical to simulator baseline.
4. Benchmark: backtest stage 1,718.9s → 40.2s (**42.8×**); quick batch estimate 11.1h → ~25-30 min. Runner `--engine-impl` defaults to `vectorized` (simulator kept as fallback); 1034 tests green.

**QRE-BATCH-PERF-SLIM-001 / M9.1 (DONE, finalized 2026-07-19, commit `24699ce`):**

1. Batch runner core moved into `orchestration/batch_runner.py`; `--jobs N` process-pool parallelism; `--compact` output mode (9 files vs ~26k per strategy, metrics byte-identical).
2. Per-stage timing in research-run manifests; `PostgresDataStore.close()` engine disposal; resume scan fixed (both directory levels).
3. Profiling baseline: tf01a quick mode serial = 1742.5s (backtest stage 98.6%); data-load reuse ruled out by evidence.
4. Quick batch `f365c8a07b33` (2026-07-19 06:32 +08): **106 OK / 5 error** (known missing-factor strategies), wall time **11.1h** with 4 jobs (vs ~51h serial), per-strategy mean 1459s (-16%), **2,013 files / 2.8GB** (~99.9% fewer files, ~89% fewer bytes); `qre report-audit` on compact manifests → ok.
5. Milestone 10 planned (CR-0003): M10.1 strategy-fit clustering, M10.2 parameter overrides, M10.3 continuous refresh, M10.4 optional ML clustering; M9.2/M9.3 merged into M10.1.
6. R-QRE-009 locked (user standing instruction): small-sample validation before any full-scale run.

## Git State

- Current branch: `master`
- Last commit: `96db59d` feat(risk): FRM 风险模块 R1 核心包（R2+R3 未 commit，工作树含两者改动）
- Working tree: R2/R3 改动 + untracked `.claude/scheduled_tasks.lock` (lock file, intentionally untracked)。
- **Run outputs now live outside the repo**: `outputs` → symlink to `/home/van/qre-outputs/` (all 19GB preserved there); `QRE_OUTPUT_DIR` env var overrides the batch runner output root.
- Remote: none configured.

## Latest Validation Evidence

```
uv run pytest -q → 1960 passed, 4 skipped, 4 warnings（2026-09-05, QRE-NL-FACTOR-AUTOCORRECT-001；基线 1943 + 17 净增）
纠错演示（内存 column_lookup 桩）：编造 rsi14 + macd_x_12_26_9 → 自动纠正 rsi_14 + macd_12_26_9 并标注「已自动纠正」；
  rsi_99 无可靠匹配 → 报错附 Top-5 候选（rsi_14/rsi_6/…）+ 常用因子清单，照常入补因子队列
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest -q → 1795 passed, 4 skipped, 4 warnings（2026-08-23, QRE-DERIV-ADAPTER-013；基线 1784 + 11 净增）
带库：QRE_MARKET_DB_URL=postgresql+psycopg:///tushare_data pytest tests/test_data_derivatives.py → 15 passed
真实冒烟：scripts/derivatives_adapter_smoke.py 2026-08-21 → 曲线 8 节点 1.164%–2.110%；
  转债债底 5 只 99.14–101.74 vs bond_value 105.4–111.2（赎回溢价差异可解释）；
  50ETF 平值 K=3.0 call/put IV 13.67%（parity 标的 2.9931）
基线首跑 test_gui_admin_p3b.py::test_daily_job_lock_per_pipeline 失败，单独复跑绿（已知 flake 家族）
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1778 passed, 4 warnings（2026-08-23, QRE-RISK-BAROMETER-M3-010；基线 1764 + 14 净增）
真实冒烟：market_risk_overview() 真库 ok（2026-08-20 总分 63.3 green，252 日序列，105 行业，14 簇）
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1764 passed, 4 warnings（2026-08-23, QRE-RISK-BAROMETER-M2-009；基线 1754 + 10 净增）
真实回填：2019-01-02→2026-08-20，8 年块，220,034 行 / 1,850 交易日 × 120 scope，~21min
方向性验证：2020-02-03 red（breach 85.2% P100）、2024-02-05 red（score 99.4 P100）、常态 2023-06 green（P10–21）；red 11 天全为已知风险事件
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1754 passed, 4 warnings（2026-08-23, QRE-RISK-BAROMETER-M1-008；基线 1724 + 30 净增）
风险新单测 30/30 绿（cross_section 17：面板对单列一致/相关==np.corrcoef/离散度手算/突破计数；barometer 13：组合法对 tail+volatility 逐键一致/预警三态/warmup 降级/等权 vs 市值加权差异）
scripts/check-progress-docs.sh → passed
git diff --check → clean
注：全量首跑 test_gui_risk_report.py::test_post_conflict_409 失败，单独与全量复跑均绿（环境敏感 flake）
```

```
uv run pytest tests/ -x -q → 1724 passed, 4 warnings（2026-08-23, QRE-RISK-PORTFOLIO-007；基线 1696 + 28 净增）
风险新单测 28/28 绿（组合层退化/混合合并/KR01 加总/DGV 开关 + report 节开关与渲染两态 + GUI 卡片两态 + 闸默认关闭逐键一致与启用判据）
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1696 passed, 4 warnings（2026-08-23, QRE-RISK-OPTIONS-006；基线 1657 + 39 净增）
风险新单测 39/39 绿（BSM/隐波/二叉树收敛/PDE/Black76/美式 Greeks/DGV 解析矩/CF/MC/回测集成全教材数值核对）
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1657 passed, 4 warnings（2026-08-23, QRE-RISK-RATES-005；基线 1605 + 52 净增）
风险新单测 52/52 绿（bootstrap/par yield/年金解析解/DV01/KR01/情景/债底全教材数值核对）
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1599 passed, 4 warnings（2026-08-22, QRE-RISK-INTEGRATION-003；基线 1578 + 21 净增）
scripts/check-progress-docs.sh → passed
git diff --check → clean
真实 E2E：run 20260822T114522831346（mr01a 5股×2024-2025）→ risk_report.json + summary.md 风险节
注：首跑 test_gui_factor_wizard.py::test_job_lock_conflict 失败，全量复跑 1599 全绿（已知 flake）
```

```
uv run pytest tests/ -x -q → 1578 passed, 4 warnings（2026-08-22, QRE-RISK-CORE-002；基线 1532 + 46 净增）
风险包单测 107/107 绿（R2 46 新：LR/转移计数/情景回放/reverse/bootstrap 全手算核对）
scripts/check-progress-docs.sh → passed
git diff --check → clean
注：基线首跑 test_gui_factor_wizard.py::test_job_lock_conflict 失败，单独+全量复跑均绿（环境敏感 flake，非本任务引入）
```

```
uv run pytest tests/ -x -q → 1532 passed, 4 warnings（2026-08-22, QRE-RISK-CORE-001；基线 1471 + 61 净增）
风险包单测 61/61 绿（教材例题/解析解/手算/scipy 对照全覆盖）
scripts/check-progress-docs.sh → passed
git diff --check → clean
```

```
uv run pytest tests/ -x -q → 1471 passed, 4 warnings (2026-08-20, QRE-GUI-DEEP-VALIDATE-001)
node --check index.html 三段内联 JS → OK
真实 E2E：mr01a 全历史（2015-01-01~2026-08-19）池 2826 信号日/均 3770 只；
四关验证 ~14min → NO-GO（gate1 -0.087% t=-13.12 / gate3 -0.130% t=-10.75 /
gate4 等权 -0.080% t=-18.64）；parse_report_summary 对真实报告逐关解析正确
未重启 qre-gui（用户约束）；未 commit
```

```
uv run pytest tests/ -x -q → 1454 passed, 4 warnings (2026-08-20, QRE-GUI-PROMO-GATE-001)
node --check admin.html 内联 JS → 随 test_gui_admin 通过
未重启 qre-gui（用户约束）；未 commit
```

```
uv run pytest tests/ -x -q → 1437 passed, 4 warnings (2026-08-20, QRE-GUI-CREATE-GAPS-001)
node --check index.html 三段内联 JS → OK
grep .p3c-hidden / TODO-P3c → 全仓零引用（仅剩「断言不存在」测试）
未重启 qre-gui（用户约束）
```

```
uv run pytest tests/ -x -q → 1412 passed, 4 warnings (2026-08-19, QRE-ADMIN-CLUSTER-001)
curl /admin → 200；/api/admin/cluster 四分区全 ok
下载白名单：md/json 200，parquet 404，路径穿越 404
systemctl restart qre-gui.service → active
```

```
uv run pytest -q → 1034 passed, 4 warnings (2026-07-19, M9.1b final)
scripts/check-progress-docs.sh → passed
git diff --check → clean
equality ladder: 61 synthetic + 40 randomized + 106/106 catalog × 50 + full-market artifacts identical
benchmark: backtest stage 1718.9s → 40.2s (42.8×)
```

## Pending Decisions (user)

1. ~~CR-0002/0003 slices~~ — ALL DONE through M10.3 (commits `24699ce`/`c86441b`/`d514c4c`/`a16d6c5`/`24c284d`/`1345471`).
2. **Trigger full-scale full-history batch?** (~3h estimate, `outputs/full_history_pilot/feasibility.md`) — ready when you are.
3. ~~Upstream factor computation~~ — DONE (QRE-UPSTREAM-FACTOR-DELIVERY-001): backfill 5,544 stocks/0 failed; queue 7/7 fulfilled; 5/5 strategies unblocked; daily timer covers new columns from tomorrow. Full 111-strategy re-run (incl. formerly-shelved 5) is now a user decision alongside the full-history trigger.
4. ~~M10.4 ML clustering dependency/first slice~~ — DONE (2026-10-27)：隔离 sklearn 环境、DBSCAN/noise、CLI、manifest 与真实只读产物均已复核；后续 UI/元数据扩展另行立项。
5. Follow-up micro-slices (optional): groupby-aware signal evaluation; runner-level cross-strategy frame caching (frame load ~17s is now the dominant cost). ~~Preflight UndefinedColumn robustness~~ — DONE. ~~Trailing stop~~ — DONE. ~~Cross-symbol analytics (≤30s)~~ — DONE, target MET at 25.852s.

## 2026-10-27 Current State

- Phase：`USER_DIRECTED`（本周“工程收口 + M10.4 sensitivity”已由 DeepSeek 实施、Kimi 复核；等待用户验收，未 commit/push）。
- Night Mode、重播边界、因子呈现合同、341 中文名、SSH 加固五项已获用户验收通过。
- 游戏：8092 本地可试玩，28 项专项通过；待用户验收。`ema_250` 上游 11 点异常未修。
- M10.4：真实 manifest 校验通过；新增 `--eps-grid` sensitivity，默认真实拟合 eps=1.0/1.5/2.0 成簇策略 0/2/5，noise 490/451/396；未跑回测。
- 全仓：`2906 passed, 24 skipped, 4 warnings`；此前唯一外部 YAML 夹具失败已修复，未恢复旧产物。
- SaaS FRM 日收益直方图修复已部署 ECS：job 58/66 现返回 40 箱直方图；全量 `2909 passed, 24 skipped, 4 warnings`；未 commit/push。
- TradingView 化 Spike 完成：推荐 A 增强 ECharts 为主、B Lightweight Charts 受控试点、C 自研不做；B 的 attribution 为硬阻塞。等待用户决定下一阶段实施范围。
- TradingView 化 A 路首片已部署：ResizeObserver + 重播 240 点视口裁剪；4000 点 rAF 45.8→16.8ms；全量 2914 passed/24 skipped + 1 环境性 teardown error；未 commit/push。
- A 路遗留已修补并部署：job dispose resize 守卫 + 重播策略/基准左端回 0；全量 2917 passed/24 skipped；未 commit/push。
- 静态 K 线 TV 化首片已部署：左侧工具栏、顶部 OHLC/因子信息区、右侧价格标尺；全量 2927 passed/24 skipped；未 commit/push。
- MACD 旧别名拆面板已修复并部署：`macd_dif/macd_dea/macd_hist` 现在合并成一个 MACD 副图；全量 2926 passed/24 skipped + 1 已知 timing flake；未 commit/push。
- 因子呈现复权口径系统性修复已部署：价格型因子按最新 adj_factor 换算到 K 线前复权口径，引擎语义不变；全量 2930 passed/24 skipped；未 commit/push。
- K 线重播 TV 化首片已部署：重播右侧标尺、底部时间轴、x 联动、顶部信息区随帧更新；全量 2936 passed/24 skipped；未 commit/push。
- 持仓期年化分母修复已部署：稀疏 equity 日期不再把年化分母压成条目数；920832.BJ 从 e+35 修正为约 75064.63%；全量 2939 passed/24 skipped；未 commit/push。
- 同类指标防护加固已部署：年化/区间收益/基准收益除零与负基数保护；全量 2940 passed/24 skipped；未 commit/push。
- 重播遗留清理已部署：tooltip 单位、高度 helper、375 信息区换行；全量 2946 passed/24 skipped；未 commit/push。
- 重播灰字备注清理已部署：`#kreplay-note` 迁到 `#btn-kreplay` data-tip；全量 2948 passed/24 skipped；未 commit/push。
- 历史旧个股详情按需刷新已部署：新详情带 `factor_basis`，旧详情可 `refresh=1` 重算；只读详情隐藏刷新入口；全量 2956 passed/24 skipped；未 commit/push。
- K 线画线工具首片已部署：趋势线/水平线/清除；只作用于静态 K 线，画线坐标来自真实 K 线；全量 2961 passed/24 skipped + 1 已知 timing flake；未 commit/push。
- 《我不是股神》WSL 本地实现已获用户批准提交：价格型因子与游戏 OHLC 口径对齐、一体化交易终端、回合制与审计字段；仅本地 8092，不部署 ECS。
- 下一主线候选：P2 会员分层、付费权益与微信信号推送；用户 2026-10-27 明确暂缓推进。

### 主模型切换交接预案（2026-10-27）

用户考虑将 Step 5 切为主模型、DeepSeek 保持 subagent。该调整只改变规划/实施/评审分工，不改变代码、数据库、产物、定时任务或部署架构；模型能力差异只影响后续工作质量与风格。CLI 对话上下文不会自动完整转移，因此 `docs/agent/` 仍是唯一权威记忆，新主模型接手前必须阅读根 `AGENTS.md` 及其中文档并核对 `git status`、后台任务和当前生产状态。

当前边界：游戏 `src/quant_research_engine/game/`、游戏专项测试、`22_TRADING_GAME.md` 与游戏 CR 保留本地未提交，等用户试玩反馈；其余已验收改动由用户批准提交与部署。Step 5 主接手后不得误把游戏局部文件混入提交，不得恢复已删除回测产物，也不得把全仓唯一外部 YAML 夹具失败误报为全绿。DeepSeek 任务必须由主模型给出明确文件边界并独立复核。

## Quick Batch In Flight

- `outputs/backtests/quick_batch_106/f365c8a07b33/`, launched 2026-07-18 ~18:40, `--jobs 4 --compact --skip-preflight --resume`.
- Per-strategy ≈ 27-30 min (CPU-bound engine loop); expected total ≈ 13h. User decided to let it finish at `--jobs 4`.
- On completion: record batch results in `09`, verify compact output size reduction, then propose commit.

## Quick Batch Final (2026-07-19 06:32 +08)

- 106 OK / 5 error (only the known missing-factor strategies); wall time 11.1h; per-strategy mean 1459s (-16% vs baseline); 2,013 files / 2.8GB (≈99.9% fewer files, ≈89% fewer bytes vs standard mode); report-audit on compact manifests → status=ok, 0 issues.
- Remaining before commit: user approval.

## Phase Vocabulary (single-agent, since 2026-07-18)

- `PLANNING`: writing/updating `08_IMPLEMENTATION_BRIEF.md`
- `IMPLEMENTING`: executing the brief; records go to `09_CODING_HANDOFF.md`
- `SELF_REVIEW`: writing `10_REVIEW_REPORT.md`; Required Fixes send the task back to `IMPLEMENTING`
- `AWAITING_GIT_APPROVAL`: review passed, commit message proposed, waiting for user approval
- `DONE`: finalized (or docs-only task completed without commit need)
- `USER_DIRECTED`: no active workflow task; user decides the next move

## Standing Approvals

None. Every git commit requires explicit user approval in the current session.

## Completion Status

Engine feature-complete (947 tests green); single-agent workflow active; batch pipeline committed. Next phase (Strategy Research Validation) planned and awaiting user go-ahead: CR-0002 + first-slice brief `QRE-BATCH-PERF-SLIM-001` are drafted in `docs/agent/`.

## Next-Week Backlog（2026-10-05 用户定稿，本周不动代码）

用户原话：下周 token 恢复后推进，本周不做任何具体任务。优先级即以下顺序。

### A. 自然语言编译入口加固与进化（下周主线）

1. **NL 输入前置校验**（防随意输入）
   - 第一层零成本规则：长度下限、必须含入场语义（买入/入场/金叉/突破等）+ 出场语义（卖出/止盈/止损/离场/死叉等）、乱码/纯数字直拒
   - 第二层轻量裁判：**首选 Jev 决策模型**（TypeSafe AI，只返回类别+置信度不生成文字；用户 2026-10-05 提议并确认方向）——低成本低延迟、输出天然结构化；置信度 <0.7 的边界输入不硬拒，弹窗提示缺失项并允许用户选择继续编译
   - Jev 动手前三项验证：①接入方式与中文交易策略文本实测效能 ②隐私口径（策略文本发第三方，需知情说明）③阈值用真实输入样本校准，勿信厂商宣传；Jev 不可用时降级 规则层+便宜 LLM，不做单点
   - 拒绝弹窗给具体缺失原因 + 合法示例
2. **生成策略按钮服务端限频**（防恶意刷 token）
   - 按 IP（游客）/账号（会员）记每日编译次数，建议初始值：游客 5 次/日、会员 20 次/日（管理台可调）
   - 超限 429；前端按钮 pending 期间禁用只是体验层，后端配额才是防线
   - 复用现有每日回测配额的同一套计数机制
3. **编译缓存 + 一致性 + 语料进化**
   - 规范化文本（空白/标点归一）哈希 → 编译缓存，命中即返回同一份 YAML（字面一致、零 token）
   - 编译时 temperature=0 + 锁定模型版本；YAML 落库前规范化（键序/空白统一）
   - 缓存表带命中计数 → 高频策略统计 → 管理台热门策略榜
   - 同 YAML + 同参数 + 数据未更新 的回测结果可缓存复用（二期，先编译缓存）
   - NL→YAML 编译对（含用户修改终版、失败案例）入库 = 策略语料库；短期做 few-shot 示例注入提升复杂策略编译成功率；长期（几千条后）评估微调小模型替代大模型
   - 诚实口径：相同 YAML 在不同时点跑结果会因数据更新而不同，展示层须区分「编译一致」与「结果随数据变化」

### B. 分时（分钟级）回测立项 —— ⏸️ 已挂起（2026-10-11 用户指示）

**挂起原因**：等用户获取到可靠的分钟级数据源后再重启。小样本试点已完成（CR-2026-10-10_minute_data_pilot.md，tests/data_test 40 文件验证 B+ 级、因子引擎零改动可用、回测引擎 gap list G1-G7 与工作量分级），重启时直接读该 CR 文档续接，不要重跑试点。

试点结论速记：数据源是第一前置（现有样本止于 2021-06、B 型缺 amount、复权锚点陈旧）；数据到位后仍需 1~2 天工程出「研究级」单标的分钟回测（G1 订单时间戳保真 + 数据接入层 bar_time + 清洗管线固化），「可信级」（T+1/日界/涨跌停拦截/年化口径）再 1~2 周；全市场分钟回测（G6 向量化重写）不做。tick 级数据已判定不需要（波段策略分钟粒度足够，tick 只对打板/微观结构有意义）。stk_mins 权限未实测（重启时第一件事）。

重启后的原路径（顺序不可跳）：
1. 分钟表结构设计与入库（分钟线体量 ≈ 日线 240 倍，存储方案先评审）
2. 分钟级因子预计算管线（少量因子起步）
3. 引擎日内模式原型：日内进出场、T+1 规则分钟级口径
4. 信号监控从「收盘后批量」向「盘中实时」演进（远期，依赖分时）
- 架构级事项，单独立项，不与 NL 优化混迭代

### 既有挂起项（不变）

深度性能优化（用户指示放最后）、信号监控板块二级选择 UI、重播三处验证边界、付费体系层级/定价（用户暂缓）、结果页操作卡 UI 精修（用户说下周做）、小程序/APP 远景。

### 2026-10-12 公网两项修复（FRM 数据链路 + 板块榜单排序）

- **FRM 风险模块上公网**：根因是 worker 端 engine 收尾钩子生成的 `risk_report.json` 写在 run 目录根部，从未登记进 `record["artifacts"]`，`collect_result_files` 不上传 → ECS `output_dir/risk_report.json` 不存在 → job 页 FRM 模块（UI 早已就位）恒 `has_report=false` 隐藏。修复：`worker/runner.py` 在 `_persist_artifacts` 后把 run 目录的 `risk_report.json` 登记进 artifacts，随 files 通道上传到云端 job 目录根。仅对新 run 生效；历史 job 如需回填可单独做。
- **板块/标签榜单排序**：saas `job.html` 的 `renderTagRank` 原来写死 total_pnl 降序；改为 TAG_COLS + tagSort 状态，列头点击切换排序（板块名/总净盈亏/交易笔数/平均每笔/胜率），null 恒排末位，行点击下钻个股不变。下钻个股表本来就有排序。
- **权限坑补记**（20 号文档踩坑节待补）：方案A 表重建 RENAME 后 PostgreSQL 表级 GRANT 不随迁，`qre_worker_ro` 失去 stock_daily SELECT 导致 job 56 冒烟失败；已重新 GRANT。今后任何表重建必须随迁授权。
- **已知缺口**：alpha191 重算日志告警 `reference.index_daily` 缺 000300.SH 基准 → alpha149/181/182 输出全 NaN；验收后需补指数行情并重算这三因子。
- 8081 lab 与公网的 FRM 均只存在于策略回测（run）层面；个股级 FRM 两侧都没有，属新开发项。

### 2026-10-12 个股 FRM + 个股详情按需生成（QRE-SAAS-SYMBOL-ONDEMAND）

- **个股级 FRM**：`build_lab_symbol_detail` 末尾嵌入 `risk` 节——基于个股区间日收盘价收益（DatetimeIndex，stress 节需要）调 `risk.report.build_risk_report`，轻量配置（var_backtest/bootstrap 关、stress 开）；批量与按需产物都带。前端 symbol.html 新增 FRM 卡片块（VaR/ES 95/99 历史法、EWMA 年化波动率、波动率状态、夏普、最好/最差单日、压力测试最差情景）。
- **按需生成链路**：ECS `POST /api/results/<id>/symbols/<ts>/generate`（幂等：产物在→ready；同父job+股票有未完结任务→复用；否则建 kind=symbol_detail / weight_class=light / priority=10 的任务，params 带 parent_job_id+run_id+ts_code）→ worker `runner._execute_symbol_detail` 从本地 RUNS_DIR/<run_id> 读 status.json，复用 build_lab_symbol_detail 生成 gzip 写回 run 目录 _symbol_details/，走既有 meta/files 通道回传 → ECS api_result_files 完成分支把 symbol_detail 产物复制到父 job 目录 → 前端轮询 `gen-status` 到 ready 后重载。产物缺失时 404 改返回 can_generate=true + 生成按钮（替换原误导性"无交易"文案）。
- **口径备忘**：历史 job 的旧详情文件无 risk 节（前端整块隐藏，不报错）；该股真实无交易时 worker 抛错、gen-status 返回 failed 并允许重试文案。

### 2026-10-12 NaN 序列化修复（symbol_detail 卡"加载中"根因）

risk 节含 NaN（如 GARCH 拟合失败/零方差 sharpe），`json.dumps` 默认把 NaN 写成裸 token = 非法 JSON → 浏览器 `resp.json()` 抛 SyntaxError，load() 中断，页面停在"详情已生成，加载中…"。修复：`worker/runner.py` 新增 `_json_sanitize`（递归 NaN/Inf→None，含 numpy 浮点），批量与按需两条 gzip 路径都应用。已用 node 严格 JSON.parse 验证。**教训：任何产出给前端 fetch 的 JSON 都必须过 _json_sanitize。**

### 2026-10-20 周末交接（token 耗尽，其他 agent 接续指引）

**接手前必读**：根 AGENTS.md + docs/agent/00-21 全部；本周工作细节在 05_PROGRESS.md 2026-10-19/20 各节；commit 前必须同步更新 05_PROGRESS.md（pre-commit 钩子拦截）。

#### 本周完成（全部已 commit+push+ECS 部署核实）
- 经典策略展示页全套（85286a8/5c9319b）+ 滚动器 showcase_roller（5639ae1，工作日 18:10 timer）+ 预览卡简化（e242546）+ 徽章（799f218）。
- 因子图表 TV 风格布局（6799964）：均线 overlay/MACD 合并面板/chip 三态，CR 见 change_requests/CR-2026-10-20_factor_chart_tv_layout.md。
- 布局修复（c8259e5）：overlay 正则下划线 bug + 正则 `||` 链 bug + 家族归组扩展（KDJ/STOCH/AROON/VORTEX/PPO/PVO/s信号对）+ panel 补发 table 字段。
- HTML 禁启发式缓存（ddc7a74）：text/html 加 `Cache-Control: no-cache`。
- 运维备忘：qre-saas-worker（本机 systemd）重启需 `sudo -n systemctl restart qre-saas-worker`；8081 lab 是裸 `uv run qre gui --lab` 进程，改 GUI 代码后需手动重启（曾挂死）。

#### 新发现 bug：回测结果可见性（未复现，待与用户核实）
- 用户报告：job#76（私人回测）链接对游客可见。实测：#76 user_id=6，未登录 curl `/api/saas/jobs/76`、`/api/results/76/summary|chart-data|symbols/<code>` 全部 401——归属校验在码（`_require_completed_result`：本人 user_id / 游客 IP guest_key / showcase 白名单三条通道）。
- 疑似解释（待用户确认观察路径）：a) 另一设备登录了同一账号；b) 看到的是 #74（经典策略白名单，设计内公开）；c) 游客 job 按公网 IP 归属（`guest_key`），同 Wi-Fi 设备共享出口 IP → 游客结果对同网络他人可见（设计使然，但体感像泄漏）。
- 已批准方向（brainstorm 结论，下周实施）：
  1. **端点归属普查**：枚举所有含 job_id 的 GET 端点（worker 通道除外），补 IDOR 自动化测试（他人 job 一律 404/401，不暴露存在性）。
  2. **主动分享机制**：results 加 share_token（只读链接、可撤销、可设有效期），用户点「分享」生成链接；未授权访问一律 401/404。
  3. **游客归属加固**：guest_key 从纯 IP 改为 IP+会话 cookie 双因子，或接受同 IP 风险并在 UI 明示「同网络可见」。
  4. 用户回测结果默认私有；经典策略页是唯一公开通道。

#### 待办清单（2026-10-29 起改为指针，不再另存一份）

**主线 todolist 唯一权威：`docs/agent/14_LAUNCH_ROADMAP.md` §11.8**
（A 已完成 / B 当前可推进 P0-P2 / C 挂起 / D 时间表项 / E 最后）。
本节不再维护第二份清单——两份清单漂移正是「todolist 怎么又变少了」的根因。

**当前下一步（摘自 §11.8 B 段 P0，按序）**：
1. 复权硬契约（同类问题第 4 次复发，游戏重启的前置）；
2. 年化爆表前端目视确认（底层 API 已实测正常：58/920832=5.29%、66/920556=9.46%）；
3. 统计口径全局生效复核；
4. 回测详情隐私隔离回归（游客/会员/分享令牌三路径）；
5. 结果端点 IDOR 普查 + 自动化测试。

**到点必做**：`familyOf` 旧系 MACD 分支退场——条件① 需连续 4 次 `--record` 周扫为 0
（预计 2026-11-02/09/16/23），**11-23 之后**才可删，删前必须先处理后置风险。

#### 2026-10-20 补充：可见性问题结论 + 无权页设计（已批准方向，下周实施）

- **可见性结论（用户确认）**：showcase 白名单 job（74/58/66）全链路公开只读为设计内行为，私人 job（如 #76）401 正常——无泄漏，公开/私有逻辑维持现状。
- **新需求（brainstorm 已批准）**：访问他人/不存在任务时前端停「任务加载中」死等，须改为统一无权页：
  1. 401/404/不存在 三态合一，文案统一「页面不存在或暂无访问权限」（GitHub 式，不暴露任务存在性，防 IDOR 探测）；
  2. 页面按钮：「登录/注册」（主紫）+「返回首页」；游客追加轻提示「登录后可查看并管理自己的回测记录」；
  3. 登录成功回跳原链接，仍无权则再显示无权页，逻辑闭环；
  4. 视觉遵守 12_UI_STYLE_GUIDE（主紫、既有 card 组件、零新色相）；
  5. 否决项：永久加载（现状）、区分"不存在"与"无权限"文案（暴露存在性）、申请权限按钮（无协作场景）。
  6. 范围：job 详情/个股详情/回测记录三处 401/404 处理统一；顺带修「排队中/运行中/失败」状态的加载兜底，消灭一切无限转圈。
- 待办第 1 项「回测可见性核实」已完结（无泄漏）；细化项 1（端点归属普查+IDOR 测试）与项 2（share_token 主动分享）保留在待办，优先级降至无权页之后。

### 2026-10-28 CARD-FROSTED-GLASS 已部署，等待用户验收，未 commit/push

- 全站卡片玻璃化 + 悬停光斑 + ≤4° 倾斜；`static/card-fx.js` 新增，`lab-theme.css` / `night-mode.css` / `base.html` 修改。
- 既有约束全部保持：无新增灰字（R-UI-001）、无外部依赖、夜间生效、reduced-motion 降级、焦点环不遮挡、图表卡不倾斜不发糊。
- 测试 `tests/test_card_fx.py` 18 例；全量 `3006 passed, 24 skipped`。
- 生产已部署，`.tmp/card-fx/` 有截图与 `report.json`。CR：`docs/agent/change_requests/CR-2026-10-28_card_frosted_glass.md`。

### 2026-10-28 FACTOR-QFQ-ANCHOR 已部署待人工验收，未 commit/push

600330 EMA 与 K 线偏离的**根因**修复（用户第三次报同类问题，明确要求"治本"）。

**三层根因**：① 因子表 hfq（raw × adj_factor）vs K 线 qfq@K线末日 的固有口径差，
价格型因子必须除以 K 线最后交易日的 adj_factor，该换算只在实时生成路径存在；
② SaaS API 优先下发 worker gzip 快照且永不失效 → 1013/1013 个存量产物全是旧口径
（线上复扫 `factor_basis` 缺失率 100%）；③ `_latest_adj_factor` 原来无条件取全局最新日，
区间结束后再除权就除错倍数——**这才是"修了又坏"的真因**。

**实证**：600330 `ema_5=113.26` vs qfq 收盘 `21.97`（5.0637 倍），比值全历史恒定；
用产物自身 qfq K 线重算，`ema_hfq/adj(latest)` 与收盘价比值 0.9883–1.1020（EMA5 滞后该有的样子），
rescale 后 1.0000。40 个随机产物：EMA 比值中位数 2.677 → 1.0001，MACD 1.434 → 0.9999。

**修复**：`_latest_adj_factor(conn, ts_code, as_of)` 加 `as_of` + SQL `AND trade_date <= :d`，
调用点传 `dates[-1]`；回归测试 `TestQfqAnchorDate` 2 例。1013 个存量产物 rescale 后回传 ECS
（线上复扫 100% 新口径）。app.py 对缺 `factor_basis` 的产物一律拒发 → 404 + 前端生成按钮
（宁可让用户点一下，不 silent 展示错尺度数据）。测试夹具 3 个文件补 `factor_basis`。

**环境约束备忘（决定了补救方式）**：ECS 无行情库 → 不能重算因子只能改快照；本地 run 产物已清空
（`outputs/gui-console/runs` 空、无 `status.json`）→ worker `_execute_symbol_detail` 不可用，
"刷新详情"按钮对存量 job 实际无效。

**测试**：全量 `3009 passed, 24 skipped`。CR：`change_requests/CR-2026-10-28_factor_qfq_anchor.md`。
**未 commit/push**，建议提交 `fix(data): 因子前复权锚点按K线末日，补救1013个存量产物并拒发旧口径快照`。

### 下一阶段重心（用户 2026-10-28 指定，接在本次验收后）

因子库因子的**别名、呈现方式、复权口径**要固化为因子的元数据属性（类似 C++ 数据成员），
不再每次调用 K 线/因子时临时判断——目标是"未来不想一而再再而三去解决 K 线和技术指标的呈现问题"。

### 2026-10-28 KLINE-ENGINE-EXCLUSIVE 已部署待人工验收，未 commit/push

修复「切 TradingView 视图后 K 线叠加」。**根因**：`#chart-kline` 是同一容器，ECharts 与 LWC
各自只清自己创建的 DOM——`renderKlineLwc()` 只调 `lwcDispose()`（只摘 LWC 节点），从不清
ECharts 实例，`LWC.createChart(el)` 再插一套 canvas 就叠在一起。反向当时没暴露只因引擎开关
处理器里手工补过一次 `lwcDispose()`。

**真实浏览器实测**：修复前 echarts→lwc 后容器 2 个子元素、`scrollHeight` 400→**800**（高度翻倍）；
修复后恒 1 个，8 轮反复切换零 pageerror。

**修复**：新增 `klineDisposeEngines()`（echarts `getInstanceByDom`+`dispose` → 兜底清空容器 →
`symbolKlineChart=null` → `lwcDispose()`），`renderKlineLwc` / `renderKline` / 引擎开关三处全改走它。
**硬规则（写入 12_UI_STYLE_GUIDE §3.16 附近）**：任何往 `#chart-kline` 挂图表的路径，
挂载前必须调 `klineDisposeEngines()`，不得只清自己那一侧。

**测试**：`tests/test_lwc_kline_adapter.py::TestKlineEngineExclusive` 2 例（Node vm 跑真实源码 +
源码合同，已 RED 验证）；四个既有 harness 抽取区扩展（`klineDisposeEngines` 在 `klineResizeBound`
之前，原抽取区不含它）并补 `firstChild`/`removeChild` DOM 桩；全量 `3011 passed, 24 skipped`。

**教训**：模块级 `_DRAW_BLOCK` 常量在构造 page 时就替换掉 `%SOURCE%`，"再替换一次"静默失效，
RED 检查第一版因此测出假绿灯——**RED 检查必须确认替换真的发生**。

CR：`docs/agent/change_requests/CR-2026-10-28_kline_engine_exclusive.md`。
已部署 ECS（MainPID 542952，回滚副本 `/tmp/qre-deploy-20261028T115036Z.bak`）。**未 commit/push。**

### 2026-10-28 TV 化反馈文档已产出（回传逆向 agent）

新增 `docs/agent/TV_FEEDBACK_2026-10-28.md`，对照逆向 agent 报告（`/home/van/dshguide/README-AGENT.md`，
四功能：K 线呈现/作图/高级指标/K 线回放 + 协议层）给出本轮完成度：

| 功能 | 完成度 | 核心差距 |
|---|---|---|
| K 线呈现 | ~75% | LWC 仍是可选试点非主引擎；专业价格格式化框架缺失 |
| 作图 | ~5% | 94 种工具只做 2 种；无端点拖拽/整体拖动/单线 Delete |
| 高级指标 | ~60% | Pine 脚本语言刻意不做（半年量级）；指标参数不可即时改（ECS 无行情库） |
| K 线回放 | ~70% | LWC 重播 adapter（阶段 3）未做；无单步后退；无键盘快捷键 |
| 协议层 | N/A | 不接 TV 服务，数据源自有 pgsql + tushare 日更 |

文档内含**三个待逆向 agent 回复的问题**：Q1 MACD DIF/DEA/HIST 是否真各自坐标系（用户反复反馈，
代码逻辑上已同 grid/yAxisIndex，需浏览器判据）；Q2 下轮主攻 LWC 扶正还是继续增强 ECharts（我方倾向后者）；
Q3 作图边界（我方建议只补 demo 已有三项，不扩工具种类）。
结构性原因已记录：`symbol.html` / `replay.js` / `game.html` 三处各自拼 grid/yAxisIndex，
只有 `plan()` 归组共享——display 合同统一了归组但没统一 option 组装。

### 2026-10-28 PERF-METRICS-CONTRACT 已实施待人工验收，未 commit/push

三项需求（策略/个股平均持股周期 + 逐笔持股周期列 + α/β/IR）全部落地。

**核心决策：前端算**。本地 run 产物已清空 + ECS 无行情库 → 后端补算对存量产物不可行；
前端从快照内已有数据现算（job 用 `benchmarks`，symbol 用 `kline` 买入持有），
**1013 个存量产物零重跑立即显示**。代价是 JS/Python 双实现，
用 `tests/test_perf_metrics.py` 的交叉验证锁死（容差 1e-9，两次 RED 验证）。

**口径合同 = `docs/agent/24_PERF_METRICS_CONTRACT.md`（唯一权威，必读）**：
rf=3%、ann=252；Sharpe/β/IR/Jensen's α 公式与 `risk/performance.py` 逐条对应；
基准规则（策略级=第一个非空 closes 指数，个股级=区间买入持有该股）；
Sharpe 不重复展示（两处已有引擎口径）。

**展示**：job `#metric-strip` 第 7 张「平均持股周期」+ `#ra-strip`（α/β/IR）；
symbol `#sum-strip` 加「平均持股周期」+ 交易表「持股周期」列 + `#ra-strip`（α/β/IR）。
三项全 null → 整块隐藏，不留空壳。

**已知限制（已告知用户）**：存量 job 交易数 >500 且 DB `results.summary` 无新键 →
平均持股周期显示「—」（新回测全部有值）；存量 symbol 的持股周期与 α/β/IR 立即可用；
前端 α/β/IR 与后端 `risk_report.json` 口径不同（净值曲线差分 vs 引擎日收益序列），
数值可有差、方向应一致，已在 tooltip 与 24 号文档声明。

测试：`test_perf_metrics.py` 10 passed；相关 5 文件 154 passed；全量 `3018 passed, 24 skipped`。
CR：`change_requests/CR-2026-10-28_holding_period_and_risk_adjusted.md`。未 commit/push。

### 2026-10-28 LWC-LEGEND-TOGGLE 已部署待人工验收，未 commit/push

TradingView 视图下图例两个 bug 已修。**根因**：① `setChipState(key, on ? 'hidden' : (states[key] || 'pane'))`
在已隐藏时 `states[key]` 就是 'hidden'，又写回 hidden → `__vol__`/`__marks__` 死锁；
② 图例从 `plan.overlays`/`plan.panes` 建，而 `plan()` 对隐藏组 `return` 不入这两数组 →
因子一藏连 pill 都没有。**修复**：`pill()` 加 `restore` 参 + 点击**实时读状态**（不用闭包 `on`，
防支路不重建图例时卡死）+ 图例改从 `plan.chips` 建（与 ECharts 路径 `renderFactorChips` 同源）。

**这是 LWC 专属回归**：ECharts 路径的 chip 本来就正确（`plan.chips` + 循环取模），
所以只有切到 TradingView 视图才暴露。教训：**双引擎下同一交互有两条实现，改一条必须回归另一条**。

测试 `TestLwcLegendToggle` 3 例（含 RED 验证）；`test_lwc_kline_adapter.py` 13 passed；
全量 `3024 passed, 24 skipped`。真实浏览器：5 pill、成交量/EMA5/MACD 往返全通、
隐藏后 pill 不消失、零 pageerror。CR：`CR-2026-10-28_lwc_legend_toggle.md`。
已部署 ECS。未 commit/push。

### 2026-10-28 CARD-UNIFY 已实施待人工验收，未 commit/push

详情页小卡条白紫混杂 + 5/3/3 难看的问题已修。**根因**：`#ra-strip`（α/β/IR）与两个重播条
不在原紫底名单里，背景落 `.metric-card{background:#fff}`、布局落 lab-theme 的
`.metric-strip{display:grid;repeat(6,1fr)}`（3 卡占半行），与 `#sum-strip` 的 auto-fit 5 列
叠加成 5/3/3。**修复**：六条统一 flex + `--tint` 紫底 + 两档 min（密集 130px / 简介·ra 250px），
删 grid 死代码。**130px 是实测值**（job `.container` ~1000px，150px 会退化成 6+1 孤行）。

**硬规则（新增小卡条必须遵守）**：新 ID 要同时进 flex 规则和紫底规则，
`TestMetricStripStyleContract` 会抓；否则回落白底 + 半行。

测试：新增 4 例源码合同（RED 验证通过）；`test_perf_metrics.py` 14 passed；
全量 `3028 passed, 24 skipped`。真实浏览器 job/symbol × 1440/1024/375 全通过：
背景全 `rgb(241,237,248)`、行内等宽、非末行填满、无溢出，symbol 1440 呈 4+4+3；
α/β/IR、平均持股周期、LWC 图例往返复验均未被破坏；零 pageerror。
CR：`CR-2026-10-28_card_unify.md`。未 commit/push。

### 2026-10-29 CARD-CLASS 已实施待人工验收，未 commit/push

用户推翻上轮紫底设计，定稿「白底紫框 + 中性紫/盈亏红绿」，并要求四类小卡统一为一类。

**根因**：这类卡一律由 `.metric-card` 渲染，但样式散在三处——base 内联（白底灰框 +
上轮六条指标条紫底）、lab-theme（`.metric-strip .metric-card` 白底 +
`.risk-cards .metric-card` **粉底粉框**）、两个模板 `wc()` 的**内联强制色**。
上轮只并了六条指标条，漏了 `.wear-cards`/`.risk-cards` → 白/紫/粉混搭。

**修复**：新建 `static/card-class.css` 作为**唯一权威**（在 lab/night 之后加载，
同特异性后加载胜出——压住 lab-theme 粉底粉框的唯一机制）；基类用容器类选择器提特异性；
`.pos`/`.neg` 必须 0,3,0 提级否则被基类压住；删 base 内联旧规则与 `wc()` 内联色；
磨损条毛/净收益 6 处按盈亏上色。

**硬规则（写进 12_UI_STYLE_GUIDE §3.18）**：改这类卡只改 card-class.css；
新增小卡条只把容器 ID 加进它的 flex 规则；禁止内联强制色；禁止 ID 级背景覆盖。

测试 `TestMetricStripStyleContract` 8 例（RED 两次）；`test_perf_metrics.py` 18 passed；
全量 `3032 passed, 24 skipped`。真实浏览器 job/symbol × 1440/1024/375 + 磨损/风险条全通过
（job 风险 4 卡全绿——VaR/ES 是损失）；α/β/IR、平均持股周期、LWC 图例复验一致；零 pageerror。
CR：`CR-2026-10-29_card_class.md`。未 commit/push。

### 2026-10-29 CARD-CLASS-GLASS 已实施待人工验收，未 commit/push

用户追改：小数据卡从「白底紫框」改为「白底磨砂玻璃」（.blur(28px) saturate(140%)、
白 45%–60% 透明、1px 半透明白描边、顶部内侧细高光、圆角 24px、大而柔的紫投影）。

**关键判断：不新造轮子。** `lab-theme.css` 早有 `--glass-*` token 且 `.card`/
`.chart-box`/`.big-link` 都在用；night-mode 暗色玻璃覆盖名单与 card-fx 的 `TILT_SEL`
本来就含 `.metric-card`——设计意图一直是玻璃，只是 CSS 没跟上。故只改 card-class.css，
token / night-mode / card-fx / 模板不动。

**硬规则补充（12_UI_STYLE_GUIDE §3.18）**：这类卡的背景必须
`background-color:var(--glass-bg)` + `background-image:var(--glass-sheen)` 拆写，
禁用 `background` 简写（会重置 background-image 抹掉 sheen）；`backdrop-filter`
要 `-webkit-` + 标准两行；圆角用 `--card-radius`(24px)。

测试 `test_all_cards_frosted_glass` 逐项断言（含交叉断言 `--card-radius:24px`）；
`test_perf_metrics.py` 18 passed；全量 `3032 passed, 24 skipped`。
真实浏览器六组合 + 磨损/风险条：玻璃五要素全一致、数值色三分、布局不变、
零 pageerror。CR：`CR-2026-10-29_card_class_glass.md`。未 commit/push。

### 2026-10-29 AVG-HOLDING-TOOLTIP 已实施待人工验收，未 commit/push

用户问存量 job 为何没有平均持股周期。**结论：没有数据源可以重算**——
`results` 行早于该字段（2026-10-28 新增）、`trades.sampled=true`（极值样本不可算均值）、
本地 run 产物已清空、SaaS 库无交易表、symbol 快照只覆盖被查看个股。新回测自动有值。

已做：tooltip 说清成因；两条测试锁死 `build_lab_chart_data` 与 `SUMMARY_METRIC_FIELDS`
链路并规定缺字段必须是 None；浏览器断言三路径。另修 `node -e` ARG_MAX
（symbol.html 已 107KB，嵌进 `-e` 超 MAX_ARG_STRLEN 128KB）→ 改临时文件。

**待用户决策**：是否接受存量 4 个全期 job 的平均持股周期显示「—」。
若不接受，唯一办法是重跑这 4 个回测（成本高，且用户此前要求暂不跑全量回测）。

全量 `3033 passed, 24 skipped`。CR：`CR-2026-10-29_avg_holding_tooltip_and_argmax.md`。
未 commit/push。

### 2026-10-29 RISK-STRESS-LABELS 已实施待人工验收，未 commit/push

用户报 FRM 压力测试缺 "2018 单边熊市" "2024 小微盘流动性危机" 两组。**根因是 ECharts
category 轴 `interval:'auto'` 的隔项隐藏**，不是数据缺失——后端 4 个情景数据俱全，
只是第 2、4 个的轴标签被藏，只剩光柱。

修复：`interval:0` + `hideOverlap:false` 强制全显；轴标签取冒号前短名；
tooltip 补回完整描述 + n_days。lab_result.html 与 job.html 两处同改。

测试 `TestStressAxisLabels` 3 例（RED 验证通过）；全量 `3036 passed, 24 skipped`；
真实浏览器用生产 job 58 数据验证 4 情景全显示，截图 `.tmp/perf-browser/stress.png`。
CR：`CR-2026-10-29_risk_stress_axis_labels.md`。未 commit/push。

### 2026-10-29 REGIME-THRESHOLDS + DeepSeek UI/UX 派单，未 commit/push

**FRM 波动率"均匀"问题结论：数据没错。** `REGIME_QUANTILES=(1/3,2/3)` 按自身样本
三分位切分，三桶恒等于各 1/3——生产 4 个 job 全部 33.3%/33.3%/33.3%。
原展示只平铺三个计数所以不携带信息。已加 `thresholds_annual` 让"低/中/高"有可读含义。

**DeepSeek UI/UX 任务书已派发**（`change_requests/TASK-2026-10-29_deepseek_uiux.md`）：
A 波动率展示改造 / B 收益对比图统一（抽 `equity-chart.js` 共享模块，防双实现漂移）/
C 全局尺寸（wrap 1280→1600、body 15→16px、div 间距与内边距全面放大、图表 +60px）。
建议顺序 A→C→B。DeepSeek 不 commit/push，完成后 Kimi 复核。

测试：相关 56 passed；全量 `3036 passed, 24 skipped`。未 commit/push。

### 2026-10-29 A 项 VOL-REGIME-DISPLAY 已实施待人工验收，未 commit/push

DeepSeek UI/UX 任务书 §A 的第一项完成。FRM 波动率状态不再打印英文枚举与无意义计数：
GUI 视图透传 `regime_thresholds`（`lab_result.py` 1 行），新增共享模块
`static/vol-regime.js`，job.html / lab_result.html 同改，状态行显示三档年化边界，
计数降级到 hover tip。旧产物（无阈值）优雅退化。

测试：`test_vol_regime.py` 13 例；三文件联跑 134 passed；全量 3046 passed / 3 failed
（1 条本次漏注入已修；2 条 `test_saas_public_beta_ops` 为 00:0x 跨日 flake）。
浏览器实测（1440/375 两视口 + 旧产物 + lab 页）全部断言通过，截图 `.tmp/vol-browser/`。
下一步：C 项（全局尺寸），再 B 项（收益对比图统一）。
CR：`CR-2026-10-29_A_vol_regime_display.md`。未 commit/push。

### 2026-10-29 C+B 项已实施待人工验收，未 commit/push

`TASK-2026-10-29_deepseek_uiux.md` 的 A→C→B 三项代码全部落地，A 已于上段记录。

**C 全局尺寸**：版心 `1600px`（`.wrap`/`.topbar-inner`/`.container` 同改，padding 20px），
`body` 16px，`.chart-box` / `.card` padding 加大、栅格 gap 14px、数值 20px/16.5px，
图表统一 +60px，K 线 `520 / 480+n*160`、grid left 68，窄屏 12px 与顶栏 12px。
浏览器 60 次加载 `ALL OK`、0 失败、0 pageerror，截图 61 张（`.tmp/size-browser/`）。
CR：`CR-2026-10-29_C_global_size.md`。

**B 收益对比图**：新增 `static/equity-chart.js`（243 行）作为 job/symbol 两页唯一出口，
策略紫 `#6750A4` + 回撤 `#d43030` + 六基准色，主图/回撤 52%+16%（无回撤 72%），
策略实线 2px、基准虚线 1.2px。symbol 页删双 Y 轴与「净值(元)」。
`tests/test_equity_chart.py` 23 passed；`test_saas_chart_a_fix.py` 10 passed。
CR：`CR-2026-10-29_B_equity_chart.md`。

**当前测试态**：全量 `1 failed, 3082 passed, 24 skipped in 152.19s`
（`.tmp/full_pytest_c.log`）。唯一失败 `test_trading_game_web.py::
test_template_has_turn_based_layout_without_autoplay_or_shared_chips` 归因于并行任务
T1 在 `game/templates/game.html` 引入 `/static/factor-layout.js`，与 A/B/C 无关；
该断言是「游戏页不共享 SaaS factor 逻辑」的契约，需 T1/产品决定是否放宽。
交接基线 `2 failed, 3047 passed` 中的两条 `test_saas_public_beta_ops` 跨零点 flake
本轮已自行转绿。

**待人工验收**：四个视口的视觉观感（本工具链无 ReadMediaFile，只有 DOM/几何断言）；
B 项策略线用紫而任务书写蓝是否符合预期；`game.html` 那条约定的取舍。
未 commit/push。

### 2026-10-29 复核补丁完成（子 agent 核验 A/C/B，全量全绿，待人工验收）

**当前状态：三项实现 + 两处复核补丁都在工作树，全量 `3083 passed, 24 skipped, 0 failed`。**

本轮核验发现并修复的真实缺陷（细节见 `CR-2026-10-29_A_vol_regime_display.md` §7、
`CR-2026-10-29_B_equity_chart.md` §8）：

- A：`lab_result.html` 的说明机制**整块失效**——`base.html` 不加载 `lab-ui.js`，
  `window.LabUI` 不存在；`volTxt` 是死变量、说明是 `.opt` 灰字。已补 6 处，
  hover/focus 的 `tip-pop` 实测 `display:block`。
- B：`job.html` / `symbol.html` 基准按钮初态缺 `aria-pressed`/`.active`
  （`syncButton` 在 `btns[code]` 注册之前被调用）。各移 2 行；实测 `true/false`、点击反转。
- C：无代码改动；本轮用**当前模板**重渲染 10 个页面后复跑，`ERRORS: 无 / FAILS: 0 /
  ALL OK 60 runs`（body 16px、版心 1600、lab 图表 480/300/280、375px 无横溢）。

**测试态**：全量 `3083 passed, 24 skipped, 4 warnings in 153.72s`，零失败。
`TestNoAdminLinks` 三条曾红，隔离 9 passed / 整文件 94 passed / 全量通过 ⇒ flake。

**待人工验收（只有人能判断）**：
1. 四视口视觉观感（本工具链只有 DOM/几何断言与截图，无 ReadMediaFile 人眼复核）：
   `.tmp/vol-browser/*.png`、`.tmp/equity-browser/`（若生成）、`.tmp/size-browser/screenshots/`。
2. 任务书与实际不符但**已决策、勿回退**：B 策略线紫 `#6750A4`（任务书写蓝）；
   C `.chart-title` 实际 15.5px（任务书写 13→14）。
3. 遗留：`card-class.css` 的 `#sum-strip/#ra-strip` 280px 与 640px 断点未逐行确认；
   `game.html` K 线 pane 仅单测覆盖。

**未 commit / 未 push / 未部署 ECS**（按派单约束）。`AGENTS.md` 规则 12 的
「先部署后验收」若仍需执行，由主线决定。
### 2026-10-29 T6 LWC-FROZEN 已实施待人工验收，未 commit/push

TV_ROUND2 T1–T6 **全部完成**。T6 按逆向侧 §4 冻结 LWC 试点：入口移除、
`klineEngine()` 恒 echarts + 一次性清理存量选择、代码退化为休眠/防御态、
阶段 3 不做。理由：pane 动态管理成本 + 样式差距论。

**TV_ROUND2 收官状态**：
- T1 共享 option 映射层 ✅（QRE-KLINE-PANE-OPTION）
- T2 专业价格格式化框架 ✅（price-scale.js，轴宽恒定/4 mode/1-2-5）
- T3 回放后退+键盘 ✅（后退按钮 + 空格/←→）
- T4 画线交互补完 ✅（端点拖拽/整体拖动/单线 Delete/持久化）
- T5 指标参数网格前端 ✅（klinePlanFactors 统一出口）
- T6 冻结 LWC ✅

**待补验证**：T3 光标移动、T4 画线交互未在我方浏览器 harness 中驱动成功
（step5 将 distToSeg 等收入闭包且重写点击路径），需人工或改进 harness 后补。
全量 3138 passed, 24 skipped。

### 2026-10-29 UI 四项修正待人工验收，未 commit/push

用户逐条反馈后实测：C 项 CSS 本就全部生效（1600/16px/gap14/28px），但
① 三等分柱状图真没删（A 项只加了文案）② width 幅度不够（1600→1920）
③ 字号只 +1px（→17px/m-value 19px）④ **大 div 内部 header→正文间距一直 6px 没动**
（→14px）。③ EMA 独立 K 线之外**未能复现**，需用户给具体 job/symbol 链接。

全量 3138 passed（1 个既有顺序型 flake）。

### 2026-10-29 UI 四项修正已 commit `7945d13` + push + 部署 ECS；追加 EMA 根因修复已部署、未 commit/push

**批次 1（已 push）**：commit `7945d13` —— 删波动率三等分柱状图（job.html 与
lab_result.html 两处 renderRiskVol）、width 1600→1920、body 17px、
chart-title 16.5px/mb 14px、m-label 14px、m-value 19px、密集条 130→150px、
sum/ra 卡 padding 16px 18px。5 文件 sha256 与 ECS 一致；真实浏览器线上实测
containerW=1920 / bodyFont=17px / chart-title 16.5px+14px /
`#chart-risk-vol` 无 canvas 且 display:none。

**批次 2（已部署 ECS，按派单约束未 commit/push，等用户验收）**：
QRE-FCT-CHIP-STATE-VISIBLE。EMA「跑到 K 线外面」根因 =
`localStorage['qre_fct_<key>']` 持久化的 chip 态跨任务永久生效，而旧 chip 只有
配色差异、无文字说明，用户误点一次即无法自知也无法恢复。默认分类与渲染均正确
（生产 job_78 真实因子喂真实 factor-layout.js：overlays=[ema_5,ema_20], panes=[]）。
修复：chip 文案带态（`ema_5·叠加/独立/隐藏`）+ 末尾「重置布局」钮
（`fctClearPersistedStates()` 清全部 `qre_fct_*` 后重渲染）；
lab-theme.css 加 `.fct-chip-reset`（dashed+透明底），night-mode.css 显式还原
夜间样式。新增 tests/test_fct_chip_state_visible.py 3 passed。

**下一步**：等用户验收。若用户点「重置布局」后 EMA 仍独立于 K 线，才需继续深挖
（届时要具体 job/symbol URL）；否则本条闭环，再 commit + push 批次 2。
### 2026-10-29 DeepSeek 第 2 轮 UI（A 密集字号 + B 公网审计）已实施，待 Kimi 复核/用户验收，未 commit/push

派单 `TASK-2026-10-29_deepseek_ui_round2.md`。CR 两份：
`CR-2026-10-29_dense_font_scale.md`、`CR-2026-10-29_public_ui_audit.md`。

**A（16 行，2 文件）**：`saas/templates/base.html` `table` 13→14px，`label`/`.muted`/
`summary`/`.chart-empty`/`.bench-bar`/`.tag-tabs button`/`.btn-sm` 13→13.5px；
`static/lab-theme.css` `table.tbl` **14.5→14**、`.tbl th` 13.5→14、`.detail-table`
13.5→14、`.detail-table th` 13→14、`.btn-sm` 12.5→13.5、`.label-inline` 12.5→13.5
（`new.html:739` + `strategy.html:60` 在用）、`.chart-empty` 两处 13→13.5。
后者与任务书 13px 假设不符（实测 14.5），保留会与 `.tbl th` 倒挂。
新增 `tests/test_ui_dense_font_scale.py` 11 passed（先 RED）。

**B（九页 × 八条）**：唯一真实修复 = `profile.html` 分享卡 44 字灰段 →
`<h2>` 内 `tip-trigger`（`.opt` 10→9，`probe_profile` 四组合
hover/focus/aria 全绿）。其余：真实 tips 134 条 0 失败（`audit_b.json` 的 job
`tipHover.first=null` / 3 处 `tipFocus` 为合成事件 + `disabled` + 折叠区假阳性）；
375 无横溢；dark `low<4.5`=0；chip 注入验证三态 + 重置钮（真实环境 `factors=None`）；
job `chart-main` x 轴 `show=false` 为刻意设计。
未改并记录：light muted 2.9:1（色板冻结）；`admin.html` 99 处 `.opt` 未审计
（9090 隧道指向公网，管理台未测渲染可见性）；暗色 `#3A3170` 三组 metric-card
（`night-mode.css:51-54`，blame b4d785e8，既有不一致）；`.fct-chip-reset` 11.5px（他人改动）；
规则 3 死按钮未逐点核。**注意：早期「admin `.opt` 实测 0」无可复现证据，不要引用。**

全量 `3158 passed, 24 skipped`。**下一步**：Kimi 复核 → 用户验收 → 再决定
commit/push + ECS 部署；本轮按派单未 commit/push/部署。
### 2026-10-29 TV_ROUND3 R3-1~R3-5 全部完成，未 commit/push/部署 ECS

按 `docs/agent/TV_ROUND3_TASKS_2026-10-29.md` 顺序执行完毕，回传
`docs/agent/TV_ROUND3_ANSWER_2026-10-29.md`。全量 **3170 passed, 24 skipped**。

| 项 | 结果 |
|---|---|
| R3-1 | MACD HIST 零基线 + 单 pane 20.25%→25%；判据结构零回归；`klineGridSpec` 收敛为共享层壳 |
| R3-2 | T3/T4/game 三项补验全部真实浏览器通过（**认知纠错已认领**）；修 2 个真 bug：`QRE-REPLAY-LEGEND-SELECTED`（K 线重播每帧 pageerror）、`QRE-DRAW-RESTORE-TDZ`（画线从不恢复） |
| R3-4 | 删 `static/chart-core/` + 276 行死代码，省 **214 KiB** 传输；`symbol.html` 2570→2294 行 |
| R3-5 | 注册表 `extra_aliases` 8→14（旧系 MACD 名映射新系 canonical）；数据字典 §4.1 定调 |
| R3-3 | **前提纠正**：MACD/RSI 参数变体数据侧早已完工；真缺口在产物侧，与 15 MiB 上限（job 78 已 17M 打满）冲突 |

**待用户决断（不自行推进）**：per-symbol 产物是否下发参数变体——加变体使产物体积约
翻倍、15 MiB 上限下个股覆盖数减半；与「稳定性第一」冲突。

**下一轮候选**（ANSWER §8）：定产物侧取舍 / game 判据纳入常规回归 /
模板改动提交前跑 `node --check` / 约定旧系 MACD 分支退场时点。

### 2026-10-30 TV_ROUND4 R4-1~R4-4 完成，已 commit `8789a15` + push（ECS 未部署）

按 `docs/agent/TV_ROUND4_TASKS_2026-10-29.md` 顺序执行，回传
`docs/agent/TV_ROUND4_ANSWER_2026-10-30.md`。全量 **3205 passed, 34 skipped**。

| 项 | 结果 |
|---|---|
| R4-1 | 四类模式清扫 12 个文件。A 类 13 条静默 catch 全枚举，**实测抓出 2 处无理由注释已补**；B 类静态 0 前向引用 + 冷启动预置**全部 7 个持久化键**实测全恢复；C 类签名 0 命中（`markLine: undefined` 字面同形但实测不炸，判定标准细化为"消费方是否不解引用"）；D 类真实浏览器 7 段热路径零 pageerror |
| R4-2 | 判据输出加 `ENV` 段（pane 几何/容器像素/视口/DPR），symbol 与 game 双覆盖；一行化入口 `.tmp/perf-browser/tv_check_all.sh`。**自我修正**：入口最初写"跑 before+after"，但 before 需 git stash、脚本不动工作区，两次输出逐字节相同——已改为只跑当前代码，假对照比没对照更坏 |
| R4-3 | `tests/test_template_inline_js_syntax.py` 27 passed（参数化到每个模板×script）；**事故写法红灯复现成功**（注入 R3-4 那次删穿函数体 → 1 failed；恢复 → 27 passed） |
| R4-4 | `deploy/saas/scan-macd-legacy-names.sh` 周扫；首扫 1013 产物中 **496 个含旧系名**（job 58:263 / job 66:233）→ 不满足退场条件①。政策写入 `20_DATA_DICTIONARY_DAILY_MINUTE.md` §4.1.1（事件触发制替代日历制） |
| R4-5 | **用户已口头裁决选 A**（"R3-3 保持灵活性"）→ 产物侧维持原状，未动 `_strategy_factor_specs`、未改 15 MiB 上限 |

**新增守卫测试**：`tests/test_no_silent_failure_patterns.py` 8 例（A/B/C/D 四类防回归）。

**待用户/后续**：① 周扫 timer 落地（否则"连续 4 次"无从计数）；② 退场条件②
（旧 job 归档/过期）目前无机械判定方式，建议定义保留期（如 90 天）让其可脚本化；
③ §7 两个确认请求等逆向侧回复（C 类判定标准细化 / A 类注释纪律是否进 AGENTS.md）。
### 2026-10-29 DeepSeek UI 第 3 轮（字号 +2px / 间距放大 / line-height 冻结）已实施 + 复核，待用户验收

按 `docs/agent/change_requests/TASK-2026-10-29_deepseek_ui_round3.md` 执行，
CR `docs/agent/change_requests/CR-2026-10-29_ui_round3_font_spacing.md`。

| 项 | 结果 |
|---|---|
| 改动面 | 18 文件（+314/−286）：3 个样式表（`lab-theme` 主体 / `card-class` / `night-mode`）+ 11 个 SaaS 模板内联样式 + 4 个测试字号/间距断言。无 DOM 结构、无 JS 逻辑改动 |
| 字号 +2px | body 19 / table 16 / `.chart-title` 18.5 / `.m-label` 16 / `.m-value` 21 / `.page-head p` 17.5 / `.opt` 14.5，模板内联全族同步 |
| 间距 | `.card` 30/32、`.chart-box` 26/28、`.metric-card` 20/22、`.metric-strip` gap 18 / mb 28、`.page-head` mb 28、`.tbl td` 14/14 |
| line-height | **零改动**：commit diff 中 44 行含 line-height（22 删 22 增），两侧 11 档值分布 `DISTRIBUTION_IDENTICAL`；`.tmp/ui-round3/lineheight_check.py` 亦为 `EQUIVALENT` |
| 4 项补修 | 裸 `th,td{padding:8px}`→`13px 14px`；job brief-line margin 16/20；≤400px 导航改横滚（修 375 `doc=410` 横溢）；`verify.py` 四处断言口径 |
| 浏览器 | 九页 × 3 视口 × 2 主题 = **54 组合真实 Chromium 0 失败**，裁切 0、横溢 0、console.error/pageerror 0 |
| 测试 | `node --check` 7 块 0 失败；全量 **3205 passed, 34 skipped, 6 warnings**（164.09s，exit 0） |
| 提交 | 本 agent 未 commit/push/部署；改动被并行 `8789a15`（13:04）一并提交并已到 `origin/master`。**ECS 未部署** |

**待用户验收**：1920/1440/375 三视口下字号观感；375 导航现在是可横滚单行。

**下一轮需处理**：`12_UI_STYLE_GUIDE.md` 字号基线过期（body 17 / table 14），
本轮按边界只提示不改；`symbol.html` 的 404 控制流建议改 200+`ok:false`。
### 2026-10-30 TV_ROUND5（收官轮）R5-1~R5-4 完成

按 `docs/agent/TV_ROUND4_TASKS_2026-10-29.md` 的收官轮任务书
`docs/agent/TV_ROUND5_TASKS_2026-10-30.md` 执行，回传
`docs/agent/TV_ROUND5_ANSWER_2026-10-30.md`。

| 项 | 结果 |
|---|---|
| R5-4 | `.tmp/perf-browser/probe_markline_undef.py` 落盘（结论行写入文件头），运行 `threw:null / pageerrors:0 / PASS`；`test_no_silent_failure_patterns.py` 8 → **11 例**（新增消费方语义三例：markLine 不许改 / probe 必须存在 / legend 写法保持） |
| R5-1 | `AGENTS.md` 新增 **Silent-Failure Discipline**（4 条，含证据位置必须真实存在）与 **TV Acceptance Checklist**（`tv_check_all.sh` 提交前验收）两节 |
| R5-2 | `deploy/systemd/qre-macd-legacy-scan.{service,timer}` 已安装并 enable，每周一 03:17（Persistent）；`scan-macd-legacy-names.sh` 加 `LEGACY_RETENTION_DAYS`（落地时默认 90，**用户 2026-10-30 确认为 15**，见 R6-2）+ 每 job 年龄与过期判定，**两条退场条件均可机械判定**；timer 首跑成功；数据字典 §4.1.1 同步 |
| R5-3 | `docs/agent/TV_FINAL_REPORT_2026-10-30.md` 收官报告：记分卡（K线 95 / 作图 90 / 指标 95 / 回放 95）+ 8 条有意偏离 + 资产清单 + 稳态机制 + 三个收官数字 |

### 2026-10-30 ROUND6 收官签收回传（R6-1 证据链持久化 + R6-2 保留期 90→15）

逆向侧 `TV_ROUND6_TASKS_2026-10-30.md` 是**收官签收轮**：它在我们环境从零跑了完整
核验（`tv_check_all.sh` 六阶段 / 守卫测试 38 passed / 周扫独立复跑 496-1013 /
probe 落盘 / AGENTS.md 两节 / timer enabled），结论「TV_FINAL_REPORT 数字真实、
结构完整、偏离清单诚实，TV 化按 ROUND1 范围判定收官，无保留意见」。
**R6 之后 TV 线不再有轮次任务书**，只剩维护期动作。

**R6-2（用户确认值落地）**：`LEGACY_RETENTION_DAYS` 90 → **15**（用户 2026-10-30）。
改 service `Environment=` + 脚本 4 处默认 + 数据字典/收官报告/本文件同步；
`/etc/systemd/system/` 的 unit 是副本，**必须覆盖后才 daemon-reload**
（只改仓库文件时 `systemctl show` 仍显示 90，实测踩到）。退场窗口
2027-01-22 → **2026-11-08**（提前 75 天）。

**R6-1（周扫日志证据链持久化）**：方案 1 + 3 组合——`LOG=` 挪到仓库内
`deploy/saas/macd-legacy-scan.log`（`.gitignore` 加 negation；
**negation 行尾不能带 `#` 注释**，git 会把注释吃进 pattern，`git check-ignore` 复验才发现），
unit `StandardOutput/Error` 改 `journal`（原先 `append:.tmp` 使 journal 无条目，
方案 3 单用不成立），守卫测试 `TestLegacyScanEvidenceLogPersistent` 3 例。
`.tmp/macd*` 两个日志已删（内容为证据日志子集），清理后条件① 计数依据仍完整可查。

**踩坑记录**：`.gitignore` 的 negation 行尾注释会被吃进 pattern——
以后加 negation 一律注释单独一行。

### 2026-10-29 MACD 旧系产物归档（用户裁定「归档」）+ QRE-SAAS-ARTIFACT-ARCHIVE

`legacy_total==0` 不能靠等——15 天过期只满足退场条件②，产物文件还在 ECS 上，
周扫照样读到旧列名。用户 2026-10-29 在「保留分支 / 归档退场 / 重跑旧 job」中选**归档**：

- `/srv/aguhuice/uploads/job_{58,66}/_symbol_details`（263+233 个 gzip，45MB）
  `mv` 到 `/srv/aguhuice/archive/job_{58,66}/_symbol_details`（同盘秒级、可回退）；
- 配套 `QRE-SAAS-ARTIFACT-ARCHIVE`（app.py）：`_symbol_detail_dirs` + `_find_symbol_detail`
  把查找顺序改 **live → 归档**（归档根缺省 upload_root 兄弟目录 `archive/`，
  `SAAS_ARCHIVE_DIR` 可覆盖），`api_result_symbol_detail` 与 `_symbol_detail_ready`
  都走它——58/66 是公开展示的经典策略，归档 ≠ 下线，详情页必须继续可读；
- 归档后周扫 `scanned_files 1013→517`、`legacy_total 0`、条件② 满足；
  详情页抽样 12+12 只全 200/ok:true，`/saas/showcase` 200；
- 单测 `TestSymbolDetailArchiveFallback` 4 例（缺省归档根 / 显式覆盖 / live 优先 /
  两者皆无仍 404+can_generate）；
- **时间表**：条件① 只计 `--record` 周扫，4 个零预计 2026-11-02/09/16/23，
  **11-23 之后**才可删 `familyOf` 旧名分支；
- **后置风险**：归档产物因子名仍是旧系，删 `familyOf` 旧名分支会让 58/66 详情页退回
  「三指标各自独立副图」——删前必须三选一（展示层窄化映射 / 改写归档 gzip / 重跑），
  见 `change_requests/CR-2026-10-29_artifact_archive.md`。

### 2026-10-29 本周工作交接文档（25_WEEKLY_HANDOFF_2026-10-29.md）

Kimi 接手主 Agent 以来（2026-10-26 起，47 个提交）的全部成果/失误/现状变更
已收敛到 `docs/agent/25_WEEKLY_HANDOFF_2026-10-29.md`，并加入 AGENTS.md 必读清单。
**下周接手先读它**，尤其是 §2 的 12 条失误与复查点：
改过 DB 行情数据（纪律：源数据只读）/ 年化爆表未查全（66 号 920556 仍 5.05e+12%）/
统计口径只修 58/66 / 复权问题多次复发（待做硬契约）/ FRM 波动率回归 +
threshold 绝对轴未验证 / 平均持股周期空值 / 小游戏指标错乱挂起 /
子 agent 交付质量（验收标准不具体就部署）/ 两个环境坑（/etc unit 副本、
gitignore negation 行尾注释）/ 夜间模式旁路 / 分享链接回归 / 隐私隔离待确认。

### 2026-10-29 P0-1 因子复权口径硬契约（QRE-FACTOR-BASIS-CONTRACT）

价格型因子与 K 线差一个复权倍数的问题**第 4 次复发**后的治本项（用户批准启动 P0）。
前三次都只修「换算公式」，没有任何地方强制记录「这个产物换算过没有、按哪个口径」——
缺字段时读取侧静默 `data=None`、worker 侧单股失败静默 `continue`，线上零痕迹。

- 新增单一权威模块 `src/quant_research_engine/factor_basis.py`
  （`FACTOR_BASIS_QFQ_ANCHOR_V1` / `KNOWN_BASES` 白名单 / `basis_reason()` / `is_known_basis()`）；
  `lab_result.FACTOR_BASIS_QFQ_ANCHOR_V1` 改为 re-export，别处硬编码字面量有测试锁。
- 契约三条：生成侧必带已登记口径（带不上报错）/ 读取侧缺失**或未登记**一律拒发 +
  WARNING 留痕 / 运维侧 `deploy/saas/scan-factor-basis.sh` 全量审计 live+归档。
- 生成侧两条路径（批量 `build_symbol_detail_files`、按需 `_execute_symbol_detail`）
  都经 `build_lab_symbol_detail`，自动携带；worker 单股失败改为 print 留痕（不再静默 continue）。
- **存量审计**：live 517 + 归档 496 = **1013/1013 全带 `qfq_anchor_v1`**，
  归档的 496 个（job 58/66）当年已由 `e37c5cd` 补救，不构成口径未知产物。
- 测试：`tests/test_factor_basis_contract.py` 15 例 + `test_gui_saas.py` 3 例
  （未登记口径拒发 / 拒发必须留痕）+ `test_no_silent_failure_patterns.py` 2 例静态锁。
- 契约全文与「新增口径怎么办」见 `docs/agent/23_KLINE_IMPLEMENTATION.md` §4a；
  决策记录见 `06_DECISION_LOG.md` 2026-10-29 条。
- **Known gap**：`game/factors.py` + `game/data.py::qfq_anchor` 是另一套锚点实现，
  游戏重启（P1-8）时必须改用本契约或显式声明独立口径，**不允许第三套实现**。

### 2026-10-29 P0-2 年化爆表确认 + 全库极值扫描（发现北交所三板残留脏数据）

**年化爆表已确认修好**：真实浏览器打生产页（`.tmp/perf-browser/probe_holding_annual.py`），
job 58/920832（原 3.58e+35%）与 job 66/920556（原 5051142288902.57%）现在都显示
「—」+ 「持仓期不足一个完整年度」原因，页面零科学计数法、零 pageerror。
年化下限 `ANNUAL_MIN_TRADING_DAYS=252` 已有测试锁（`test_lab_ui_holding_days.py`）。

**全库极值扫描（1013 个产物，live+归档）**：收益/年化/费率类字段无真实爆表；
equity 无非正/非有限值。命中的 14 条全是**合理大值**（全期北交所个股涨幅）与
`annualization_factor=252` 常量。

**但扫出一个真问题**：`920%.BJ` 代码的 2021-11-15 之前历史是**三板残留脏数据**——
226 个代码、78,423 行、74.7% 是垃圾行（`close` 恒 1、30 股成交、最早 2009-01-09）。
已致 job 78 `920809.BJ` 压力情景 +63125%、job 66 `920641.BJ` 区间涨幅 3681%，
并污染所有全期全市场回测。事实/证据/三选一方案见
`20_DATA_DICTIONARY_DAILY_MINUTE.md` §2.2，已升为 P0 第 1 项等产品决策。

**三个收官数字**：全量 **3208 passed, 34 skipped**；TV 判据三件套 + D/B 两类全绿
（symbol `yAxis3 grid3` + 零基线 + pane 25% / replay 100 往返八指标零漂移 /
game `macdSameAxis=true`）；周扫首扫 1013 产物中 496 含旧系名。

**已确认（2026-10-30，R6-2）**：`LEGACY_RETENTION_DAYS` = **15 天**（逆向侧明示需用户确认，
用户由 90 天下调）。job 58/66 约 **2026-11-08** 后才满足退场条件②。

**TV 化按 ROUND1 范围判定：收官**，无工程欠账。

### 2026-10-30 夜间模式整体暂停 + 波动率阈值标尺（PC 崩溃后恢复）

PC 崩溃 interrupted 了 DeepSeek 第四轮（2.5 进行中）。恢复后核对其工作区改动：
2.1/2.2/2.3/2.4 已在 `b612fdf`；**2.5 的代码在工作区但未完成**（无 CR）。
本批把它收尾。

**夜间模式整体暂停（用户决定，非仅隐藏按钮）**：
上一轮只隐藏按钮不够——存量 `qre-theme=dark` 用户和系统深色偏好用户仍会进夜间。
本轮 `night-mode.js` 加 `NIGHT_MODE_ENABLED = false` 总开关，
`resolvedTheme()` 恒 light、`set()` 夹成 `apply('light')` 且不落 localStorage
（只夹 resolvedTheme 不够，`toggle → set('dark')` 会绕过，实测过）；
`base.html` 首屏防闪脚本同步 `NIGHT_PAUSED`。功能代码一行未删，恢复改两处开关即可。
四入口 probe 全 PASS；线上已部署验证（系统深色+存量 dark context → theme=light）。

**波动率阈值标尺（R4-2.5）**：`vol-regime.js::gaugeModel` 两种 mode
（threshold 绝对轴 / relative 降级），`job.html::renderRiskVol` 渲染，
`card-class.css` 加规则族。三等分柱状图仍不复现。
**边界**：时序曲线做不到——后端只透 5 个字段，无 ewma/garch 时间序列。
**验证缺口（如实记录）**：全量 3218 passed；真实浏览器取到一次成功渲染，
但探针路由不稳定未能稳定复现；fixture 是旧产物形态，只验到 relative 路径，
**threshold 绝对轴路径未做真实浏览器验证**，部署后需线上目视。

**待办**：① 部署 `job.html` / `vol-regime.js` / `card-class.css`
（night-mode.js / base.html / symbol.html / replay.js 崩溃前已部署并验证）；
② 线上目视波动率标尺（job 58）；③ ~~`LEGACY_RETENTION_DAYS` 90 天仍待用户确认~~ → **已确认为 15 天**（R6-2 完成）。


### 2026-11-14 当前阶段：QRE-NL-BATCH-DEFECTS-20261114 本地验证完成

- 四缺陷（MACD 红柱、BOLL 裸下穿、market_profile 覆盖、batch universe 未过滤）均已修复，定向与 CLI 回归全绿，真实小样本通过；未跑全量。
- 下一顺序：ECS 部署并验收 → Game T5/T2 → 清理死循环垃圾；抖音挂账号仍等用户浏览器登录。
- 未 commit/push；工作树还有其他任务改动，提交必须按任务切边界。


### 2026-11-14 当前阶段：本轮开发与清理完成，待用户验收

- NL 四缺陷：本地验证 + ECS 部署完成；Game T5/T2：37 tests + ECS 部署完成。
- 死循环垃圾核查与缓存清理完成，无业务文件被删除。
- 抖音挂 uid=6 仍等浏览器登录；未 commit/push，等用户验收后分批处理。


### 2026-11-14 Git 状态：DONE

- `ba2000b` 已推送 origin/master；本轮开发与清理收官。
- 后续独立事项：在 WebBridge 受控窗口登录后，将抖音 100 股 5 年 job 提交并归入 uid=6；其余未提交工作树属于其他任务，不得整体 add。


### 2026-11-14 抖音挂账号：DONE

- job 358 已完成并归 uid=6；短信登录 hotfix 已部署且生产实测通过。
- 已提交并推送 `fa285eb fix: support sms login for password accounts`；app.py 其他历史改动未混入。


### 2026-11-14 指标变体显示修复：已部署待验收

- 默认只显示策略主参数组，完整 TV 与生产 job 358 实测通过。
- 未 commit/push；用户接受后再提交 `factor-layout.js`、`symbol.html`、`test_kline_param_grid.py` 与本轮文档。


### 2026-11-14 排序 + unslop：已部署待验收

- 表头排序和 quiet chrome 均已 ECS 部署并实测；设计规范更新为 12 号 §3.19。
- 未 commit/push。提交边界：相关 6 个模板/静态文件、排序与 unslop 测试、card-fx/邻接测试更新、`.agents/skills/unslop` 和本轮文档。


### 2026-11-14 分页与任务快照：已部署待验收

- 经典分页与任务级 input_snapshot 已上生产，job 358 原始输入已恢复。
- 未 commit/push；提交边界为 showcase/app/job/cloud_schema、快照测试和本轮文档。


### 2026-11-14 主 Agent unslop 第二轮：已部署待验收

- help/login 已完成主 Agent 直接实施；无子代理。
- 待提交：account.css、unslop 测试和本轮文档；可与分页/输入快照同批。


### 2026-11-14 抖音 NL 全量任务：RUNNING

- job 359 已排队，全 A 全历史，NL 原文与任务快照完整；后台监视中，终态需补结果并记录。


### 2026-11-14 run_config 与赢家聚类首切片：DONE

- 两功能均完成验证，run_config 已部署；聚类产物落 outputs/strategy_fit。
- 下一切片：Game 真实快照与 SaaS 收尾；抖音 job 359 仍后台执行。


### 2026-11-14 Game average_price：DONE；SaaS 蓝图阻塞

- average_price 已部署并验证。后续需 Windows 推送 game/windows-dev 和明确 ECS→WSL 行情访问，再实施蓝图。
- 其余顺序项 run_config/聚类已完成；job 359 后台执行。


### 2026-11-14 快照三问题与 job 359：DONE

- 快照已更新并同步 Windows；暖机审计和 run_config 采样边界已部署。
- 抖音全量回测完成，结果负超额，不能作有效性宣传；完整指标见 05。


### 2026-11-14 板块热力图配色：已部署待验收

- 亏损全部绿色、盈利全部红色，job 359 实测通过；未 commit/push。


### 2026-11-14 Game《我不是股神》暂时挂起

- 用户决定暂停 Game。真实快照、五年驱动、浏览器审计、因子审计与 glob 裁定已完成；Windows 最终复跑与 SaaS 蓝图留待重启。
- 后续只推进 QRE 主线，不再主动部署 Game 文件。
