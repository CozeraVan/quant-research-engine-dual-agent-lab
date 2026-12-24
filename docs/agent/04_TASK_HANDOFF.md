# Task Handoff

## 2026-12-24 首页回测级别横幅与资源消耗预估卡已删（已上线未 commit）

按用户要求移除 `/saas/new` 上额外加的「当前回测级别」卡片和「本次预计资源消耗」DIV（含专属前端轮询脚本），首页恢复原布局；分钟专区入口仍保留在顶栏「更多功能」与 `/saas/minute` 建设页。已写入 Standing Rules 第 5 条（R-UI-002）：新功能不得擅改既有页面 UI 或整体布局。公网已生效待用户验收，未 commit/push。

## 2026-12-24 风险对照图 Apple 风格优化（已上线待验收未 commit）

风险风向标第 2 张卡片默认由「双轴同图两线交织」改为 Apple Stocks 式上下联动双图层（主图风险渐变面积 + 副图上证收盘、十字线与滚轮缩放同步、统一毛玻璃浮层同显两值），并提供同图双轴/归一化切换与 iOS 风格分段按钮。公网已生效，未 commit/push；待用户刷新验收后连同前序 `sse_close` 改动一并显式提交。

## 2026-12-24 风险走势图与上证指数同图上线（待验收未 commit）

- 入口：市场看板 `/saas/market-boards` → 大盘风险风向标 →「风险指标与上证指数对照」。紫色粗线为所选风险指标（综合风险分/波动率/平均相关性/突破占比 4 按钮切换），深墨细线为上证指数收盘；支持「双轴真实刻度」与「归一化对比（首值=100）」切换，鼠标滚轮/双指缩放看局部区间，悬停显示同交易日的两者数值。
- 数据：`reference.index_daily` 的 000001.SH 收盘已并入风险快照 `series.sse_close` 并按日期键对齐；本机每日 barometer 计算完推送的 `--board market_risk` 已包含 `sse_close`，未来每日自动同步无需额外调度。
- 回滚：ECS `/tmp/qre-risk-sse-chart-pre-20261224T062929Z` 3 文件恢复 + 脚本备份 `/tmp/qre-deploy-20261224T062931Z.bak` 重启 `qre-saas`（恢复快照脚本若需回退字段可用旧 `market_boards.py` 重推一次）。未 commit/push，待验收。

## 2026-12-24 重要变更：分钟回测已撤下真实执行，仅保留建设页 `/saas/minute`（运维必看）

- **当前真实线上状态**：公网只开放日线回测。任何 `POST /api/saas/jobs` 带 `timeframe='1m'` 的请求（含冒烟）都会立即返回 **403 `minute_under_construction`**，不写入 jobs、不占配额；`tick` 返回 400 `timeframe_not_open`。本机 `qre-saas-worker.service` 运行的 `worker/runner.py` 已恢复无分钟分支的原日线代码。
- **独立入口**：顶栏「更多功能 → 分钟回测（建设中）」或地址 `/saas/minute`，为建设规划说明页（展示口径对照与阶段计划），不提供提交按钮。日线仍在原「新建策略」页（顶部有一条纯日线说明与专区跳转链接）。
- **回滚注意（关键）**：不要直接拿 `/tmp/qre-minute-unslop-pre-20261224T055513Z/` 里的旧 `app.py` 或旧 `new.html` 覆盖回线上——那会**重新打开可提交的分钟接口**！若未来要回滚样式或其他功能，必须保留当前 `app.py` 中的 `minute_under_construction` 403 硬关闭段与 `worker/runner.py` 的无分钟分支状态。仓库里 `tests/test_minute_saas_integration.py` 已设静态测试锁，误接回分钟执行会红灯。只有用户未来明确拍板且分钟数据源/鲁棒性验收通过后，才可立项重新设计上线。

## 2026-12-24 分钟级回测内测与全站 unslop 上线（待统一验收，未 commit）

- 用户现可在新建策略页顶部选择「分钟级 · 1 分钟 K线（内测）」：自动填入合规示例与股票代码，也可改为自己想测的 1~10 只代码与 ≤60 天区间，点「填入分钟均线金叉/死叉模板」或「均线交叉模板（MA5/MA30）」即可直接提交。提交后仍走“冒烟确认买卖点 → 全量”流程，结果页标题下方有醒目的深紫白字「分钟级回测」标识，历史记录列表也会标「分钟级」。默认仍是「日线级别」与原有行为完全一致；「逐笔 Tick」按钮置灰不可选且服务端也拒绝。
- 公网内测硬规则：登录可用，单次 1~10 只指定代码、≤60 自然日、批量模式（每股独立初始资金，默认 10 万可在页面改为 20 万以上防高价股一手不足，资金不足跳过买入会计入明细 `skipped_buys_cash`），信号表达式只能用 open/high/low/close/vol/amount 与 rolling/ewm/shift 等函数（不可直接写 ema_5 等日线因子），每日限 20 次，不占日线全量次数与 9.9 单次券。
- 运维要点：
  - 分钟行情库 `stock_minute_1m` 与日线独立更新（当前最新分钟约至 2026-12-08 15:30，晚于该区间的日期可能无分钟数据，Worker 会报错明确提示当前分钟库最新日期）。分钟源数据定时入库链未改动。
  - 本机 Worker 代码在工作目录 `src/`，后续若再改 `minute_engine.py`/`minute_runner.py`/`worker/runner.py` 必须确认 ECS 无在飞任务后 `sudo systemctl restart qre-saas-worker.service` 生效；ECS 只改了 Web 代码。
  - 分钟回测总开关环境变量 `QRE_MINUTE_BACKTEST_ENABLED`（默认 1，设 0 可在 ECS `/etc/qre-saas.env` 配置并重启 `qre-saas` 临时关停新提交，Worker 对存量已领任务逻辑不受影响）。Worker 对 `stock_minute_1m` 的 SELECT 授权已持久在 DB 中。
  - 已知一期边界（后续阶段）：仅 batch 模式（无跨股共享资金组合）、仅 1m 粒度（无 5m/15m 聚合）、无分钟单股 K 线回放 gzip 文件（个股列表可看每股汇总但点进日 K 回放页无分钟 K 图，一期以结果页曲线/买卖点统计为主）、逐笔 tick 未开放。
- 回滚：ECS 备份 `/tmp/qre-minute-unslop-pre-20261224T055513Z` 与 `/tmp/qre-deploy-20261224T055523Z.bak`（另注意 `indicator_detail.html` 的 Jinja 修复与后续浮窗/billing-help 均属未提交累计内容，回滚需保留那部分好文件，不要简单整目录覆盖回旧版）；若只关分钟提交入口最快方式是在 ECS 环境设 `QRE_MINUTE_BACKTEST_ENABLED=0` 重启 `qre-saas`。
- 本地预览：18092 现加载既有预览库最新模板（含真实分钟任务 901 演示数据），18093 为登录态 bypass 预览。

## 2026-12-24 RC 与付费说明页上线（待统一验收，未 commit）

- 新公开页面：`https://aguhuice.com/saas/billing-help`（RC 与付费规则说明）。付费用户可从会员中心右上角「RC 与付费说明」按钮一键进入；使用说明底部卡片、顶栏「更多功能 → RC与付费说明」、sitemap 也已加入口。
- 页面含可交互 RC 试算器（与后端 `compute_rc` 公式一致）和全部配额/9.9 单次核销恢复/续费升降档/30min 与人工 +72h 核对/退款条件说明；顶部如实显示当前支付开关与渠道是否开启，所有 RC 标注当前模拟未扣费。
- 同批修复了独立指标详情页 `/saas/factors/<key>` 的 CSS `{#` 被 Jinja 误解析为注释的线上 500，公网已恢复 200。
- 回滚：ECS `/tmp/qre-billing-help-pre-20261224T050923Z`（6 个旧文件）+ `/tmp/qre-deploy-20261224T050924Z.bak`（注意：若回退 `indicator_detail.html` 到备份里的坏版本会重现独立详情页 500，因此回滚时**保留当前修复后的 `indicator_detail.html`**，只恢复其余 5 个模板/文件并删除新增的 `billing_help.py`/`billing_help.html` 后重启 `qre-saas`）。
- 工作区累计未提交（HEAD 仍 `88e2e86`）：unslop、板块下钻与指标库/经典互链、help/契约测试更新、浮窗与四按钮顶栏、本页 billing-help 及 `indicator_detail.html` 修复，均已同步在 ECS。

## 2026-12-24 指标浮窗与顶栏四按钮精简上线（待统一验收，未 commit）

- 顶栏现在所有访客看到的可见按钮固定只有 4 个：新建策略、个人中心、使用说明、更多功能。游客点个人中心下拉首项为登录/注册，登录后变为会员/策略/记录与底部退出登录；市场看板、指标速查库、回测对比、股票池、经典策略、我不是股神都在「更多功能」下拉里。
- 在指标速查库 `/saas/factors` 左键点任意指标中文名，会在当前页弹悬浮小窗（ESC 或点外面关闭），不打断当前搜索筛选；点右上角「完整详情页」或中键点击链接才打开独立详情页。
- 本轮回滚备份：`/tmp/qre-peek-header-pre-20261224T045345Z`（5 个覆盖前文件）与 `/tmp/qre-deploy-20261224T045347Z.bak`；恢复后重启 `qre-saas` 即可回退本步。
- 工作区累计未提交内容 = unslop 两模板 + 板块下钻/指标速查/帮助/经典互链 + 本轮浮窗与顶栏精简（HEAD 仍是 `88e2e86`），全部已同步部署 ECS。待用户确认后一次性显式列文件提交推送。

## 2026-12-24 板块下钻 + 指标速查库上线（待人工验收，未 commit）

- 新增公网页面：`/saas/board-detail?type=industry|pool&key=...`（独立板块成分详情 SSR），`/saas/factors`（指标速查列表，907 项），`/saas/factors/<canonical或列名>`（指标详情与关联经典策略，多口径列名自动给消歧页）；使用说明 `/saas/help` 新增「市场看板/回测对比/指标速查库」三节。
- 市场看板行业排行、动量主表、弱势池表的任意一行现在可直接点击就地展开成分股（数据来自本机预推快照，家里机器离线也能查看已推送详情）。
- 每日自动同步已接入：`/etc/systemd/system/qre-barometer.service.d/boards.conf` 的 ExecStartPost 现为 `push_market_boards.py --board market_risk --with-items`（行情入库完毕后先推风险榜、再分 11~12 批推全部行业与看板可见概念池成员明细，约 5 秒内完成；仓库对应文件 `deploy/scheduling/barometer-boards.conf`）。手工全量补推命令：`.venv/bin/python scripts/push_market_boards.py --board market_risk --with-items`。
- 回滚：ECS 回滚备份 `/tmp/qre-drill-ind-pre-20261224T043945Z`（含覆盖前 7 个旧文件，注意其中 market_boards.html 等是 unslop 版本）与脚本备份 `/tmp/qre-deploy-20261224T043947Z.bak`；若需回退到已推送干净基线 `88e2e86`，可用 git 恢复对应文件并删除本批新增的 5 个文件（`indicator_catalog.py`、`board_detail.html`、`indicator_library.html`、`indicator_detail.html` 等 4 个产品文件）后重启 `qre-saas`，新表对旧代码无影响。
- 本地隔离预览仍在 `127.0.0.1:18092`（含真实 220 项成员快照和一条演示 verified 经典策略，仅用于本地演示）。

## 2026-12-24 unslop UI 精修上线（待用户验收，未 commit）

- 上一批已获人工验收并提交推送 `88e2e86`；本轮只改 `job_compare.html`、`market_boards.html` 两个模板做去 AI 化（设计说明见 `09_CODING_HANDOFF.md` 顶部）。
- 公网普通刷新即可查看（`sw.js` 无缓存透传）：`https://aguhuice.com/saas/compare`、`https://aguhuice.com/saas/market-boards`。
- 回滚：ECS `/tmp/qre-unslop-pre-20261223T174910Z/` 内两个旧模板 `sudo install` 回 `/srv/aguhuice/qre/src/quant_research_engine/gui/saas/templates/` 并 `sudo systemctl restart qre-saas`。

## 2026-12-23 回测对比 Compare 与市场看板公网（已上线并获人工验收）

- 公网入口（公开只读）：`https://aguhuice.com/saas/market-boards`（`?tab=risk` 大盘风险 / `?tab=momentum` 聚类动量）、`https://aguhuice.com/saas/compare`（回测对比）。导航：顶栏“市场看板”；个人中心下拉“回测对比”；个人中心回测记录工具栏“回测对比”。
- 权益：Compare 上限走 `tier_policies.max_compare_jobs`（游客/内测默认 2、付费默认 4、admin 固定 8、0=角色默认、允许 0~8），在 9090 权限表“对比任务数”列修改即生效（R-ADMIN-001 已同源）。看板快照公开无需登录；对比接口严格复用 `_require_completed_result`（本人/游客会话/verified showcase 规则不变，他人 404、匿名私有 401）。
- 日常自动更新链（本机 systemd，均已安装并 daemon-reload）：
  - `qre-barometer.timer`（工作日 18:30）→ drop-in `/etc/systemd/system/qre-barometer.service.d/boards.conf`：先轮询等 `stock_daily` 与 `daily_basic` 当日行数 ≥1000（最多 150min、每 60s 一次）再算，算完 `ExecStartPost` 推 `market_risk` 快照到公网。
  - `cluster-ashare-daily.timer`（17:30）→ drop-in `/etc/systemd/system/cluster-ashare-daily.service.d/boards-push.conf`：追加在 `src.pool_momentum` 之后推 `momentum` 快照。
  - 手工补推命令（仓库根目录，自动读 `/etc/qre-saas-worker.env`）：`.venv/bin/python scripts/push_market_boards.py --board all`；只看本地体积不发送加 `--dry-run`；源库默认本机 socket `tushare_data`（可用环境变量 `QRE_BOARD_PUSH_DB_URL` 覆盖）。推送鉴权为 `X-Worker-Token`，服务端防旧日期回滚（同日期允许重推修正），读缓存 push 后立即失效。
- 回滚（如人工验收不通过）：
  - ECS 代码/模板：回滚目录 `/tmp/qre-boards-compare-pre-20261223T154930Z`（8 个旧文件）或 `/tmp/qre-deploy-20261223T154936Z.bak`，恢复后**删除本次新增的 4 个远端文件**（`saas/compare.py`、`saas/market_boards.py`、`saas/templates/job_compare.html`、`saas/templates/market_boards.html`）并 `sudo systemctl restart qre-saas`。新增列 `max_compare_jobs` 与表 `market_board_snapshots` 对旧代码无害可保留，或清理需 postgres 执行。
  - 本机 barometer drop-in：删除 `/etc/systemd/system/qre-barometer.service.d/boards.conf` 与 `cluster-ashare-daily.service.d/boards-push.conf` 后 `sudo systemctl daemon-reload`。barometer 代码与 DB 历史数据修复本身不建议回退（修复了真实空值根因）。
- 本机 8080 进程未重启：DB 中 12-16/21/23 已重算为非空，8080 在缓存 TTL 到期后直接显示健康分数；`gui/market_risk.py` 的读取层回退增强随 8080 下次重启生效。
- 已获用户人工验收通过并授权提交（2026-12-24）。本地临时预览库 `qre_boards_ux_preview` 与 18092 服务仅作隔离演示，与生产无连接。

## 2026-12-22 收款链路代码推进完成（待验收提交）

- 前一批已推送至 `a92b23a`；本轮S1（manual禁模拟支付/退款、前端退款提示、9090预填单号与尾号）与S2（配额403 code、new失败购买链接、membership `?sku=&next=` 安全自动弹协议框与成功后回跳）已部署ECS并通过全量4171 passed（0 failed/0 error）。本轮代码已获用户授权提交；回滚点 `/tmp/qre-deploy-20261222T140241Z.bak`。

## 2026-12-22 个人收款闭环与NL跨表纠错（已部署并获授权提交）

- 两项均已完成、全量测试全部用例主体通过并部署 ECS（默认支付关闭未变）。**代码已获用户授权commit/push**。回滚点 `/tmp/qre-deploy-20261222T133624Z.bak`。
- **开通个人收款内测所需步骤（当前刻意未做，留给用户决定）**：
  1. 提供个人收款码图片，上传到 `src/quant_research_engine/gui/static/manual-qr.png` 并通过 `./deploy/saas/deploy-ecs.sh src/quant_research_engine/gui/static/manual-qr.png` 部署（公网可访问路径 `/static/manual-qr.png`，供买家扫码显示）。
  2. 在 ECS `/etc/qre-saas.env` 配置（不要改动打印其他密钥）：`QRE_PAYMENT_ENABLED=1`、`QRE_MANUAL_PAYMENT_ENABLED=1`、`QRE_MANUAL_PAYMENT_QR_URL=/static/manual-qr.png`，并设 `QRE_PAYMENT_ALLOWED_USER_IDS` 为首批内测用户ID逗号分隔（或先只放本人ID自测；`*` 为全部登录用户，不建议未验证前全开）。然后重启 `qre-saas`（配置项均由 `_cfg` 读取 app.config/env）。
  3. 小范围验收链：内测账号在 `/saas/membership` 点购买 → 同意协议创建 manual 单 → 扫码付款并填单号提交核对 → 9090「人工收款履约 → 待核对个人收款队列」核对实付与参考号点「确认发权益」→ 用户页面自动变为权益已生效。9.9 单次与三档会员同流程可用。

## 2026-12-22 A1/A2 已部署并获用户授权提交

- A1提交前RC预估卡与A2超槽自动暂停/策略库跟踪标识已实现、全量4162 passed（0 failed）并部署ECS（Worker未改动无需重启）。用户已授权commit/push；回滚副本`/tmp/qre-deploy-20261222T120159Z.bak`（及115937Z批）。
- **人工验收看点**：①`/saas/new`底部运行卡上方看到「本次预计资源消耗」（改股票数/区间有区间变化，标模拟未扣费）；②冒烟完成后`job.html`「全量前确认」卡顶部显示按全量目标参数算出的预估；③高级会员开2个以上跟踪再降级为member（或在9090把某档槽位调小），打开`/saas/nav-tracking`自动保留最新N条、多余暂停并标注自动暂停原因，历史曲线仍在；④策略库列表策略名下方出现「净值跟踪中/已暂停」链接。

## 2026-12-22 净值跟踪方案A与M0只读RC（DONE已部署，待人工验收）

- **已部署待验收，未commit/push**：工作区在分支`perf/backtest-10x`（基线HEAD `a7b39e0`）。用户已授权先commit/push；提交时严禁`git add .`，须排除游戏快照、`deploy/saas/macd-legacy-scan.log`、`scripts/ema_sma_priority.py`等无关改动（`tests/test_gui_admin.py`是上一轮已验证的du隔离改动，用户尚未单独要求提交，提交前与用户确认是否一并纳入）。
- **用户人工验收路径**：
  1. 打开`https://aguhuice.com/saas/nav-tracking`查看槽位与开启入口；也可在本人某次已完成batch正式回测的详情页（`job.html`）点击「开启净值跟踪」或在策略详情页选择基线开启。开启后跳转到跟踪详情，首次任务跑完显示基线冻结日与净值曲线/日线明细（日更任务轻槽执行，不扣回测次数）。
  2. 在价格页`/saas/membership`确认29.9/69.9/199价格不变、对比表新增净值跟踪槽位（2/6/20个），在9090管理台「角色权限配置」修改某档「净值跟踪槽位」后，用户侧开启上限同步变化。
  3. 下一次真实回测任务运行时或完成后，在任务详情页「资源消耗」卡查看RC（运行中为实时暂估、完成为最终实测·模拟未扣费）。
- **暂缓/未做事项（后续单独立CR推进）**：RC套餐最终价格与额度（用户明确晚些再议）、RC真实扣费/冻结/夜间0.8折扣、提交前`quoted`预估卡与累计RC折线、`job_resource_samples`曲线表、9.9元扩展槽商品上架、会员到期/降级超槽自动按优先级暂停、真实商户支付（待营业执照/法人主体）、第二台闲置PC Worker（硬件未就绪）。

## 2026-12-22 提交收官、回归提速、研究与Token提案（DONE/待确认）

- 已推送：quant_ts `b94cb17`（分红增量日更），QRE `a7b39e0`（超额排序真实列与文档）。两仓未混入游戏快照/日志/ema_sma_priority。
- 管理路由测试磁盘隔离：autouse桩替换`admin.overview_backtests`，原`overview_backtests`函数单测仍走真实代码；新测试先证明捕获du再转绿。全套从磁盘污染轮1249.49s降至**486.08s**（2.57倍），**4147 passed、38 skipped、0 failed**；`tests/test_gui_admin.py`改动未commit。
- 100股固定池（deterministic md5种子）研究alpha_125d_000300与small_cap_reversal_21d：首次忘配DB env未进入IC，续跑因目录无selection被哈希保护正确拒绝；全新run-r1正式完成。alpha125 5日rankIC=-0.013915、|IC|<0.03且方向不稳定；small_cap随机100股截面有效IC日数0（横截面覆盖不足），两者eligible=false、未回测。证据`.tmp/factor-campaign-100-20261222/run-r1/`。
- Token方案已按主流AI会员和本机实测升级为`57_QRE_CREDITS_MEMBERSHIP_DESIGN_2026-12-22.md`（56号仅作历史未实施草案）。57号定义Credits非LLM Token、真实资源公式、套餐+加油包双余额、升级折算、夜间0.8倍和9.9新手限购1次；已核对官方来源与算术。状态DRAFT，等用户确认6项推荐决策后再进入实施计划，不改会员代码。

## 2026-12-22 分红源与日更补齐（DONE，已推送b94cb17）

- 用户暂缓第二台Worker，转做股息链路。核查`dividend_yield_3y_avg`已存在约1510万非空；缺口为`fundamentals.dividend`源表停在10-23，且quant_ts日更未含dividend。
- 实测dividend按`ann_date`可全市场单日查询（start/end参数返回空），已从quant_ts逐股策略改为AnnRange单日31次左右增量；显式`--start`优先于30天回溯，修掉部分补数后漏中段风险。接入`sync_manager.py --mode daily`，失败不阻塞主日线。
- 源回填10-01起退出0：254303行、max_ann=12-22、新除息294行、dup_pk=0；12-18 API 7行与DB 7行主键全等；真实日更重跑+0行幂等。quant_ts测试50 passed。
- 官方value_size区间重算已完成（13.4min、208368行、独立公式样本误差≤6.94e-18）；quant_ts代码已提交`b94cb17`并供下一次16:30日更直接使用。

## 2026-12-22 回测记录超额排序真实列（已部署，已推送a7b39e0）

- `results.excess_return`与chart metrics同源，结果回传同步写入；列表排序不再解析大JSONB，分页、权限、NULL次序与接口字段不变。
- 生产1453行中1436个有效数值已回填，17个NULL保留，迁移后不一致0；同参数前20顺序完全一致。
- 生产查询1018.610ms→4.264ms，使用`idx_results_user_excess_return`且Heap Fetches=0；公网healthz=200、匿名results=401。
- 新测试先红后绿，相关222 passed；自审补旧单包回传同源写入，新增用例同样先红后绿。最终ECS回滚`/tmp/qre-deploy-20261222T025149Z.bak`，schema/旧值备份在ECS `/tmp/qre-results-*-pre-*20261222*`。最终完整回归**4146 passed、38 skipped、0 failed，1249.49s**；未commit/push，等待人工验收。

## 2026-12-22 全量验收与安全加固收官（DONE，待提交）

- 最终全量 **4144 passed、38 skipped、0 failed，329.23s**。首轮1 failed/1 error分别为旧NL未配置扣次假设与临时库终止连接竞态；旧测试改为区分未配置免计次和真实唯一编译，临时库定向复跑通过。
- `scripts/git-finalize-check.sh`排除`secrets.token_urlsafe`与`localStorage.getItem`两类运行时读取，不再把安全生成token误判为硬编码；最终门禁通过。
- 会话、NL、Worker、轻任务、结果/信号五批加固均已部署；未真实支付、未跑全市场回测、未修改生产用户数据、未commit/push。下一工作日等待用户人工验收与提交决定。

## 2026-12-22 结果解压与信号批处理（已部署，待提交）

- 个股gzip读取增加64MiB解压上限，超限回退既有安全生成路径，避免压缩炸弹造成内存失控。
- `watch_id`及数值字段全部在事务前校验，非法批次不再出现前几条已提交的半批写入；幂等事件约束不变。
- 新增2项测试先红后绿，相关66 passed。ECS回滚`/tmp/qre-deploy-20261221T223538Z.bak`，本机worker/8081已重启。未commit/push。

## 2026-12-22 轻任务频次与因子权限闸（已部署，待提交）

- 登录用户冒烟/股票池共用每分钟6次，用户行锁防并发突破，admin不限；直接创建、通用smoke及保存池手动刷新均覆盖，幂等重放不额外计次。
- 股票池YAML与保存池YAML复用`tier_policies`因子字段/表上限，堵绕过；条件单因子不变。
- 9090展示同源每分钟限额与本分钟真实任务数。新增4项测试先红后绿，相关243 passed/14 skipped。
- ECS回滚`/tmp/qre-deploy-20261221T223126Z.bak`，本机worker/8081已重启。未commit/push。

## 2026-12-22 Worker 租约与上传恢复（已部署，待提交）

- 租约过期回队现在重置`started_at`，避免重试立即触发6h硬超时；result/meta写入uploading同时刷新heartbeat与30min租约。
- `status=None`的断网/连接重置纳入有限重试，服务端按upload_token幂等跳过已落盘文件；4xx分类与终止语义不变。
- 新增3项测试先红后绿，上传/租约45 passed，worker相关88 passed。
- ECS回滚`/tmp/qre-deploy-20261221T222200Z.bak`，本机worker/8081已重启。未commit/push。

## 2026-12-22 NL 主备缓存隔离与 503 计量（已部署，待提交）

- `compile_nl`仅在SaaS显式请求时返回实际provider元数据；缓存查找覆盖主/备key，成功结果按实际provider写入，内部元数据不向API或缓存结果泄露。缓存版本升至`2026-12-22.1`，旧污染项失效。
- 未配置LLM提前返回503，不经过裁判、不消耗配额、不写缓存；其他业务失败计量不变。
- 新增503不计次及备用provider缓存测试先红后绿，NL相关111 passed，SaaS/console相关184 passed。
- ECS回滚`/tmp/qre-deploy-20261221T221721Z.bak`，本机worker/8081已重启。未commit/push。

## 2026-12-22 会话认证安全加固（已部署，待提交）

- 新登录/注册/OIDC会话仅存域分离SHA-256，原始Bearer只在响应返回；旧明文会话首次使用事务内惰性迁移，无批量生产更新。禁用用户继续由active门禁立即失效。
- 新增幂等`POST /api/saas/auth/logout`，前端退出先吊销服务端会话再清本地token；强制生产密钥模式同时要求`SAAS_AUTH_SALT`。
- 新增3项后端测试先红后绿，认证/权限/模板相关379 passed/14 skipped；真实Chromium验证新会话哈希和退出后401，JS错误0。
- ECS回滚`/tmp/qre-deploy-20261221T220820Z.bak`，本机worker/8081重启；公网healthz=200、Agent API=404、匿名logout=200。未commit/push。

## 2026-12-22 经典策略持续滚动恢复（DONE）

- 用户授权系统权限后，`qre-showcase-roller.service`从CF-025起幂等续跑94项，最终于05:56完成，systemd `status=0/SUCCESS`，失败日志0。
- 公网126/126项均有tracking且`data_until=2026-12-21`，停滞12-17项已清零。客户端监视两小时超时未中断系统服务，独立终态监视完成验收。

## 2026-12-22 Agent API 测试夹具对齐 fail-closed（已修复）

- 完整回归首轮65 failed/4066 passed，全部集中在Agent路由未注册，并非生产功能回归：Round 2默认关闭后，旧测试仍在`create_saas_app()`之后才写config，路由注册已结束。
- `test_saas_agent_api.py`和`test_saas_job_endpoint_audit.py`改为创建app前以monkeypatch显式设`QRE_AGENT_API_ENABLED=1`；生产默认关闭不变。定向81 passed，最终全量 **4131 passed、38 skipped、0 failed，727.42s**。

## 2026-12-22 公测完整浏览器验收（DONE）

- 公测关键路径真实Chromium 9/9通过：游客/登录、NL编译与缓存、任务失败恢复、结果权限、反馈分类、9090运营与反馈流转、375px；六类上下文JS错误均0。证据`.tmp/public-beta-ops/browser-evidence.json`及截图。
- 测试夹具修正：`seed.py`/`seed.json`旧22开头手机号改合法测试号；UI NL用例与stub语义对齐，语义闸拒绝穿越缺shift属正确行为，不改生产规则。
- SEO只读：sitemap=200/133 URL，公开job399 report JSON/CSV=200，私有job370 report=401。

## 2026-12-22 IC object dtype 最小修复（已部署，待提交）

- `evaluation/engine.py::daily_corr` 先用 `pd.to_numeric(errors='coerce')` 统一 PostgreSQL Decimal/object 数值并过滤无效对，修复 `np.sqrt` 与 Decimal/float 运算异常；其他IC公式、信号与收益口径不变。
- TDD：新增Decimal/object及非数值样本回归，先复现Decimal/float错误和raw/rank样本不一致，修后评估相关50 passed。原始330股聚类研究完整preflight+IC eval+backtest链路已跑通，产物`.tmp/job374-cluster-forward-20261222-full/`。
- 已备份部署ECS，最终回滚`/tmp/qre-deploy-20261221T183537Z.bak`；本机worker/8081已重启，公网healthz=200、Agent API=404。未提交，经典滚动仍在后台独立执行。

## 2026-12-22 复审收官与本轮验收（完成，经典滚动恢复中）

- 外部 Round 1/Round 2 均已通过；完整修复包已提交并推送 `f49781ad88ea369d772d809f2c310adf17df665f`，分支 `perf/backtest-10x` 与远端一致。旧条目的“待复审/未提交”均为历史过程状态。
- 生产只读：`/healthz`=200、Agent API=404、`/saas/new`=200；支付 enabled=false、Native 未配置；日水位 2026-12-21，因子 green=1570、lagging/red/stale/yellow=0；worker active、轻槽1/重槽2；磁盘余252G、内存余20GiB。
- 隔离付费验收：支付/会员/管理台 90 passed；购买→单次核销→结果、会员与退款浏览器7项通过；冒烟找回/同参批准/拒绝3项通过；9090人工单次、会员、同参考号幂等、退款撤销与移动端5项通过，JS错误均0。未真实支付或改生产用户数据。
- 股票池与调度相关38 passed；经典滚动器24 passed/1 skipped。公网126项均有tracking，初始仅32项到12-21、94项停12-17；用户授权后已执行 `sudo systemctl start qre-showcase-roller.service`，服务正在幂等续跑，完成后复核。
- 聚类冻结330股扩展至2026-12-21，仍仅3笔闭合交易/3只有交易，证据不足、不策略化；`.tmp/job374-cluster-forward-20261222/forward_summary.json`。评估IC阶段因既有object dtype sqrt错误跳过，预检和回测完成，未掩盖该限制。
- Alpha191门禁25 passed，`full_scale_allowed`继续false，未扩大全量。汇总证据 `.tmp/mainline-acceptance-20261222/evidence.json`。本轮未跑全市场全期回测、未修改生产数据、未提交文档变更。

## 2026-12-21 Round 2 精准返修（待最终放行，未提交）

- 仅修外部指定4项：SMS窗口UPSERT原子重置、Agent API默认关闭、前视periods静态闸、前端tp/ts零值过滤；raw继续禁用，worker锁qfq。
- A+D=32 passed，指定四文件=113 passed；真实PG同分钟拒绝/回拨放行且hits=1。
- 未改生产数据、未全量回测、未真实支付、未commit/push。ECS部署与healthz/Agent API验收结果见09/10。

## 2026-12-20 Round 1 四批修复完成，交 Round 2

- `55_PAID_BETA_PRELAUNCH_AUDIT_2026-12-20.md` §5 已逐项勾选，含文件/行号/测试；09/10/11 同步记录。
- 四批定向 A=15、B=73、C=129、D=152 passed；JS/静默与四批合计 89 passed/14 skipped。最终全量 **4121 passed、38 skipped、0 failed，600.70s**，详见 10 号。
- 公网 healthz/new=200；人工履约工作台已在 9090；worker qfq+backtest_store active、轻槽=1、timer=18:10；未真实支付/全量回测。
- 未 commit/push。外部复审若发现问题，仅做对应返修并复跑相关测试；用户确认后再分批提交。

## 2026-12-20 付费内测上线前审查与专项修复交接（Round 1 → 待修复 → Round 2 复审）

- 完整审查结果、证据行号、文档偏差与分批修复清单见 `docs/agent/55_PAID_BETA_PRELAUNCH_AUDIT_2026-12-20.md`。
- 关键红线提醒：**切勿在未解决 P0-10（HFQ 尺度做仓位/手数/最低佣金 + QFQ K 线减 HFQ 成交价）前先修通 P0-9（`worker/runner.py:338` + `gui/engine.py:549-553` 绕过 env）同时保留 `QRE_PRICE_BASIS=raw`**。
- WSL Agent 按 `55` 号文档第 5 节批次 A→B→C→D 逐批修复、补齐自动化测试与只读生产核验记录，写入 `09_CODING_HANDOFF.md` / `10_REVIEW_REPORT.md` 并在 `55` 号文档勾选进度；完成全部批次并自检绿灯后暂停提交，等待 Round 2 复审。

## 2026-12-16 回测11.62倍性能专项（验收通过，生产化待做）

- 股票序普通表全市场5201股vectorized 815.115s，相对157.91分钟基线11.624倍。当前simulator/vectorized全量订单、交易、净值逐值一致。
- 证据与复现见52号专项及`.tmp/perf-symbol-layout-backtest-full/current-engine-parity.json`。实验表UNLOGGED且仅含本策略字段，未部署；生产化需通用字段、日更同步、恢复和回退。

## 2026-12-16 全量前冒烟用户确认（已部署，待人工验收）

- 用户显式`review_required=true`的登录smoke创建`smoke_reviews`，锁定最终YAML哈希、完整参数和原始输入；内部批跑/游客/full路径不变。
- 冒烟完成跳现有结果页，展示真实指标、收益曲线/交易点、参数与策略原文；pending可确认或拒绝。批准复用`/api/jobs`全部权限/配额，从审核单同源创建full；拒绝不建单，重复批准返回同full。
- 审核pending的completed冒烟保留云端产物，决定后清理；结果摘要/审核单保留。当前事务连接复用已覆盖，避免误删。
- 10项审核测试+相关337 passed/14 skipped；真实浏览器完成结果可见→确认同参full及拒绝不建单，零JS错误。证据`.tmp/smoke-review-browser/`与`deploy/saas/public-beta-audit/smoke_review_browser_audit.py`。
- 已部署ECS，公开只读200、匿名审核401、生产审核单0；回滚`/tmp/qre-deploy-20261216T035756Z.bak`。未跑真实全市场、未commit/push。

## 2026-12-16 P0 付费内测续（已部署，支付关闭）

- 持久化待支付`payment_code_url`并支持刷新恢复；订单历史可继续支付、退款、恢复失败单次权益。续费/真实渠道规则不变。
- 浏览器7项通过：白名单拒绝、单次购买与结果、会员生效、刷新续付、页面退款、移动端，零JS错误。扩展相关422 passed/14 skipped。
- 生产新增payment_code_url列，回滚`/tmp/qre-deploy-20261216T023911Z.bak`；enabled/native仍false。未commit/push。

## 2026-12-16 P0 付费内测购买与回测闭环（已部署，支付关闭）

- 合同`change_requests/CR-2026-12-16_paid_beta_purchase_flow.md`。已上线默认关闭的支付灰度、用户ID白名单、套餐/单次购买弹窗、本地SVG二维码、协议版本留痕、订单轮询/关闭与去回测。
- Native真实退款申请/查询、同退款号安全重试、渠道SUCCESS才撤销权益；续费订单退款会保留其他有效会员，迟到支付回调不会恢复已退款订单。失败/取消/过期的单次任务可幂等恢复原权益。
- 真实浏览器隔离库通过：非白名单拒绝、单次购买→核销→Worker回传→结果页、会员生效、375px；零JS错误。证据`.tmp/paid-beta-browser/evidence.json`与截图，测试脚本`deploy/saas/public-beta-audit/paid_beta_browser_audit.py`。
- 相关回归374 passed/14 skipped；线上会员/新建/经典页200，商品API明确enabled=false、native_configured=false。未创建真实订单、未配置商户、未发生资金、未跑全量回测。
- ECS回滚`/tmp/qre-deploy-20261215T194102Z.bak`；qrcode 8.2已安装，新Schema仅新增terms字段和refunds表。下一步只按54号手册做商户就绪后的真实收退款验收；不commit/push。

## 2026-12-10 回测引擎10倍性能专项（未达标，停止实验）

- 基线`ec1ce47`，实验分支`perf/backtest-10x`；未部署ECS、未替换生产worker、未commit/push。
- 已完成数据装载/事件循环/IC/净值/Excel等分阶段优化；250股全期非profile backtest 38.495s、RSS约800MiB，数据读取在同8核内显著提速。
- 原run适用的192股：103,873订单、51,928交易、784,141净值行逐值一致；ST元数据差异与3只历史数据修订已明确排除，不冒充全量对账。
- 第五版约4分30秒仅完成约166股，明确无法达到10倍，已停止。最终相关289 passed；无完整最终倍率，禁止部署/提交。后续需单独解决TimescaleDB随机I/O架构问题，详见52号专项。

## 2026-12-10 注册canonical通用时间外研究（已部署，待验收）

- 新`factor_campaign.py`统一入口，接受Alpha191短名或注册canonical；通用评估复用EvaluationEngine，策略模板新增`build_factor_rank_strategy`，旧Alpha191接口、固定池、selection哈希和resume保持不变。
- canonical不复用Alpha191固定±0.2/±0.5阈值：训练期 pooled q20/q50/q80生成高/低方向入出场阈值，随selection在任何回测前锁定，测试期不得重估。
- 真实5股通道B两因子、四阶段全部ok，resume全SKIP/failures=0。Alpha125低秩训练+10.00%→时间外+2.04%/超额+11.53%，仅review_only；小市值高秩训练−1.07%→时间外−5.32%，rejected。证据`.tmp/factor-campaign-channel-b-smoke/`。
- 门禁收紧：训练与时间外总收益都必须>0，且时间外交易>0、超额>0才review_only；负收益但正超额不再误放人工复核，full_scale_allowed恒false。
- 31项相关测试通过，ECS四次部署健康检查200；回滚`/tmp/qre-deploy-20261209T160052Z.bak`至`160123Z.bak`。未commit/push、未全量。

## 2026-12-09 Alpha191研究驱动进度与安全续跑（已部署，待验收）

- `--resume`仅在请求与request.json完全一致且selection SHA256不变时生效；不重连DB、不重算IC、不重选候选。改变固定池/窗口/策略参数或篡改selection均拒绝。
- 只有research manifest backtest=ok且绩效JSON可解析才SKIP；否则续跑该阶段。新增IC、锁定、START/DONE/SKIP及汇总日志，策略YAML参数不一致也拒绝。
- 27项相关测试通过；真实5股首次train/test各41.8s/40.4s，resume两阶段均SKIP、failures=0。证据`.tmp/alpha191-campaign-resume-smoke/`。
- 已部署ECS，健康检查200；回滚`/tmp/qre-deploy-20261209T112934Z.bak`。未commit/push。

## 2026-12-09 因子通道B只读复核（DONE，旧待办销项）

- 真实DB确认通道B已于2026-10-19完成并入日更，路线图“待做”为漂移。8个canonical均已注册；timer enabled/active，最近Result=success/exit=0，行情与circ_mv最新均为2026-12-09。
- 最新5580股中，125/250/500/1000日沪深300 alpha覆盖5331/4976/4572/3869；528/792/1320日上证alpha覆盖4534/4291/3179，随窗口下降符合满窗及上市历史规则，不按缺数修复。
- small_cap_reversal最新1105只，仅为最小市值20%组；独立截面复算max_diff=0、组外全NaN。两股alpha125各601点，独立慢公式max_diff≤7.589e-18、NaN mismatch=0。
- 证据`.tmp/channel-b-audit-20261209.json`。无代码/写入/回填/回测；全历史极值扫描非必要已停止。后续只能复用现成列做固定池训练/时间外研究，不重复因子开发。

## 2026-12-09 Alpha191固定池时间外研究驱动（已部署，待验收）

- 新`scripts/alpha191_campaign.py`统一固定池、训练期1/3/5日IC筛选、候选锁定、训练/时间外回测及标准报告；任何回测前落selection，测试期不重选，永不自动放行全量。
- `AlphaEvalConfig.ts_codes`默认None向后兼容，评估结果新增全周期rankIC均值；24项相关测试通过。
- 真实5股零候选分支未跑回测；降低阈值仅为管线验证后，Alpha014低秩完成训练+28.5647%/超额+7.6976%、次年−17.8330%/超额−8.3397%，门禁rejected、failures=[]。证据`.tmp/alpha191-campaign-driver-smoke/`与`.tmp/alpha191-campaign-driver-full-smoke/`。
- 已部署ECS，公网健康检查200；回滚`/tmp/qre-deploy-20261209T095043Z.bak`与`/tmp/qre-deploy-20261209T095051Z.bak`。未commit/push。

## 2026-12-09 Alpha191第四批训练/时间外验证（DONE，停止全量）

- 固定100股，训练期8候选仅Alpha014/020低秩入选，未根据测试期重选；证据`.tmp/alpha191-batch4-ic/selection.json`。
- 014训练+31.4952%/超额+10.6280%，次年−16.7869%/超额−7.2936%；020训练+22.2308%/超额+1.3637%，次年−15.7560%/超额−6.2627%。两者均跨期失效，禁止全量。证据`.tmp/alpha191-batch4-smoke/summary.json`。
- 本批是时间外门禁直接否决训练期赢家的实证；后续不得用训练期IC/收益替代次年验证。未改代码、未跑全量。

## 2026-12-09 job374冻结聚类时间外验证（DONE，证据不足）

- 冻结165只显著股、4簇/噪声与165只对照，原策略验证2026-11-17～12-08；330只覆盖完整，未重训聚类。证据`.tmp/job374-cluster-forward-20261209/forward_summary.json`。
- 窗口内所有组闭合交易均为0，仅28只出现未平仓浮动收益；不能用未闭合结果宣称延续或否定簇超额。各组等权超额中位数均为−1.5348%，主要受大量零收益账户相对上证+1.5348%的机械影响。
- 结论：原4簇没有获得可交易的时间外证据，不进入策略化；后续验证窗口须覆盖足够穿越信号和闭合交易，不扩大本次短窗口结论。未改代码、未跑全量。

## 2026-12-09 Alpha191第三批IC优先与100股复核（DONE，停止全量）

- 8个候选先IC初筛，Alpha003/004低秩入选；5股003收益−5.4922%，004收益+5.6581%/回撤−7.5155%/Sharpe0.4399。证据`.tmp/alpha191-batch3-ic/selection.json`与`.tmp/alpha191-batch3-smoke/summary.json`。
- Alpha004固定seed191004的100股复核：收益−14.2653%、上证+9.9939%、超额−24.2592%、回撤−23.0118%、Sharpe−0.4794、7607笔，5股正收益未泛化，禁止全量。证据`.tmp/alpha191-alpha004-100/summary.json`。
- 本批证明IC优先只能减少无效回测，不能替代样本外股票池验证；5股正收益不得直接作为策略有效证据。未改代码、未跑全量。

## 2026-12-09 Alpha191第二批候选小样本（DONE，不扩大）

- 固定5股两年与统一rank参数，Alpha001低/006低/012高/018高均完成，预检信号非零；结果`.tmp/alpha191-batch2-smoke/summary.json`。
- Alpha001低秩+2.7918%、回撤−19.7891%、105笔/3股，Sharpe0.1787；001的10/20日rankIC转负，样本收益不足，不进入100股。
- Alpha006低−7.6038%、Alpha012高−8.1199%、Alpha018高−7.6038%，均淘汰。006/018因全期持续满足入场，交易与收益完全相同，不当作两条独立证据。
- 19项模板合同通过；未跑100股/全量、未改代码。下一批先跑IC初筛再决定是否消耗完整回测，避免仅凭公式可解释性选股。

## 2026-12-09 保存股票池连续命中（已部署，待人工验收）

- 复用现有新增/移出快照，新增`consecutive_hit_leaders`：仅当前命中股票，从最新向前连续计数，移出重进从1开始；单位为连续快照数，不冒充自然日。
- 详情新增最多20只连续命中榜，历史表不重复下发60天全量stocks；CSV新增连续命中快照数，导出按原最新名单排序。最多读既有60条快照，无新表、调度或回测。
- 181 passed/14 skipped；公网模板和匿名401通过，375px无横溢、pageerrors=0。证据`.tmp/stock-pool-streak-public-20261209.json`，回滚`/tmp/qre-deploy-20261209T052932Z.bak`。未commit/push。

## 2026-12-09 ema_250_hfq_v2并存落地（已部署，待人工验收）

- indicators新增`EMAHFQV2Factor`与close/250日更配置；旧`ema_250`未改。新列从既有全市场shadow导入，15,027,477行/13,585,725非空/5869只，逐值mismatch=0、缺行0，未重算全市场。证据`.tmp/ema250-hfq-v2-import-audit-20261209.json`。
- registry/NL/SaaS目录已含新canonical；同步补齐`stoch_j_9_3_3`命名并过滤`_repair_audit_`维修表，最终900/900中文字段、无失效canonical。公网API可见新列。
- 游戏默认仍是旧EMA250；只有`QRE_GAME_EMA250_CANONICAL=factors.stock_daily_overlap_close.ema_250_hfq_v2`时灰度替换。真实DB开局新列1282点、max_abs=4.32e-05、mismatch=0；同局5个其他旧因子各1点差异，未纳入本轮。证据`.tmp/ema250-hfq-v2-game-smoke.json`。
- QRE 212项、registry/stock pool 91项、游戏/价格口径85项通过；indicators目标5项通过。`test_repair_plan.py`2项既有基线断言因后续统计因子扩展失败，与本轮overlap改动无关，未改断言。
- 滚动日志线上unit已有`PYTHONUNBUFFERED=1`，systemd verify通过且既有成功日志完整；未重复安装、未手动触发全118。代码均已部署ECS，公网游戏默认不变，未commit/push。

## 2026-12-09 《我不是股神》入场页与本地战绩（已部署）

- 入场页含标题、时长/资金设置与96字规则；终局按game id去重缓存最多50局，含标的、区间、收益、回撤、权益、磨损和交易次数，不缓存K线。
- 入场页历史表与“入场/战绩”返回入口完成；80 passed/14 skipped、TV_CHECK_ALL DONE，250回合真实浏览器缓存去重/指标/375px/pageerrors=0通过。
- 公网8092 HUP后新标记均存在，证据`.tmp/game-entry-history/`。未commit/push。

## 2026-12-09 ema_250消费者兼容评估（DONE，建议并存）

- 直接代码消费者仅游戏默认11因子；NL/向导/股票池可动态选择，QRE统一按hfq因子÷K线末adj_factor做展示换算。经典目录无ema_250直接引用。
- 最新日5579个可比值中117只close×adj与EMA250上下状态改变，直接替换会改变信号；最大偏差样本超过最新hfq价格本身。
- 推荐新增`ema_250_hfq_v2`版本列与canonical，保留旧列用于历史复现；游戏先小样本灰度，新策略默认新列，禁止直接覆盖旧列。证据`.tmp/ema250-consumer-impact-20261209.json`。

## 2026-12-09 ema_250影子与STOCH J复权纠偏（进行中）

- ema_250全市场shadow/audit已完成：5869/5869成功，15,027,477行、13,585,725非空，覆盖2009-01-05～2026-12-08。168只空/短历史已定向补全空值记录，生产未切换。
- 审计差异13,181,522行、影响5701只；最新日5420个可比值中5418个不同，属于全市场价格口径迁移，不得当局部补丁直接换名。证据`.tmp/ema250-full-shadow-audit-20261209.json`。
- 5股独立重算证明STOCH K/D最新值正确；首轮J全量漏设`IND_PRICE_BASIS=raw`导致复权口径错误，5股raw纠正后全部对齐。
- 已强制factor_admin子进程raw并通过16项测试、部署；J raw全量5869/5869成功、失败0。最新日5575个非空J与3K−2D不一致=0，证据`.tmp/stoch-j-latest-raw-audit-20261209.json`。队列13/13 fulfilled，纠偏闭环完成。

## 2026-12-09 stoch_j派生因子（DONE）

- 新增独立STOCHJFactor与9/3/3配置，仅输出J=3K−2D；修复sample-codes执行范围与短历史None，15项worker测试及3项因子/管理测试通过。
- 全量14,957,075个非空值、5865只有效股票，首日2009-01-21、末日2026-12-08；另4只短历史无有效值为预期，合计5869只处理完成。
- 缺因子队列13/13 fulfilled，已部署。证据`.tmp/stoch-j-full-audit-20261209.json`；新增修复未commit/push。

## 2026-12-08 ema_250两股全历史影子修复（DONE，生产未切换）

- 000001.SZ/600519.SH按raw close×adj_factor全历史重算，独立250日SMA播种+alpha=2/251、adjust=False递推与pandas_ta逐值差0。
- 影子`factors.ema250_repair_shadow_20261208`含4273/4348行，审计表同步落库；生产`stock_daily_overlap_close`未改。
- 证据`.tmp/ema250-two-symbol-shadow-20261208.json`与`.tmp/ema250-independent-formula-check-20261208.json`。旧基线差异延伸到最新日，扩大前须按影子换名流程评估，不直接全库重算。

## 2026-12-08 默认参数缺因子闭环（已部署，1项派生列人工）

- 空params默认因子进入官方链；标准MACD别名规范化并直接验收。修复oneshot退出杀daemon样本的问题，新启动任务会等待至阶段终点。
- `stoch_j`非官方stoch输出，sample证明只产K/D，保留failed人工项且不自动重试；队列12 fulfilled/1 failed/0 active，无全量回填。
- 112项相关回归通过；回滚`/tmp/qre-deploy-20261208T153446Z.bak`，未commit/push。

## 2026-12-08 多参数缺因子闭环（已部署）

- factor_admin支持嵌套params；worker支持MACD参数/别名规范化、schema表名映射、已存在列直接验收，sample待确认前也先检查避免重复全量。
- 10项状态测试通过；真实队列10项已满足，3项保留人工，未执行全量回填。回滚`/tmp/qre-deploy-20261208T143939Z.bak`与`/tmp/qre-deploy-20261208T144237Z.bak`，未commit/push。

## 2026-12-08 历史收益曲线全量治理（DONE）

- 指定run 20261116T080756936506顶部与曲线已统一19.3519%/超额7.3106%；另13条终点异常与3条缺列全部离线验证后迁移，原文件备份`.tmp/curve-original-20261116T080756936506/`与`.tmp/curve-migration-batch16-backup/`。
- `migrate_initial_capital_curve`支持shared/shared_cash及NaN→null；新增`audit_return_curve_consistency.py`。测试5项通过。
- 最终本地291条与生产1436条指标/曲线/基准/超额不一致均0。证据`.tmp/return-curve-audit-all-20261208.json`、`.tmp/production-return-audit-20261208.json`。未commit/push。

## 2026-12-08 全118经典策略滚动（DONE）

- 21:53服务`Result=success/ExecMainStatus=0`，公网126/126均有tracking，无untracked，日志无“滚动失败”。
- 网络有限重试与last_daily早退均生效；最终日志`.tmp/full118-roll-resumed-final-20261208.log`。未commit/push。

## 2026-12-08 滚动重复计算优化（已部署）

- `last_daily>=target_date`直接返回，不再为已完成日期重建全市场状态，避免数小时无效重复计算。
- 24 passed/1 skipped；已恢复续跑，公网76项跟踪。回滚`/tmp/qre-deploy-20261208T115900Z.bak`，未commit/push。

## 2026-12-08 分钟入库、滚动重试与chunk压缩（压缩DONE）

- 12-08分钟入库1,355,460行；滚动网络重试23 passed/1 skipped并恢复。
- 批量压缩220 chunks完成，T-7未压缩=0，最新与旧样本查询正常；可用磁盘187G→393G，释放约206G。日志`quant_ts/logs/minute_compress.log`。
- 全118滚动仍运行，未宣称完成；未commit/push。

## 2026-12-08 缺因子申请自动闭环（已部署）

- 12-08分钟CSV入库1,355,460行，最新15:30，审计一致。
- 全118滚动在CF-059回传遇SSL EOF，`_http_json`加入3次有限重试，23 passed/1 skipped；已恢复续跑，回滚`/tmp/qre-deploy-20261208T112202Z.bak`。
- 单chunk压缩7.9秒，is_compressed=true，5,920,458行可读；剩余旧chunk批量压缩后台执行中，未宣称完成。未commit/push。

## 2026-12-08 缺因子申请自动闭环（已部署）

- 新`factor_request_worker.py`复用官方sample/confirm/full-backfill/recheck，单活跃请求、非阻塞锁、原子队列；只接受period明确的归一化内置因子，多参数/默认参数仍走人工factor-admin。
- 7 passed覆盖启动、确认、完成、失败、单活跃和手动项跳过；5分钟timer已enabled/active，真实空转manual_required，未创建任务。
- ECS回滚`/tmp/qre-deploy-20261208T105330Z.bak`，未commit/push。

## 2026-12-08 ema_250历史复权基线审计（DONE）

- 反推近期EMA递推隐含输入，四只主要样本的implied_factor与当前adj_factor在舍入范围一致，而全历史重算仍与存值不同。
- 根因收敛为2026-10原始价迁移的历史EMA基线不一致；不是近期行情或pandas_ta递推公式差异。
- 修复方向为受影响股票全历史重算刷新基线，不能只补10月窗口。证据`.tmp/ema250-audit-20261208.json`，未改库/未重算。

## 2026-12-08 Alpha191四候选小样本（DONE，不扩大）

- 5股×两年：Alpha062高秩188笔、收益−3.7719%、回撤−8.9564%、胜率52.66%；Alpha030低秩172笔、收益−16.2050%、回撤−26.6117%、胜率42.44%。
- Alpha070/150低秩均0交易，无法评估；CLI无基准参数，超额为null，不伪造对比。
- 结论：此批次不支持100股或全量，保留产物`.tmp/alpha191-candidate-smoke/`，未改代码。

## 2026-12-08 分钟CSV增量入库（DONE）

- 8080任务`20261208T100207665473` completed：34天入库、34个CSV校验后删除、失败0，约15分钟；最新水位2026-12-07 15:30。
- 首次失败根因是uv运行环境缺psycopg2；8080 daily_jobs与systemd ExecStart统一使用`quant_ts/.venv/bin/python3`，systemd备份`/tmp/minute-csv-ingest-pre-20261208.service`。
- 新增`test_minute_ingest_uses_quant_ts_project_venv`通过；最近8日rows_csv==rows_db。未commit/push。

## 2026-12-08 全118滚动日志可观测性（进行中）

- 当前journal仅Starting，缓冲使中途成功/失败明细不可见；公网已有6项跟踪数据，进程仍运行。
- service新增`PYTHONUNBUFFERED=1`，verify与ECS同步通过；本机待当前滚动结束后安装，避免重复触发。回滚`/tmp/qre-deploy-20261208T084041Z.bak`，未commit/push。

## 2026-12-08 经典策略ItemList结构化数据（已部署，待人工验收）

- showcase新增ItemList JSON-LD，成员仅verified公开策略，含实际区间与Dataset链接。
- 42 passed/14 skipped；公网126项，首尾83/355正确。回滚`/tmp/qre-deploy-20261208T083756Z.bak`，未commit/push。

## 2026-12-08 经典策略滚动调度时序（已部署）

- 原18:10早于panel实际完成约18:25，改工作日18:35，避免读取未齐因子；service/timer已安装并verify，ECS回滚`/tmp/qre-deploy-20261208T083352Z.bak`，本地备份`/tmp/qre-showcase-schedule-pre-20261208/`。
- daemon-reload即时触发一次全118生产滚动，当前进程正常运行；已有CF-001/003/044/399跟踪数据不变。未commit/push。

## 2026-12-08 公开回测Dataset结构化数据（已部署，待人工验收）

- 公开结果新增Schema.org Dataset JSON-LD，含真实区间、核心指标及JSON/CSV下载；私有结果不输出。
- `_result_seo`改读summary实际区间，params仅回退，与showcase口径一致。
- 41 passed/14 skipped；公网399/279解析通过，370无JSON-LD。回滚`/tmp/qre-deploy-20261208T082944Z.bak`，未commit/push。

## 2026-12-08 本轮功能包提交基线

- QRE push完成：`ce93c52`、`00109b0`、`af307cb`、`9512691`、`946d4ff`；indicators GitHub push完成：`c963d5c`。
- 游戏快照、运行日志、`scripts/ema_sma_priority.py`和indicators配置备份继续保留未提交。此前条目中的“未commit/push”为当时流水，以本基线为准。

## 2026-12-08 小批量经典策略生产滚动（DONE）

- CF-001/003/044各21行及CF-399 6行均已生产upsert，公网data_until=11-30，tracking与收益延伸正常。
- CF-001/003初次因子股301458的冻结日行情在后续数据中缺失而失败；`roll_symbol`现只从下一有效bar续跑，不虚构冻结日信号，pending sell在下一有效bar执行。
- 21 passed/1 skipped，重试两策略各21行成功。回滚`/tmp/qre-deploy-20261208T081707Z.bak`；未commit/push。

## 2026-12-08 保存股票池日更自动刷新（已部署）

- 新`refresh_saved_stock_pools.py`复用worker token调用refresh-all；panel-factors-daily新增成功后的`ExecStartPost`，失败不触发。
- 3项测试、dry-run及systemd verify通过；真实接口`enqueued=0/jobs=[]`，未创建任务。本机drop-in已生效，ECS回滚`/tmp/qre-deploy-20261208T081249Z.bak`。
- 原“未接自动日更”状态结束；未commit/push。

## 2026-12-08 CF-399生产增量（DONE）

- 6行生产upsert成功，公网`data_until=2026-11-30`、tracking 11-23起6日，总收益43.7395%；冻结基线与历史交易未改。
- 日志`.tmp/cf399-roll-push-20261208.log`。继续以CF-001/003/044验证通道、Keltner与短覆盖物化因子三类策略。

## 2026-12-08 CF-399全市场滚动冒烟（PASS）

- 首轮发现冻结后新上市股票携带新增初始资金进入组合，造成3850万元权益跳变；已固定基线宇宙，阻断新账户中途计入。
- 复验5193股、0新增账户、6个交易日约105秒；逐日权益与前日复利最大差0.052元，末权益747589304.45。日志`.tmp/cf399-roll-dry-run-fixed-universe-20261208.log`。
- 修复已同步ECS，回滚`/tmp/qre-deploy-20261208T080530Z.bak`；未跑全量回测。

## 2026-12-08 本地视频制作数据包（DONE，待人工验收）

- 新`scripts/video_package.py`：Run ID或Job ID定位完整本地回测，复制视频所需聚合数据与指定个股明细，生成安全`video_package.json`和`FILES.csv`，拒绝覆盖非空目录。
- 3项测试通过；Job400真实包已生成：`/home/van/qre-outputs/video_packages/job-400`，29文件、3.7MB，含300604/000933/002731，无request/日志/连接信息。
- 最终31 passed/1 skipped，脚本已同步ECS；回滚`/tmp/qre-deploy-20261208T075438Z.bak`。未跑回测，未commit/push。

## 2026-12-08 北交所异常低价复核（无需修复）

- 以精确条件`ts_code LIKE '920%.BJ' AND low < 0.2*close`只读COUNT，生产结果为0；此前修复已生效，旧待办属于未销项。
- 14号F-24已标完成；未执行UPDATE/DELETE，未重算因子或回测。

## 2026-12-08 经典策略持续净值滚动器（已部署，待人工验收）

- 修复三处链路阻塞：生产summary缺Run ID时worker接口回退chart_data标量；CF展示名不再硬等于experiment.name，改Run ID+忽略名称后的YAML内容校验；兼容`artifacts/<run_id>`嵌套目录。
- 对账发现滚动器仍用旧交集口径，已升级为预留初始资金账户：无新bar账户沿用最近权益、未上市账户计初始现金，与当前全期结果同源。
- 相关34 passed/1 skipped，5股完整引擎对账1 passed；真实CF-399单股11-23只读滚动成功，权益734042992.12、持仓1316。未推送showcase_daily、未跑全量。回滚`/tmp/qre-deploy-20261208T073411Z.bak`与`/tmp/qre-deploy-20261208T074659Z.bak`；未commit/push。

## 2026-12-08 未提交功能包盘点与回归

- QRE工作树拆分为MACD(3,10,16)目录、CF实际区间、缠伦结构策略、组合结果懒加载及历史UI/配置等独立包；indicators仓仅MACD配置/文档与一份备份。
- 相关11个测试文件341 passed，`git diff --check`、两仓状态及`check-progress-docs.sh`通过。未commit/push；CF包不包含缠伦或历史运行快照。

## 2026-12-08 CF-044～046实际区间误标（已部署，待人工验收）

- 根因：showcase使用任务请求`params.start/end`而非结果`summary.date_start/date_end`；三项物化因子仅从2025-06-26存在，故请求2009年但实际只有311个交易日。
- 列表优先展示summary真实区间，缺失才回退params；静态CF索引同步。2026-11-14验收快照118项扫描确认仅这三项误标，修后错配0。
- TDD RED→GREEN，showcase相关13 passed；ECS已部署，公网279/280/281均为2025-06-26～2026-10-30，正常399不受影响。回滚`/tmp/qre-deploy-20261208T072834Z.bak`；未commit/push。

## 2026-11-25 公网个股明细归因字段恢复（DONE，待人工验收）

- job400 `/symbols` 空白为 `/api/results/400/symbols` 返回404“无归因数据”，不是前端渲染故障。收益口径迁移用新 `chart_data` 整体覆盖，漏保留原 `tag_analysis`；生产备份 `results_curve_backup_20261125` 中该字段完整。
- 先只恢复job400小样本，接口200、页面2377只后，再按同一条件批量恢复；实际UPDATE 1+263条，剩余可恢复缺失0。仅补 `tag_analysis` 键，收益指标、曲线和summary未改，无需重跑回测或重启服务。
- 审计表 `results_tag_restore_audit_20261125`；现有 `tests/test_gui_saas.py` 102 passed。公网浏览器已见神火股份等明细，399/400/404收益值保持不变。未改代码、未commit/push。

## 2026-11-25 MACD(3,10,16)金叉全期全量（DONE）

- 冒烟job1554 completed；全量job1555 completed/error=null，真实T/T−1金叉入场、死叉出场，20日/T+1开盘/batch每股10万，2009-01-05～2026-11-24。
- 5201只/5191只有交易/933229笔，总收益+5.3483%、上证+88.6712%、超额−83.3229%、回撤−26.0495%、胜率34.5602%。运行18:40:06～21:18:00约157.91分钟。
- run `20261125T104006148811`；公网/8081总指标与曲线均5.3483%，合同2026-11-25.1。证据`.tmp/macd-3-10-16-backtest/`，未做死叉、未改代码。

## 2026-11-25 MACD(3,10,16)因子（已入库并部署）

- indicators close配置新增3/10/16，日更timer沿用同config且enabled/active；目标`macd_3_10_16/macds_3_10_16/macdh_3_10_16`。
- validate失败0，000001.SZ全历史独立计算逐值对齐；全量5866/5866、失败0，最新日三列各5567非空。证据`.tmp/macd-3-10-16-20261125/`。
- QRE注册表898字段、NL目录与SaaS元数据已同步，公网API三项中文名/canonical可见；66项测试通过。修复目录校验空引用及shadow/backup表混入。未commit/push。

## 2026-11-25 基准补数与收益口径统一（已部署，待人工验收）

- 四大指数2009年各244日已补入并交叉校对；策略统一为预留初始资金账户口径，主指标/曲线/区间卡/重播同源，问号含完整公式。个股首末权益口径本就同源。
- job340公网/8081均为14.7074%，上证91.3642%、超额−76.6568%，基准始于2009-01-05；227/261/340/399/404与个股本地/公网抽查通过。相关307 passed/14 skipped。
- 云端全部270个正式full回测已迁移，总指标vs曲线错配0，118/118公开CF全过；剩余15条非full为7股票池、7已清理冒烟、1个股加工，不适用正式回测曲线迁移。生产备份表`results_curve_backup_20261125`1435行，代码回滚`/tmp/qre-deploy-20261125T064253Z.bak`。代码`6d08f8d`已commit/push。

## 2026-11-25 公开结果页重复摘要卡修正（已部署，待人工验收）

- 用户指出顶部SSR摘要与正式结果重复、UI不统一，反馈成立。删除`#public-result-summary`，四项SEO指标直接复用正式结果原`#metric-strip`，策略名复用`#brief-text`；底部统一样式下载卡保留。
- 相关113 passed/14 skipped；公网job399和8081均200，初始HTML无重复摘要，公网底部下载仍在、本地无公开下载卡。证据`.tmp/public-download-20261125/`，ECS回滚`/tmp/qre-deploy-20261125T042204Z.bak`。未commit/push。

## 2026-11-24 行情与因子缺口补齐（DONE）

- 初始日线/全部因子停于11-20；11-23开机补跑时PG尚未ready导致多管线失败，随后worker两槽长期持共享锁阻塞日更。确认无在跑回测后重启worker释放锁；最终补算期间暂停worker，完成后已恢复active/success。
- 既有幂等管线依次补齐11-23与11-24行情（各5570条）、除权修复、reference/derivatives、技术因子、Alpha191、panel、聚类、barometer与refresh；未直接UPDATE生产表、未跑回测。
- 最终`/api/admin/factor-status`：daily_watermark=2026-11-24，green=1093、lagging/red/stale/yellow全0，滞后表空；refresh last_data_date=2026-11-24。证据`.tmp/public-download-20261124/factors-final.json`。
- 分钟线仍停2026-10-21，源CSV未提供，不能补造；showcase roller仍因本地experiment.name与ECS CF-*映射校验失败，未绕过，与行情/因子入库分开待修。未改代码、未commit/push。

## 2026-11-24 公开结果页底部下载区（已部署，待人工验收/commit）

- 公开SSR摘要卡不再展示下载链接；JSON/CSV/返回经典策略移至页面最底部`#public-result-download`，复用`chart-box/chart-title/result-action-buttons/btn btn-ghost`，未新增CSS、灰色小字或功能。
- 实测8081发现既有`seo_result`未定义导致500；模板统一`default(none)`，本地私有结果恢复200且不渲染公开下载卡。
- 相关113 passed/14 skipped；公网job399初始HTML摘要下载链接0、底部3个ghost按钮，8081操作卡保留。证据`.tmp/public-download-20261124/`；ECS最终回滚`/tmp/qre-deploy-20261124T031310Z.bak`。未commit/push。

## 2026-11-23 回测结果Google收录改造（已部署，索引处理中）

- `_showcase_items()`成为SSR/API/sitemap唯一verified白名单来源；showcase初始HTML输出真实指标和job链接。公开job初始HTML含唯一title/description、策略/区间/收益/超额/回撤/胜率及JSON/CSV链接；私有页面原行为不变。
- `/sitemap.xml`动态加入showcase与白名单job及lastmod；新`/saas/jobs/<id>/report.json|csv`复用`_require_completed_result`，不放开整个API，不收录私有/分享任务。
- TDD 4项先RED后GREEN；兼容无DB模板与静态OOM守卫后，相关345 passed/14 skipped。ECS已部署，回滚`/tmp/qre-deploy-20261123T151550Z.bak`。
- 无JS实测job399含+41.14%/+32.19%，showcase有真实链接，sitemap133 URL，report JSON/CSV 200；私有job370 report=401且不进入sitemap。普通浏览器SSR卡与主图正常。
- 首次实时测试因robots阻断JS轮询、错误页替换SSR而报软404；已仅新增`Allow:/api/results/`（其余API仍禁），私有summary仍401。复测转为“网址可编入Google索引”，job399已成功加入优先抓取队列。
- sitemap.xml已提交；Search Console当前列表仍显示“无法抓取/0”，线上XML可200访问，状态待后续刷新，不声称全部收录。robots回滚`/tmp/qre-deploy-20261123T152246Z.bak`；未commit/push。

## 2026-11-23 8081历史记录刷新超时（DONE，待人工验收/commit）

- 根因不是WSL或服务未启动：`/api/lab/runs`超过45s，12份SSE超额为null的产物每次列表刷新都重复构建完整曲线与指数，最近7条单项2.5–9.8s，合计超过前端30s超时。
- `_excess_return_of`首次回补后原子写回`excess_return_vs_benchmark`，后续走数值快路径；失败仍返回本次结果。新测试先RED后GREEN，相关217 passed/14 skipped。
- 12份原JSON已备份并一次性回补43.726s；第二次构建1.502s，API HTTP200/1.558s/328条，浏览器“回测记录→刷新”328行正常。8081与ECS已部署，备份`.tmp/lab-runs-null-excess-backup-20261123/`，ECS回滚`/tmp/qre-deploy-20261123T145443Z.bak`；无回测/行情改写，未commit/push。

## 2026-11-22 公网旧详情补建（DONE）

- 用户指出公网仍无买卖点/高度未增强；上轮仅验job399/300033.SZ，验收范围过窄。双域名与ECS模板/CSS哈希实际一致；新复现job399/000021.SZ仍是旧gzip空orders/equity，收益卡因此display:none。
- 审计398–404已有1147份头部详情，300033.SZ外1146份均需补建。小样本任务406重建000021.SZ仅7.124s，271订单/4307净值；公网实测收益949px、整卡1237px、K线749px、买/卖各36聚合点。
- 批量1144/1145完成，仅任务1310（002208.SZ）回传timed out；新建1552补传完成。最终`final.json`审计1147/1147均orders>0且equity>0、needs_refresh=0。公网复验002208.SZ收益1005px、买/卖各36点；job404/000020.SZ收益949px、买36/卖35点。无回测/行情改写，证据`.tmp/symbol-detail-repair-20261122/`。

## 2026-11-22 策略与个股收益曲线单屏展示（DONE，待人工验收/commit）

- 公网与8081共用模板：主策略`#chart-main`和个股`#chart-equity`改共享`.equity-chart-viewport`，桌面`clamp(480px,100dvh-300px,1200px)`、窄屏`clamp(360px,100dvh-340px,900px)`；不改K线、重播、数据或权限。
- TDD先红后绿；首轮预留200px时桌面整卡1339>1249，浏览器发现后改300px并再次先红后绿。相关258 passed/14 skipped、最终模板/守卫51 passed/14 skipped，TV_CHECK_ALL DONE且热路径pageerror=0。
- 公网job399策略图949px/整卡1239px、300033.SZ个股图949px/整卡1237px，均≤1249px视口；K线仍749px，重播949px且退出恢复静态图。8081 run `20261121T155135222010`同为949px。375×844窄屏图504px，图本身完整可见，区间卡堆叠仍允许页面纵向滚动。证据`.tmp/equity-viewport-20261122/acceptance.json`。
- ECS与本机8081已部署，回滚`/tmp/qre-deploy-20261122T101849Z.bak`及最终CSS`/tmp/qre-deploy-20261122T102032Z.bak`；无回测、未commit/push。

## 2026-11-22 个股买卖点与收益曲线缺失（DONE）

- 用户感觉图表尺寸回退，实测主策略图480px、个股收益420px、K线无副图620px且桌面≥60vh均仍在；job399/300033.SZ同类页面K线实际749px。真正回归是详情`orders/equity=null`，前端按合同隐藏买卖点与收益卡。
- 根因：run/output_dir隔离后manifest文件在`<output_dir>/<run_id>/<symbol>/`，`_symbol_output_dir`却只查旧平铺路径。现优先从manifest真实文件解析父目录并保留旧路径回退。
- TDD先红后绿，相关191 passed/14 skipped、TV全套通过；job399/300033.SZ经按需任务405恢复260订单、4084净值点，公网36买/36卖聚合圆环、收益420px、K线749px、重播740px、零错误。ECS/本机worker/8081已部署，未重跑回测、未改行情/因子。其他旧个股用“刷新详情”按需重建；未commit/push。

## 2026-11-21 顶栏《我不是股神》入口（DONE，待commit）

- base主导航新增`我不是股神→/game`，全站可见；不改游戏本体。相关130 passed/14 skipped。
- 公网点击到游戏页成功，375px页面无横溢、主导航内部横滚可显示入口。回滚`/tmp/qre-deploy-20261121T143410Z.bak`，未commit/push。

## 2026-11-21 七组MACD参数全期全量（DONE）

- 用户授权3组非标准金叉+4组全参数死叉；真实T/T-1穿越，默认20日、T+1开盘、batch10万/股，全市场全期。首job390因自定义驱动漏evaluation失败；补齐并换v2幂等键后，冒烟391–397全completed，submit预检与worker同源。
- 全量398–404全部completed、错误均为null，后台`bash-sy2smrn2` exit0、日志终标`ALL_FULL_COMPLETED`。
- 金叉：398 6/13/5=967290笔、收益−1.4551%/超额−10.3963%/回撤−45.0476%/112.33分钟；399 15/35/10=419533笔、+41.1351%/+32.1939%/−46.1080%/110.44分钟；400 24/52/18=256546笔、+41.2014%/+32.2602%/−45.8400%/66.87分钟。
- 死叉：401 6/13/5=968126笔、−19.0562%/−27.9974%/−66.5431%/102.55分钟；402 12/26/9=507393笔、−27.4131%/−36.3544%/−64.5821%/60.55分钟；403 15/35/10=419603笔、−27.6321%/−36.5734%/−63.5249%/81.97分钟；404 24/52/18=258301笔、−16.3439%/−25.2852%/−59.3986%/55.82分钟。证据`.tmp/macd-param-grid-20261121/`，未改引擎/数据。

## 2026-11-21 保存股票池、CSV、回测范围与持续快照（DONE，已部署待验收/commit）

- 主代理复核补齐：新表/序列 aguhuice 权限、删除改可访问 modal、懒建函数在 schema 已 apply 时不再执行 DDL。相关172 passed/14 skipped。
- 生产临时pool1完成保存→真实快照447只→CSV→回测回填447只→modal删除，清理后保存池0；375px无横溢。证据`.tmp/stock-pool-ui-20261121/saved-pool-acceptance.json`，回滚`/tmp/qre-deploy-20261121T124106Z.bak`。

- 新增 `saved_stock_pools`/`saved_stock_pool_snapshots`：保存归一化 condition 或完整 strategy_yaml 与 definition_hash；快照只在 worker 真实 summary 回传时写入，`(pool_id,trade_date)` 唯一 upsert，同日重算覆盖同条。
- API 全部按 user_id 归属，列表/详情/删除/刷新/CSV 他人一律 404；刷新只建私有 `stock_pool` light 任务，活跃任务去重；不进入 `/api/results`、不扣回测次数/SU。
- CSV 含代码/名称/收盘价/实际指标列，公式注入前置单引号；`/saas/new?pool=<id>` 仅回填最新真实快照代码，提交仍走 `/api/jobs` 原规范化、股票数上限、全量权限与会员闸。
- 日更后触发：`POST /api/saas/internal/saved-stock-pools/refresh-all`（worker token，limit≤500）显式调用；不改现有调度、不声称自动日更。
- 证据：`test_stock_pool.py` 19 passed；`test_gui_saas.py + test_stock_pool.py` 116 passed；inline JS 30 passed/14 skipped；静默失败 20 passed；unslop UI 3 passed。未跑真实回测、未部署/commit/push。

## 2026-11-21 股票池结果指标与页面体验（DONE，待验收/commit）

- 三入口与最新截面语义不变；`summary.indicators`+逐股`indicator_values`统一向导/NL/YAML指标合同，中文名/精度来自注册表，保留旧left/right兼容字段。
- 页面改三入口卡、对齐向导、动态真实指标列、代码/名称搜索、条件概览和空态；支持键盘tab切换，375px表内滚动且第三入口卡不占孤行。
- 相关253 passed/14 skipped，最终模板/守卫63 passed/14 skipped；公网向导实测447/5572，表头为指数移动均线(5)/(200)，搜索447→1，桌面/手机无页面横溢。证据`.tmp/stock-pool-ui-20261121/`。
- ECS回滚`/tmp/qre-deploy-20261121T053849Z.bak`；无回测，未commit/push。

## 2026-11-20 股票池三入口（DONE，待commit）

- `/saas/stock-pool`改为自然语言/快速向导/高级YAML三tab；统一StrategySpec `data+signal.entry`，仅计算最新截面，不执行exit/交易。
- 向导保留单SQL；NL/YAML经安全闸后读取400日引用字段面板，逐股表达式求值，shift不跨股票。NL纯筛选遇`nl_input_review`仅在本页面自动force重试，硬拒不放行。
- YAML与单SQL真实库名单对账一致；相关388 passed/14 skipped。公网向导job383、YAML job384、NL job385均completed，2026-11-20均447/5572。
- 回滚`/tmp/qre-deploy-20261120T124449Z.bak`、模板`/tmp/qre-deploy-20261120T125147Z.bak`；无回测，未commit/push。

## 2026-11-20 最新截面股票池（DONE，待commit）

- 新`/saas/stock-pool`：登录用户单条件筛选，左行情/因子，右字段或有限数值；最近行情日、空值不命中，不计算指标/交易，不占回测次数或历史。
- 新轻量`stock_pool`队列，本机worker只读查询、ECS接收名单；严格表列/操作符白名单与私有幂等任务。首版不含多条件/保存池。
- 真实库独立SQL对账及SaaS/worker/UI回归385 passed/14 skipped。公网job383示例EMA5>EMA200完成：2026-11-20候选5572、命中447，页面200。
- ECS回滚`/tmp/qre-deploy-20261120T121628Z.bak`，本机worker active；无回测。未commit/push。

## 2026-11-20 冒烟历史隐藏与产物清理（DONE，待commit）

- 8081列表排除precheck/purpose=smoke；云端`/api/results`原本即仅full。终态后删除冒烟run/output、worker沙箱与云端job目录；策略YAML、sidecar、jobs/results摘要和正式任务保留。
- 清理仅限明确冒烟标记与安全受管路径；worker上报unknown保留恢复文件。旧冒烟记录隐藏但不追溯删除；沙箱失效详情链接改纯状态文本。
- 相关302 passed。ECS app+helper已部署，回滚`/tmp/qre-deploy-20261120T013452Z.bak`；本机worker/lab/gui active，8081历史321条全为正式任务，8080=200。未跑真实冒烟/全量，未commit/push。

## 2026-11-20 8081四项新回测缺超额（DONE，待commit）

- 根因：四个本地产物`strategy_performance.json`的新SSE键存在但值为null；8081列表只直读该值，而worker/详情页会按净值日期从上证指数曲线回补，云端结果本就有值。
- `_excess_return_of`仅对`benchmark_code=000001.SH`且新键为null的产物复用`build_lab_chart_data`回补；旧口径不回退，不改历史文件。
- TDD先红后绿，lab相关86 passed；8081重启后四条API超额为−22.7368%/−17.1950%/−24.6851%/−21.5400%，与云端一致。回滚 `/tmp/qre-lab-result-pre-null-fallback-20261120.py`。未commit/push。

## 2026-11-19 全量回测与日更互斥（DONE，待commit）

- 新增`scheduling.py`共享—排他文件锁：heavy从认领到执行/回传持共享锁；quant-ts/indicators/alpha191/panel-factors日更持排他锁。轻量槽和原内存预算不变。
- 自动四管线由`deploy/scheduling/*.conf`包装原命令，日更中心手动quant-ts/indicators/panel-factors复用排他锁；不改上游项目代码。
- 新锁/双向等待/执行期防插入及worker+日更回归98 passed。四个drop-in已安装，qre-saas-worker/qre-gui active、8080=200；实际锁探针共享阻断排他，排他等待28秒取得（双heavy空轮询释放间隙），未跑真实回测/日更。
- 回滚 `/tmp/qre-scheduling-pre-20261119/`。未commit/push。

## 2026-11-19 EMA60/100日四组全量（DONE）

- 重复项复核：job373已不存在，无需再删；保留已恢复completed的job374及run `20261117T082420507871`。
- 小样本375–378全部completed（3/2/1/0笔）后，串行全量379–382全部completed、归属用户6；T+1开盘入场、60/100交易日收盘退出，参数与云端状态复核通过。
- job379 EMA5/200×60：71793笔、收益−12.2298%、超额−22.7368%、回撤−44.4798%，45.46分钟；job380 EMA5/200×100：57032笔、−6.6881%/−17.1950%/−48.2652%，48.95分钟。
- job381 EMA20/200×60：52069笔、收益−14.0779%、超额−24.6851%、回撤−64.7482%，100.23分钟；job382 EMA20/200×100：44422笔、−10.9328%/−21.5400%/−46.1628%，116.80分钟。
- 379/380实际数据截止11-17，381/382截止11-18（执行时最新数据差异）；结果 `.tmp/ema-entry-hold60-hold100-20261119/full_results.jsonl`，后台 `bash-brfu149k` exit0。

## 2026-11-19 9.9元单次回测独立权益（DONE，待人工验收/commit）

- `single_full` 990分/单1次，履约写独立权益，不改tier或会员期限；原额度优先，范围/周期或周期次数不足时才原子核销，股票数和周期不限，因子限制不变。
- 任务绑定订单、`quota_pool=single`，排除会员周期计数与SU；幂等重放不重复扣。未用可模拟退款，已核销不可退且不影响原会员档。
- 会员中心/9090同源显示；相关246项、JS/静默49项通过/14 skipped。ECS已部署，公开商品/页面和临时登录会话API通过，临时数据清理；生产订单0、权益0、任务275，无真实支付/回测。回滚 `/tmp/qre-deploy-20261119T015816Z.bak` 与 `/tmp/qre-deploy-20261119T020012Z.bak`。

## 2026-11-18 MACD/工作树/聚类/Alpha191（DONE）

- MACD仅修000001.SZ/2026-11-05一行12字段，备份和影子表各1行，测试2通过。
- 历史改动219项测试通过；聚类键修复43项通过；真实job374 fit+聚类：165显著/4簇/54噪声，meta_tier空、class_edge=false，产物 `/home/van/qre-outputs/strategy-fit/ema_5_200_hold20_20261118/`。
- Alpha191生成器与CLI 60项通过；示例 `/home/van/qre-outputs/strategy-templates/alpha042_low_rank.yaml`。未跑新回测。

> 2026-11-18 Git 校准：`305f3a7`、`18ae9ff`、`fcf1e13`、`d68844b`、`2c0582d` 均已推送。本文较早条目中的“未commit/push”为当时状态，当前以 Git 为准。

## 2026-11-17 上证指数唯一超额口径（DONE，2026-11-18验收）

- 新口径 `excess_return_vs_benchmark=策略总收益−上证指数首末有效收盘收益`，缺指数null，无持有回退；旧持有统计/曲线/卡/自然涨幅归因移除。
- 相关709+5+54测试、TV全套通过；8081策略/个股实测通过。本地312历史JSON与14个output_dir元数据已备份迁移。
- 生产274/274结果迁移完成，legacy=0、SSE标记274；备份表 `results_backup_sse_20261117` 含274行。job364/365/370/371/372数值抽查均满足策略收益−指数收益=超额。
- 公网job370总收益18.7362%、指数11.0615%、超额7.6746%；策略/重播/个股000628无持有文案或曲线、零浏览器错误。证据 `.tmp/sse-only-migration/public-acceptance.json`。
- ECS回滚 `/tmp/qre-deploy-20261117T124611Z.bak`；未commit/push。

## 2026-11-17 EMA 持有10日/20日四组回测（DONE，job374于2026-11-18恢复）

- 云端完成：job370/371/372。末项job374未重算，从 `/home/van/qre-outputs/gui-console/runs/20261117T082420507871/` 正式run产物恢复；原 `/tmp` 沙箱已不存在，不以此为唯一副本。
- 恢复采用2.1秒/批限速、服务端remaining断点续传；305个本次清单文件全部落盘，job374=completed/progress=100。结果：97555笔、策略+3.8411%、上证指数+11.0615%、超额−7.2204%、回撤−42.7159%、胜率47.3702%。公网summary复核通过。
- result_files仍明确truncated=true（受20MiB边界），不冒充1.1GB全部产物上云。恢复前备份 `.tmp/job374-pre-recovery.json`，日志 `.tmp/job374-recovery.log`。job373未改。

## 2026-11-18 既有测试失败治理（20项已修19项+1项flake，MACD上游阻塞）

- 17项first-success与2项result-help为旧测试缺会员日期/合法代码，更新夹具；个人中心4→5视图更新断言；游戏候选池冷查询/后台刷新/磁盘缓存统一过滤三板残留并新增行为测试。
- 风险报告轮询404根因为daily_jobs非原子写status.json，后台完成时读到半份JSON；改临时文件+replace，连续5次通过。相关215项测试通过，qre-game已重启active。
- 唯一遗留 `test_macd_param_variants_match_offline_recompute`：只读定位确认12个MACD序列均仅2026-11-05单日越界，最大max_abs_diff=1.575891；其余历史均在舍入容差内。原始行情单日替换假设不成立，不能归因于当日未复权。证据 `.tmp/macd-drift-20261118.json`；未改行情/因子数据、未放宽断言。

## 2026-11-17 EMA5×20 / EMA5×200 五日收盘退出（DONE）

- 两项全A全期回测均completed；2009-01-05~2026-11-16、batch、初始资金10万、T+1开盘入场、第5根交易日收盘退出。
- job364 EMA5×20：384476笔、收益+11.1273%、超额+5.3871%、回撤−41.3924%、胜率49.3568%、70.69分钟。
- job365 EMA5×200：116926笔、收益−4.5254%、超额−10.2656%、回撤−42.1267%、胜率46.5500%、51.85分钟。两者持有基准均+5.7402%。
- 参数和策略YAML已复核；结果 `.tmp/ema-entry-20261117/results.jsonl`，job361无效不采用。无代码改动、无commit/push。

## 2026-11-16 单次全期全量回测商品（已部署待验收）

- 新增9.9元单次项目，仅目录与会员中心预览；购买禁用、无权益/订单。77项测试通过/14 skipped。
- 生产回滚 `/tmp/qre-deploy-20261116T151921Z.bak`；未commit/push，建议 `feat(membership): 增加单次全量回测商品预览`。

## 2026-11-16 六项非支付功能包（已部署，待统一人工验收）

- 六项全部完成：经典搜索筛选对比、NL质量、日更状态、板块样本过滤、结果导出分享、免费用户上线通知。
- 206项整包测试通过/14 skipped；公网与375px验收零pageerror。生产通知0，无真实支付/回测。
- 未commit/push；建议 `feat(saas): 完成六项非支付产品功能包`。回滚 `/tmp/qre-deploy-20261116T144908Z.bak`。

## 2026-11-16 NL 持仓与卖出执行语义（已部署待验收）

- 明确期限和收盘卖出由确定性后处理写入YAML；execution配置贯通Spec/GUI/CLI/安全白名单。
- 492项相关测试通过；真实模型最终 holding=5、exit_price=close，无回测。回滚 `/tmp/qre-deploy-20261116T133717Z.bak`。
- 未commit/push；建议 `fix(nl): 固化持仓期限与卖出价格执行语义`。

## 2026-11-16 支付失败补偿与防重放（已部署待验收）

- Native下单失败关闭本地pending并记事件；回调超过300秒拒绝，渠道event id唯一记录。无真实渠道调用。
- 128项相关测试通过/14 skipped；生产事件/异常均0。回滚 `/tmp/qre-deploy-20261116T130207Z.bak`。
- 未commit/push；建议 `fix(payments): 加固下单失败补偿与回调防重放`。真实验收仍等待商户配置。

## 2026-11-16 真实支付验收（BLOCKED：无商户配置）

- 生产所需微信配置全部缺失，备用公钥也未配置；无法执行真实轮换、收退款或渠道账单验收。
- 未发起真实交易。执行手册与回滚停止条件见54号文档；待用户完成商户资料后按手册执行。

## 2026-11-16 支付证书轮换与主动对账（已部署待验收）

- 支持当前+下一平台公钥轮换；管理员主动查单最近100笔，金额/商户校验后幂等履约，异常进入开放队列并在9090计数。
- 126项相关测试通过/14 skipped；生产异常0、订单0，未触发真实对账/交易。回滚 `/tmp/qre-deploy-20261116T122017Z.bak`。
- 未commit/push；建议 `feat(payments): 支持证书轮换与主动对账`。下一项真实商户配置后的证书轮换演练和小额支付退款验收。

## 2026-11-16 会员订单异常恢复（已部署待验收）

- 30分钟未支付订单过期；本人关闭pending、paid履约重试均幂等，续费顺延验证通过。9090新增待支付/过期/关闭真实计数。
- 120项相关测试通过/14 skipped；生产新增 expires_at/closed_at，订单0，无真实支付/回测。回滚 `/tmp/qre-deploy-20261116T120307Z.bak`。
- 未commit/push；建议 `feat(membership): 增加订单超时关闭与履约恢复`。下一项渠道证书轮换与对账。

## 2026-11-16 首收盘基准与经典迁移（已部署待验收）

- 新回测持有基准统一首收盘→末收盘；118经典结果本地+生产完成结构化迁移，无交易重跑。
- 115个全期基准+148.1659%，3个实际短区间+1.7668%；生产118项逐字段对账通过。CF-005索引/showcase改指job232。
- 静态HTML/XLSX未重生；生产备份 `.tmp/classic-buy-hold-production-backup.jsonl.gz`。未commit/push；建议 `fix(backtest): 采用首收盘持有基准并迁移经典结果`。

## 2026-11-16 NL 主备模型（已部署待验收）

- 千帆主模型与 OpenCode Go 备用均已真实编译；主地址断开时备用切换成功。308项相关测试通过，无回测。
- 本地与ECS受限env已更新，密钥未入文档；代码回滚 `/tmp/qre-deploy-20261116T105240Z.bak`，生产env备份 `/etc/qre-saas.env.bak-nl-models-20261116`。
- 已知语义遗留：两供应商对明确持仓5日均曾输出0，需另做持仓约束语义闸。未commit/push；建议 `feat(nl): 增加千帆与 OpenCode 主备编译通道`。

## 2026-11-16 NL 运行绑定与持有基准（已部署待验收）

- 8081 点击运行会自动编译当前 NL，失败即停止；服务端 NL 请求需编译确认，run 保存原文与最终 YAML SHA-256。
- 因子不再截断行情；batch/incremental/shared 持有基准与策略参数、是否交易解耦。历史结果不改。
- 288 项相关测试通过/14 skipped；真实浏览器与合成小样本通过。ECS 回滚 `/tmp/qre-deploy-20261116T102925Z.bak`，本地 lab 与 worker 已重启。
- 未 commit/push；建议 `fix(backtest): 绑定 NL 策略并统一持有基准口径`。

## 2026-11-16 到期降级与模拟退款（已部署待验收）

- 到期/权益历史/模拟退款/9090计数完成；247 项测试通过，无真实支付。
- 建议 `feat(membership): 实现到期降级、权益历史与模拟退款`，未 commit/push。
- 下一步订单超时/关闭/履约重试/续费顺延，再证书轮换和对账。

## 2026-11-16 会员中心（已部署待验收）

- 当前权益/套餐/订单记录已上线，购买未开放；99 项测试通过，移动验收通过。
- 未 commit/push；Native 和会员中心可分别提交 `feat(payments): 接入微信 Native 支付适配层`、`feat(membership): 增加会员中心与订单记录`。

## 2026-11-16 微信 Native 适配层（已部署待验收）

- 下单/验签回调/查单与幂等履约实现；241 项测试通过，无真实交易。
- 未 commit/push；建议 `feat(payments): 接入微信 Native 支付适配层`。
- 商户配置、真实小额支付退款、对账与证书轮换是下一验收门。

## 2026-11-16 模拟支付订单闭环（已部署待验收）

- 商品/下单/查询/模拟支付/幂等会员生效完成；237 项测试通过，生产模拟开关关闭。
- 未 commit/push；建议 `feat(membership): 增加模拟支付订单闭环`。真实 Native 下一阶段。

## 2026-11-16 付费分池扣次与订单状态机（已部署待验收）

- 新档仅 large 扣次、支付周期、管理台授予、订单状态机完成；233+3 测试通过。
- 未 commit/push；建议 `feat(membership): 实现付费分池扣次与订单状态机`。
- 下一步订单表+模拟渠道 HTTP 闭环，再接真实 Native，不在无凭证时尝试支付。

## 2026-11-16 免费层周期额度（已部署待验收）

- 游客/登录新额度真实生效，paid不变；232 项测试通过，生产策略备份已留。
- 建议 `feat(membership): 落地免费层周期额度`，未 commit/push。付费分池扣次与支付仍后续。

## 2026-11-16 会员规模分池与范围闸（已部署待验收）

- 分池/2000上限/80%阈值/NL直接参数防绕过与9090展示完成；212 项测试通过。
- 子代理平台两次 invalid_iam_token，无子代理产出；主代理完成审计。
- 建议 `feat(membership): 分池限制大规模回测并封堵入口绕过`，未 commit/push。

## 2026-11-16 支付周期影子额度（已部署待验收）

- 每条影子用量已有周期与额度，可按用户+周期聚合；150 项测试通过，无权限/支付变化。
- 建议 `feat(membership): 增加支付周期影子额度模型`，未 commit/push。
- 下一阶段才是额度拦截/扣退；支付仍未接。

## 2026-11-16 初版会员 + SU 影子计量（已部署待验收）

- 初版档位定稿于51号；当前只记录 SU，现有权限/支付不变。
- 148 项测试通过，生产账本0行，无新回测。建议 `feat(membership): 增加会员分层设计与 SU 影子计量`，未 commit/push。
- 后续先做周期额度执行与失败/取消/幂等，再接49号支付链。

## 2026-11-16 MCP CLI 登录（已部署待验收）

- 用户本机运行 `qre-mcp-login`，手机号+短信即可，不再网页复制 token；logout 会吊销并删除。
- 143 项测试通过/14 skipped；真实短信需用户本人验收，无新回测。未 commit/push。
- 建议 `feat(mcp): 增加 CLI 短信登录与凭证管理`。说明页与 CLI 可一起提交。

## 2026-11-16 MCP 使用说明页（已部署待验收）

- 地址 `https://aguhuice.com/saas/mcp-guide`；145 项测试通过，桌面/375px验收通过。
- 未 commit/push；建议 `docs(saas): 新增 MCP 使用说明页`。此前两提交已推送。

## 2026-11-16 MCP 本地导出（已部署待验收）

- `qre-mcp-export <job_id> --output ./qre-results` 可供本机 Agent 保存紧凑包；job360 已真实验证并复制本机。
- 权限调整为账号级历史结果，9090 已显示；他人隔离不变。专用 token 已吊销。
- 119 项测试通过/13 skipped；未 commit/push。建议 `feat(mcp): 支持回测结果本地紧凑导出`。
- 后续可选：导出确认后的云端 TTL 策略，必须另行授权，当前不自动删除。

## 2026-11-16 MCP token 自助管理（已部署待验收）

- 用户可从个人中心 → MCP 接入自助创建和吊销 token；真实 UI 验收通过，测试令牌已吊销。
- 224 项测试通过；无登录修复，因为 401 根因是诊断探针漏带 Authorization，不是生产缺陷。
- 未 commit/push；建议 `feat(saas): 增加 MCP 令牌自助管理`。下一项为千问自定义 MCP 实际配置验收。

## 2026-11-16 MCP M2 首次回测（DONE，待验收/提交）

- 公网 MCP 九工具完整真实链路通过；job360 completed/progress=100，结果 `.tmp/mcp-first-result.json`。
- 2 股近 6 个月 EMA5/200：4 笔、总收益 4.1248%、回撤 -3.3257%、超额 -4.6539%；只证明管线，不证明策略有效。
- 本次 token id=1 已吊销并清理临时文件。M1/M2 未 commit/push；建议 `feat(mcp): 支持公网异步小样本回测`。

## 2026-11-16 Remote MCP M1（已部署待验收）

- M0 已提交 `a8fedfb`；M1 已上线 `https://aguhuice.com/mcp`，仅五只读工具、每用户 Bearer 透传。
- 86 项测试通过；公网通用 SDK 匿名/无效 token 正确拒绝。有效 token 正向调用与千问平台仍需用户侧凭证/配置验收。
- M1 建议提交 `feat(mcp): 部署多用户 Remote MCP 服务`，待用户批准；push 未授权。
- M2 异步提交只有在 M1 正向验收后启动。

## 2026-11-16 付费 Remote MCP M0（待验收/提交）

- 路线和 CR 已落盘；只读五工具 MVP 已实现，复用生产 Agent API，不新增算力写入口。
- `85 passed`；stdio 与回环 Streamable HTTP 真实 initialize/list 均通过。未使用真实 token、未调 ECS、未跑回测。
- 用户验收后建议提交信息：`feat(mcp): 增加回测只读 MCP 适配层`；push 需用户明确要求。
- 下一轮 M1：独立公网服务、用户 token/OAuth、nginx 限制、千问与通用客户端实测；不在 M0 自动开放提交或收费。

## 2026-11-15 批准的四项主线全部完成

1. output_dir 按 run 隔离：111 测试，commit bcc625d。
2. ema_250 全历史口径核查：确认非单纯种子问题，未改数据，commit 14ab61e。
3. 安全复核：244 测试，commit a617313。
4. NL 缓存/限流自动清理：206 测试，已部署 ECS；管理台 TTL 与真实计数同源。

本地视频直读已另行 commit 0b1f1b1。无全量回测、无挂起项解禁。

## F2-8 output_dir 隔离（2026-11-15，DONE）

- 每次 GUI run 的实际产物目录为 `<用户 output_dir>/<run_id>`，避免共享目录覆盖；record、CLI 参数、执行器、结果页使用同一路径。
- 111 项相关测试通过；无历史目录迁移、无真实回测、无 ECS 变更。下一项 EMA 口径核查。

## 本地视频 Agent 结果直读（2026-11-15，已部署待验收）

- 视频 agent 从 `http://127.0.0.1:8081/api/lab/runs` 发现 completed run，按 links 读取 overview/chart/risk/symbol，不经 ECS。
- 本地结果/个股页已复用公网模板；真实 run 全链路与浏览器三页通过，209 项相关测试通过。
- 手册 `docs/auxiliary/video/LOCAL_VIDEO_AGENT_API.md`。未 commit/push；后续顺序为 output_dir 隔离 → EMA 口径 → 安全审计 → NL 缓存清理。

## Game 冷开局缓存优化（2026-11-15，DONE）

- provider 级 latest/pool 缓存 + 启动后台预热 + factor_catalog 缓存已发布；随机与因子语义不变。
- 70 游戏/生产测试及 47 前端守卫通过；公网热开局 2.797s（此前 26.16s），不宣称亚秒。
- 快照 display_code 与抽中匿名标的保持一致，真实 DB 代码仍只在终局 reveal。
- 仅重启 WSL qre-game；无 ECS 代码变更。用户已批准 commit/push。

## 《我不是股神》按需公网上线（2026-11-15，DONE）

- 入口 `https://aguhuice.com/game`；Windows 至 `28034a3` 的 S4/换股/终局总结及审计修复已整合，游戏与生产测试 68 passed，前端守卫 47 passed / 13 skipped。
- 采用 on-demand 单股直读 + WSL 主动 SSH 反向隧道，ECS 不落行情明细。`qre-game` 与 `qre-game-tunnel` 已 enabled/active，nginx 已备份并 reload。
- 公网开局、回合、非终局匿名、owner 隔离和真实 DB 终局 reveal 全通过。冷开局约 22–26 秒，未达建议亚秒估算，性能 profiling 为后续优化项。
- 用户已明确要求 commit/push；本轮只提交游戏、相关测试、部署与文档，不带入其他主线遗留改动。

## 《我不是股神》Windows 第三轮集成（2026-11-14，待补两项旧测试与 typical 核查）

- 已把 `game/windows-dev` 至 `fd832b8` 的 S1/S2/S3、真实快照五年驱动、显式连播和两位小数改动集成到 master 工作树；`game.html` 仅 `.kv-grid` 一处冲突，保留 Windows 完整双列网格定义。
- 同步五个 `scripts/win/game_*`/预览脚本、`game/data.py`、`session.py`、`web.py`、新 gameplay/windows 测试；保留 WSL 新版 `validation.py`，未回退审计契约。
- 验证：游戏套件 **54 passed / 3 failed**；模板与静默失败守卫 **47 passed / 13 skipped**；`git diff --check` 通过。失败为两项旧 T4 断言和 typical_price 691 mismatches，详见 10 号自审，不能宣称全绿。
- 按用户边界：**未部署 ECS、未 commit/push**。下一步分离处理旧契约测试更新与 typical 真实数据差异。
- 2026-11-14 已通过 lanbus 派给 `imnotstockgod` 修复，任务 `ea982ae0e7d0`（parent `e341fcdfce98`）：要求逐 canonical/index 定位 typical 根因、更新两项旧 T4 契约、复跑完整游戏及模板守卫；禁止删断言/放宽容差掩盖问题，禁止 ECS/push。
- 最新核查：修复已写 Windows 工作区，静态根因为 EMA 跨 basis 缓存污染；但任务因权限门 **failed / exit 126**，pytest/commit 未执行。用户人工测试期间冻结推进，WSL 暂不同步、不复跑。

## /api/results 列表 OOM 治本（2026-11-13，已部署待验收）

- 用户以管理员 `17157845743` 点「回测记录」报「加载失败」→ 根因是列表接口整列读 chart_data（该账号 130 条 / 135 MB）打爆 1GiB cgroup。第一轮改只取 `chart_data->'metrics'`（103 passed，内存 145MiB → 约 122MiB）。
- 第二轮（20:44，用户否决治标：读自己的记录不该弄崩服务器）：改**真 SQL 分页**，`ORDER BY / LIMIT / OFFSET / COUNT` 全下推 Postgres，单请求内存只与 `page_size` 成正比、与用户名下记录总数无关；`api_strategy_detail` 同步改子路径（保留 `LIMIT 100`）。**105 passed**；生产 psql 实测单请求 **30 kB vs 旧 135 MB**、COUNT=130、翻页 overlap=0；已部署 ECS（md5 `86e9ab488751d8a7d2a82406c561fddc`、5429 行、备份 `app.py.bak-2026-11-13-2044`），重启后 active / MemoryCurrent≈139.7 MiB、首页 200、匿名 401、无新 OOM。
- 系统护栏（22:47，用户批准 F-26/F-28）：drop-in 已设 MemoryHigh=650M / MemoryMax=800M；docker/containerd/tuned/multipathd 已停用且开机禁用，fail2ban 保留。整机 used 770→658MB、available 842→954MB，公网页面正常、无新 OOM；F-25 swap/升配暂缓。
- 残留：`sort=excess_return` 的 jsonb 排序在 DB 侧仍 ~800ms（未来落真实列 + 索引）；生产**登录态**接口未实测。
- 待办：请用户浏览器再点一次「回测记录」做登录态端到端复核；未 commit/push。
- 细节见 `05_PROGRESS.md` 2026-11-13 条目、`10_REVIEW_REPORT.md` 同日自审、`41_CF_RUN_ANOMALY_LOG_2026-11-09.md` A-13 与 F-26/F-27/F-28。

## 使用说明首列防折行（2026-11-04，已部署待验收）

- 七个说明表格首列统一 160px；51 项相关测试通过，公网双视口实测单行且零横溢。
- 备份 `/tmp/qre-help-firstcol-pre-20261104/`，qre-saas MainPID 961521；未 commit/push。上一轮修复 commit `14f8209`（未 push）。

## 紧凑列表、FRM 布局与 K 线残影（2026-11-04，已部署待验收）

- 三项修复已上线：个人中心列表自适应高度、FRM VaR/ES 参考卡并入主指标条（4+3）、缩放只更新买卖点而不全量重建 series。
- 相关 183+143 测试通过，TV 全套与专项 Chromium 探针全绿；生产备份 `/tmp/qre-ui-zoom-layout-pre-20261104/`，qre-saas MainPID 958545。
- 新改动未 commit/push；上一轮 UI 已 commit `cd4f68b`（未 push）。详见 05/10 同日条目。

## Windows UI 个人中心与详情一致性（2026-11-04，已部署待验收）

- 分支 `ui/profile-center` 26d0ea4、`ui/detail-consistency` 56c8658 已三方整合到工作树；主 Agent 补齐 VaR/ES 参考卡并保留轮询防闪修。
- 定向测试与 `tv_check_all.sh` 全绿；备份 `/tmp/qre-ui-profile-detail-pre-20261104/`，仅重启 qre-saas（MainPID 954143），CF worker/队列未动。
- 当前未 commit/push；用户验收后才进入 git finalization。详见 `05_PROGRESS.md` 与 `10_REVIEW_REPORT.md` 同日条目。

## 会员/手机号登录收口与 Authing 移除（2026-11-04，未部署/未 commit）

- 详情见 `36_CASDOOR_AUTH_PLAN_2026-11-04.md` §7.8–§7.9 与 `05_PROGRESS.md` 同日记录。
- 已完成：自建登录全面改为手机号 + 短信（删除邮箱通道），密码/验证码/找回/防爆破/membership 视图后端就绪；阿里云短信通道实测可发码（AK/SK 只在 `/etc/qre-saas.env`）。
- Authing 完全移除：删 `gui/saas/authing.py`、`tests/test_saas_authing.py`、`GET /saas/login/authing`、`POST /api/saas/auth/authing`、`POST /api/saas/auth/bind`、登录页 Authing 入口；`oidc_client` 去 authing 分支；`cloud_schema.sql` 改为 `DROP INDEX IF EXISTS idx_users_authing` + `ALTER TABLE users DROP COLUMN IF EXISTS authing_id`。Casdoor 成为唯一 OIDC 入口。
- 未做：ECS 部署与生产库列/环境变量清理、QQ 真实端到端、staging、老用户迁移；未部署、未重启 qre 服务、未 commit / push。

- 详情见 `36_CASDOOR_AUTH_PLAN_2026-11-04.md` §7.7 与 `05_PROGRESS.md` 同日记录。
- 已完成：`POST /api/saas/auth/reset`（邮箱验证码改密、删全部 session、不自动登录）、密码登录防爆破（新表 `login_attempts`，同 target 5 次失败锁 15 分钟，429，验证码路径不受影响）、`GET /api/saas/membership`（会员视图 + 三档权益）、`gui/saas/membership.py` 纯函数模块，watch/配额/used_today 三处统一调用。
- 测试：`test_saas_membership_auth.py` 19 passed；相关回归 **338 passed**（含 Casdoor/Authing/gui-saas/console）。未跑全量。
- 未做：密码注册/登录/找回 UI、ECS 部署与 DDL apply、短信/真实邮箱通道、老用户迁移、QQ 端到端；未 commit / push，未碰 `templates/`、`static/`、`worker/`、行情库。锁定按 target 不按 IP、`_get_policy` 60s 缓存为已知缺口。

## Casdoor 自建登录本地打通（2026-11-04，未部署/未 commit）

- 详情见 `36_CASDOOR_AUTH_PLAN_2026-11-04.md` §7 与 `05_PROGRESS.md` 同日记录。
- 已完成 §5 步骤 1–3：本地 Casdoor（容器/卷/`deploy/casdoor/app.conf`）、通用 OIDC 适配器 `gui/saas/oidc_client.py`、`/saas/login/casdoor` + callback 分流 + 登录页条件入口；新增 `auth_identities` 表映射 `(provider, sub)`。
- 测试：`test_saas_oidc_client.py` 8 passed、`test_saas_casdoor.py` 18 passed、Authing 回归 38 passed；真实 Casdoor E2E（`POST /api/login` 取 code → callback → `/api/saas/me`）通过。
- 未做：密码登录 UI、QQ 真实端到端、短信、staging、生产 PG 库、老用户迁移；未部署 ECS、未重启 qre 服务、未 commit。

## 缠论结构策略本地首版完成（2026-11-03，未部署/未 commit）

- 公网同步对账已完成：ECS `app.py/lab_result.py/cloud_schema.sql` 与本地一致，results 10 列及 CF-001~005 新合同齐全，快照在 `.tmp/public-qre-sync/`。
- 合同：`change_requests/CR-2026-11-03_chanlun_structure_backtest.md`；示例 `strategies/structural/chanlun_b1_b2_b3_daily.yaml`。
- DeepSeek agent-212 核心已完成并经主 Agent 复核修正 B2/B3/线段；统一 YAML、single/batch、CLI/research_run、结构止损/2R、checkpoint 接线完成，定向251 passed。
- 首版只做多、single/batch；shared 明确拒绝；MACD/ATR 从因子列读取。尚未做真实行情小样本；O(n*scan_bars) 暂不可全量。CF 后台串行继续，真实小样本等待安全窗口，未部署/重启/commit。

## CF-005/job232 全市场内存失败修复（2026-11-03，未部署/未重启/未 commit）

- 失败性质：`bo04a_darvas_box_breakout` 全市场全期，子进程 RSS 10189MB 超早停线 9830MB（12GB×80%），`error_class=engine_error`，非策略错误。现场 `/tmp/qre-worker-job232-iv32sqlg`、`/tmp/qre-worker-job232-gccnfedo`；artifacts 5201 个逐股目录 + 9 文件，六个全市场汇总产物与 `backtest_report.xlsx/html` 全缺。
- 根因：全市场汇总写出阶段把 22.1M 行逐股曲线一次性物化/拼接（io.py `write_batch_result`、analytics.py `_collect_window_return_rows`、full_market_report.py `build_full_market_equity_curve`），并且 openpyxl 普通模式逐 cell 写 ~5500 万 cell（`write_full_market_excel`），RSS 无界增长。
- 修复范围（仅三文件）：`src/quant_research_engine/portfolio/io.py`（`_LazyEquityCurves` 读时映射）、`analytics.py`（逐股 groupby 收集 window 行）、`full_market_report.py`（equity curve 两趟 250 只分块累加；ledger/round-trips 分块 flush；Excel write_only 流式）。统计口径、输出列/行序/文件名/目录结构不变；未提高内存上限、未改 `stock_daily`、未改 `streaming_batch.py` 分块。
- 验证：定向 9 个测试文件 **206 passed**；全量 `uv run pytest -q` **3595 passed, 33 skipped, 20 warnings in 203s**；`scripts/check-progress-docs.sh` 通过。400 股×480 日本地合成压测（非真实回测）Excel peak 869.4MB→223.6MB、equity curve 峰值随分块而非股票数增长、window 50.1MB→3.7MB。未跑真实 100 股两年样本、未跑全量回测。
- 恢复方式（供主 Agent）：部署上述三文件 → 重启 `qre-saas-worker.service` → 先跑 CF-005 100 股两年小样本，峰值须低于 9830MB 并留余量 → 再从 CF-005/job232 编号恢复。回滚：恢复部署前文件并重启 worker。**本次未部署、未重启、未 commit。**

## CF 当前恢复点（2026-11-02）

CF-001～004 已完成（227/228/230/231），CF-005/job232 因内存早停，尾段分块已修复。当前只跑 CF-005 修复后小样本 job233（owner=6），监视 `bash-o748mxrc`；worker 已通过 serial.conf 收敛 0 light + 1 heavy。通过后才恢复全量，重复 229 已 canceled。恢复必须使用 `.tmp/classic-catalog-fullscale/job_ids.json`。

## 项目瘦身（2026-11-02，未 commit）

缓存与文档整理由主 Agent 执行；CF 队列文件、运行时代码、测试数据和回测产物不动。短视频手册新位置为 `docs/auxiliary/video/`，文档入口为 `docs/agent/README.md`。

## 进行中：CF-001/job227 网关 HTML 瞬断修复（2026-11-03，step5review）

- 根因：页面 apiFetch 收到网关 HTML 错误页 → JS r.json() 抛 SyntaxError
  （Unexpected token '<'）→ WebBridge 命令级 extension_error → driver 零重试，
  一次瞬断杀死已跑 2.6h 的 CF。
- 已修：`driver.py` 新增 `_is_transient_command_error()` 瞬断特征分流；
  `Browser.evaluate` 重试扩展到命令层（与传输层同策略：5 次/0.5s 倍增退避）；
  `Browser.wait()` 加 sleep 注入，轮询可恢复；确定性命令错误与 4xx 不重试；
  幂等键不变。fullscale.py（主 Agent max_positions=0 改动）未触碰。
- 测试：classic_catalog 定向 28 passed（新增 10 例）。
- job227 只读核查：queued → running（progress 0，worker 已认领），无需干预。
- 主 Agent：max_positions=0 落库后重启 CF；未部署/未 commit。

## 已完成：默认不限持仓（2026-11-03，未 commit）

- 用户要求后续回测与网站默认 `max_positions=0`；已改 `new.html` 三处默认值、
  `classic_catalog/fullscale.py` 与 `driver.py` 后续提交参数、视频手册 MD/CSV。
- 既有 job 不改不重跑；当前 CF-001 仍是原参数 10，但 batch 模式逐股独立，代码路径不消费
  max_positions，因此 118 个冒烟与 CF-001 均无实际交易截断。
- 定向 22 passed + new.html inline JS `node --check` 通过；ECS 已部署 new.html，
  MainPID 621570，生产 value=0 验证通过。

## 进行中：CF-001 启动失败修复（2026-11-03，step5review）

- 根因：WebBridge `classic-catalog-smoke` 会话 tab 丢失（list_tabs 空）→ driver
  首调 evaluate 502；evaluate 无重试，瞬断即终止 CF。
- 已修：①会话重建（同 session 导航 /saas/new，专用测试账号登录就绪，未读用户
  凭证）；②`driver.py::Browser.evaluate` 有限重试（传输层+502/503/504，5 次
  上限，0.5s 倍增退避；命令级错误与 4xx 不重试）；幂等键不变，提交重试不重复
  建单（请求体逐字节一致，测试锁定）。
- 测试：classic_catalog 定向 18 passed（新增 10 例）；端到端只读复跑通过。
- 主 Agent 可直接启动 CF-001；未部署/未 commit。

## 进行中：P0-10 安全调度实施（2026-11-03，step5review）

- 依据 35 号容量模型落地：新模块 `worker/capacity.py`（峰值预算纯函数 + BudgetLedger
  在途记账 + RSS 早停判定）；daemon `_slot_loop` 认领前原子预留（未知全市场 heavy
  13.97GB/轻 1.5GB，worker 预算 15.5GB）→ 未知全市场 heavy 每 worker 最多 1 个、
  轻重可共存；slots 子进程默认 14→12GB（R-MEM-001）+ RSS 早停（80% 且持续上升才终止）。
- 测试：capacity 28 + slot budget 9 + slots 看门狗 6 + 定向回归 161 passed。
- 未部署/未重启 worker/未 commit；主 Agent 验收后部署并重启 worker 再启动 CF。
- 待裁决：已实测低换手族是否给 12GB 例外（当前按无例外，超限可读失败）。

## 进行中：经典策略冒烟 wizard 失败自动修复（2026-11-03，step5review）

- 根因：`new.html::refreshWizard()` 生成的向导 YAML 缺 holding 节，引擎
  `strategies/spec.py::_mapping` 硬约束报 `holding section is required`
  （14 个失败策略的统一错误）；params.max_holding_days 只覆盖运行期不补结构。
- 已修：refreshWizard 在 signal/evaluation 间插入 `holding: max_holding_days:
  <#p-holding 或 0>`（单一权威源；留空=不限 0）；applyName 注入天然幂等。
- 测试：`tests/test_saas_wizard_yaml_holding.py` 6 例（node vm 跑真实模板生成器，
  过 yaml_guard；单源默认值锁）+ factor_picker harness 补 `#p-holding`。
- 未部署/未 commit；主 Agent 验收后部署 ECS 并重跑 14 个失败策略 100 股两年小样本。
- 待裁决：lab.html（8081）同族潜在缺口是否同批修。

## 进行中：P0-9 结果回传可靠性剩余五项修复（2026-11-03，step5review 后台实施子代理）

- CR-2026-11-03 剩余五项全部实施完成：B 分片上传（≤100 文件/批，协议零变化）、
  §8.5 20MiB 截断显式标记（result_files 元数据 + results 新列）、§8.7 沙箱目录
  **completed 且云端完整副本确认才清理**（Required Fix 修正：上传失败/上传关闭/
  截断/failed/canceled 一律保留本地，可能是唯一完整副本）、§8.11 batch progress
  真实更新（逐股产物计数、单调；终态 100 由服务端 completed 事务落定——
  Required Fix 2，job 212 实测：daemon completed 后 heartbeat 会被拒曾停在 99）、
  §8.15 reaper 不重排已有 results 的 uploading job（直接 failed）。
- 测试：5 个新文件 50 例 + 既有 stub 契约补参；相关定向测试 118 passed（未跑全量，
  13 个重试回测在后台跑）；门禁结果见 `10_REVIEW_REPORT.md` 本节。
- 未 commit/push、未部署 ECS、未重启 worker；主 Agent 验收（重试结束后真实小样本 + 部署 + worker 重启）后提交。

## 进行中：Builder 通道 crosses_above/crosses_below 真实穿越语义修复（2026-11-03，step5review 实施子代理）

- 根因：`strategies/compiler.py::_compile_expression` 把 crosses_* 降级成当日 `>`/`<` 并只发 warning；引擎与 NL 通道早已支持 `.shift(1)` canonical。
- 已改：`gui/nl_semantics.py` 新增 `render_cross_expression()`（复用 `CROSS_CANONICAL`，常量操作数该侧不加 shift）；`strategies/compiler.py` 改发真实穿越表达式，普通比较路径不变。
- 测试：`tests/test_compiler.py` +7、`tests/test_nl_semantics.py` +4，RED→GREEN；全量测试与门禁结果见 `10_REVIEW_REPORT.md` 本节。
- 未 commit/push、未部署；主 Agent 验收（真实小样本 + ECS 部署）后统一提交。

## 进行中：P1-9 文案精简化收尾（2026-11-01，首段）

- 字号基线已同步；首段清理 symbols/new/job/strategy 5 处静态灰字，新增 `tests/test_saas_copy_declutter.py`。
- 剩余：动态状态/空态灰字与其余页面收尾；全量测试在跑，未 commit/push。

## 已完成：P0-8 结果端点 IDOR 普查 + 路由合同（2026-11-01）

- 结论：12 条 `job_id` GET 路由全部清点；结果 GET 走 `_require_completed_result`，`/api/jobs/<id>` 自查归属。
- 新增 `tests/test_saas_job_endpoint_audit.py` 冻结路由清单；access_hardening + 路由合同 69 passed。
- 未改权限代码、未 commit/push。详见 `10_REVIEW_REPORT.md` P0-8 节。

## 已完成：P0-7 回测详情隐私隔离回归（2026-11-01，只读）

- 结论：未复现 76 号私人回测被游客直开。生产匿名 job76 summary/symbols、job82 summary 均 401；`share_links=0`。
- 测试：access_hardening + gui_saas_pages 162 passed；result_contract/access/gui_saas 163 passed。
- 未改代码、未在生产创建分享链接、未 commit/push。详见 `10_REVIEW_REPORT.md` P0-7 节。

## 已完成：P0-6 统计口径全局生效复核（2026-11-01，只读）

- 结论：新口径全局生效；旧结果系统内未验证隔离。两个 worker 结果回传路径均注入 `result_contract`；batch 总收益=`Σfinal/Σinitial−1`。
- 生产只读实证：`results` 7 行中仅 job 82 带新合同；`showcase` 0 行。测试 163 + 91 passed。
- 未改代码、未跑回测、未 commit/push。详见 `10_REVIEW_REPORT.md` P0-6 节。

## Task ID

QRE-SAAS-SHOWCASE-REPOPULATE（P0-5 第一阶段：经典策略定义 + 小样本验证）

## Current Status

进行中（2026-11-01）。策略 YAML 与测试已落地，小样本回测通过；未跑全量、未挂 showcase、未 commit/push。

## Task Note

- 已新增 `strategies/classic/` 三个策略：EMA5/200 金叉死叉、MACD(12,26,9) 金叉死叉、MACD 反向择时；统一 T+1 开盘成交、持仓天数 0=不限。
- 因子口径：EMA 用 typical_price 的 `ema_5/ema_200`；MACD 用 close 的 `macd_12_26_9/macds_12_26_9`。
- 测试：`tests/test_classic_strategies.py` 7 passed；小样本 5 只股票 × 2024-01-02~2026-10-21 三策略均跑通，结果见 `08_IMPLEMENTATION_BRIEF.md`。
- 阻塞项已解除：`scripts/showcase_roller.py` 不再硬编码已删除 job 58/66/74 的本地 run 映射，改由 ECS `/api/worker/showcase/jobs` 下发 `summary.run_id` 定位本地基线 run。
- Next Step：用户批准全量预算后，先 1 策略全市场近两年做效率基准，再决定 2010 起全期；干净 job 生成后挂 showcase 并回归后台增删与日更。

### 历史任务：QRE-UNIVERSE-NEEQ-LEGACY（P0-4，已发布）

## Task ID

QRE-UNIVERSE-NEEQ-LEGACY（P0-4：股票池规则落地）

## Current Status

代码/测试/真实库验证/文档已完成，待提交后重启 worker（未 commit/push）

## Task Note

- 目标：在 `stock_daily` 源数据只读纪律下，用宇宙侧规则防止北交所三板残留代码再次污染全期回测。
- 实现：`src/quant_research_engine/data/universe_rules.py`；自动解析宇宙按**实际加载起点**早于 `2021-11-15` 剔除 `920%.BJ`，加载区间整体在开市后保留；用户显式 `codes` 不过滤。
- 接线：`research_run` / `incremental` / `assembler` / `gui::engine`（两处）/ `apps/cli` batch / `game` 候选池。
- 测试：`tests/test_universe_rules.py` 13 例，含穷举与反向静态锁；相关 148 passed。
- 真实库验证：2010 起 5852→5498（剔除 354 只全为 920）；2022 起 5768→5768（剔除 0）。
- 文档：06/14/20/11 已同步；`scripts/check-progress-docs.sh` 通过。
- Next Step：全量测试通过后 commit/push，然后重启 `qre-saas-worker.service`；P0-4 不需要 ECS SaaS 部署。之后进入 P0-5 经典策略页重新填充（先小样本验证，再决定干净重跑范围）。

### 历史任务：QRE-DATA-CLEANUP-EXECUTION（2026-10-27，已 DONE）

#### 原 Task Note

- 新增 `mindata/2026/20261019`、`20261020`、`20261021` 三份 CSV 仅做只读检查：表头与 `COLMAP` 匹配，每份约 132MB / 135.4 万数据行；审计表和分钟表最新均为 2026-10-16，三日均为 pending。`minute-csv-ingest.timer` enabled/active，下次触发 2026-10-27 17:20 CST，将自动入库、校验行数并删除 CSV；本轮未手动触发。
- 用户明确批准后删除 `akshare_data`、`aguhuice_test`、`quant_hub`、`aguhuice_local`，以及已盘点的 `qre-outputs` 陈旧回测/实验产物。保留 `refresh/registry.json`、`state.json`、`delta/`、`saas_uploads`、`market_risk`、`video_packages` 和两个待验收 staging 库。
- 清理前留档在 `/home/van/quant-workspace/backups/local-cleanup-20261027/`：`aguhuice_local.dump` 为可恢复全量备份；`akshare_data.schema.sql` 仅表结构，`akshare_data.counts.txt` 记录 36,147,932 行与日期范围，**akshare 数据本体未备份，删除不可恢复**；`old-outputs-manifest.json` 记录文件清理清单。
- 验证：`qre-outputs` 27G → 536M，磁盘可用 386G → 418G；8080 dashboard 与 8092 游戏均 HTTP 200。8081 staging 配置仍引用已删除的 `aguhuice_local`，下次使用该 staging 前必须重建/换库。
- 用户暂停分钟数据清洗与压缩，本轮均未执行。M10.4 依赖已批准；既有 `.venv-ml` 已有 scikit-learn 1.9.0 / pandas 3.0.5 / numpy 2.5.1，无需重复安装。

### 历史盘点（2026-10-27 早些时候，只读；当时未删除任何文件/表/数据库）

### 盘点结果（2026-10-27，只读；未删除任何文件/表/数据库）

**A. `/home/van/mindata` 残留 CSV —— 已经是空的**
- 现状：**0 个文件，24 KB**（只剩 `mindata/` 与 `mindata/2026/` 两个空目录 inode）。文档记载的 324GB / 4313 个交易日 CSV 已全部不在。
- 谁删的（有据）：`quant_ts/logs/minute_import.log` 显示**只有 5 个 CSV 是被「先校验后删除」的流程删的**——2026-10-18 17:06:43–17:06:50，`mindata/2026/` 的 20261012–20261016 五个文件，每个都先 `rows_csv == rows_db` 校验通过才删。`import_minute_csv.py` 内**没有任何 unlink/remove/rmtree 代码**，因此 2009–2026-10-11 的 4308 个历史 CSV 是**无日志的脚本外删除**。
- 时间线证据：审计表最后一条写入 `2026-10-11 20:10:20`，`mindata/` 顶层目录 mtime `2026-10-11 23:19:18`——即删除发生在全部校验记录写完之后约 3 小时。顺序是对的，但**没有审计轨迹**。
- **「已入库」≠「可安全删除」的核查（本轮重点）**：审计表 4318 条（2009-01-05 → 2026-10-16），`rows_csv` 与 `rows_db` **全部相等**（0 条不一致）；审计日期与 `stock_minute_1m` 实际日期**双向差集均为 0**；另抽查 8 个日期（含磁盘打满那次失败的 2022-08-22/25/29）比对审计 `rows_db` 与当前实时行数，**8/8 MATCH**。结论：DB 内数据完整一致，**但源 CSV 已不可恢复**——今后若发现缺口，唯一补救是回原始数据商重新下载。
- 定时工作流：`minute-csv-ingest.timer` enabled/active，Mon–Fri 17:20（`Persistent=true`，User=van，oneshot），2026-10-18 至今每天「扫描到 CSV 0 个」。
- 清理建议：**无可删文件**。两个空目录建议保留（入库脚本扫描 `/home/van/mindata/**/*.csv`，删目录需同步改脚本）。

**B. `stock_minute_1m_audit` 与定时入库日志**
- 审计表：4318 行，PK `trade_date`，列为 `trade_date/file_path/rows_csv/rows_db/done_at`；`done_at` 分布 = 2026-10-11 4313 条 + 2026-10-18 5 条。
- 日志实际路径是 `quant_ts/logs/minute_import.log`（516 KB）——**文档 20 §3.6 写的 `minute_daily_ingest.log` 不存在，属文档错误，本轮已修**。
- 日志含 29 条 ❌/ERROR，全部是 2026-10-11 17:09–17:15 的**磁盘打满事故**（`No space left on device`，日期 20220822/23/24/25/29）。这 5 个日期当天稍后重试成功并入库（`done_at` 17:15–17:56），本轮已抽查验证行数一致。
- **日更依赖缺口**：`stock_minute_1m` 最新交易日 **2026-10-16**，而 `stock_daily` 最新 **2026-10-26**——分钟线已**落后日线 10 天**。原因：分钟线只入用户拷进 `mindata` 的 CSV，10-16 之后没有新文件。需要用户确认是「有意暂停分钟线」还是「忘了拷数据」。

**C. 日线 `stock_daily_qfq_legacy` —— 已经不存在（最高风险）**
- 全库（所有 schema）搜索 `%legacy%`/`%qfq%`：**0 条**。该表已被删除。
- 文档 20 §2.1 与 11 号文档均写明「旧表保留为 `public.stock_daily_qfq_legacy`（回滚用，方案A验收后删除）」——即 2026-10-12 前复权口径改原始价口径（方案A）的**回滚路径已经消失**。
- 本地**没有 `tushare_data` 的 dump**（`~/quant-workspace/backups/ecs-aguhuice/` 只有 ECS 上 aguhuice SaaS 库的 dump），因此**不可恢复**。
- 缓解事实：新口径（原始价 + `adj_factor` 列，读取层复权）自 2026-10-12 起生效，因子 10 表 + alpha191 已按新口径全历史重算并抽查通过，生产回测一直跑在新口径上。**但「回滚到 qfq」这个选项从此没有了**，需用户明确接受。

**D. 分钟线压缩缺口（新发现，140GB 可回收）**
- `stock_minute_1m` 共 922 chunk：**708 个已压缩 = 396 MB**，**214 个未压缩 = 140 GB**（压缩比约 350:1）。
- 其中 **213 个 chunk 的 `range_end` 早于 T-7 却仍未压缩，合计 140 GB**，覆盖 2022-09-01 → 2026-10-08（2022:18 个/11G、2023:52/33G、2024:52/34G、2025:51/35G、2026:40/27G）——**违反文档 20 §3.4「T-7 之前的 chunk 必须处于压缩态」**。
- `minute_compress.log` 结尾写「2026-10-11 17:55:09 压缩完毕 707 chunks」，但未压缩 chunk 的内部 ID（如 2022-09-01 对应 `_hyper_67_56121_chunk`）明显高于已压缩集合（`_hyper_67_45526` 等），说明这些 chunk 是在那次压缩**之后**才创建的，之后再没跑过压缩。
- 处置：重跑既有脚本 `quant_ts/compress_minute_chunks.sh`（幂等、已跑通过一次），预计回收 **~139 GB**。这是本轮发现的**最大且最低风险**的收益项。

**E. 测试库 / 遗留库**
| 库 | 大小 | 内容 | 判定 |
|---|---|---|---|
| `aguhuice_test` | 7.5 MB | **0 张表** | 可删候选（空壳） |
| `quant_hub` | 10 MB | **0 张 public 表** | 可删候选（空壳） |
| `aguhuice_local` | 8.9 MB | 3 users / 15 jobs（2026-09-27 → 10-05） | 可删候选（陈旧本地测试数据，需确认无配置引用） |
| `qre_factor_display` | 8.7 MB | 1 user / 1 completed job | 上一任务 staging，**待 QRE-FACTOR-DISPLAY-CONTRACT 验收后**可删 |
| `qre_readonly_share_browser` | 8.7 MB | 1 user / 3 completed jobs | 上一任务 staging，验收后可删 |
| `akshare_data` | **5.8 GB** | `stock_ticks` 36,147,932 行，2026-04-07 → 04-24，10 个分区 | **高风险待确认**：`AK_DB_URL` 只在 `quant_ts/config.py` 定义，全仓无任何消费者；数据是 4 月的 tick 实验 |
- 任务书提到的 `qre_saas` / `dbg` **两个库都不存在**（早已不在）。

**F. 文件系统遗留（`/home/van/qre-outputs`，27G，仓库 `outputs` 符号链接指向它）**
- `refresh/incremental` **17G**，最后写入 2026-08-02 → 陈旧产物；但同目录下 `registry.json`/`state.json`/`delta/` 是 **KB 级且被 `gui/refresh_registry.py` 引用的活配置**，**绝不能整目录删**。
- `gui-console/runs` **5.4G**，最后写入 2026-08-20 → 陈旧 run 产物（`worker/runner.py` 以此为 runs 根）。
- `backtests` 4.3G（2026-08-18）、`gui-run` 442M（2026-09-13）→ 陈旧。
- **活跃勿动**：`saas_uploads`（今天还有 job_38 写入）、`market_risk`（10-26）、`video_packages`（10-24）。
- 另有约 20 个 7 月的 `*_check` / `*_smoke` 小目录属旧实验产物。
- QRE 仓库 `.tmp` 874M：`ms-playwright` 681M + `browser-venv` 142M 是浏览器审计工具链（要留），其余约 60M 是各任务证据。
- 磁盘：1007G 总 / 570G 已用 / **386G 可用（60%）**——无告急，但压缩那 139G 仍是实打实的回收。

**待用户确认清单（不做任何实际操作）**
1. `stock_daily_qfq_legacy` 已消失：接受「永失 qfq 回滚能力」，还是要求从 tushare 重新拉一批 qfq 历史做应急档？
2. 分钟线 `compress_minute_chunks.sh` 是否现在重跑（回收 ~139GB，幂等，已有一次成功记录）？
3. 分钟线数据停在 2026-10-16、日线已到 2026-10-26：是继续暂停分钟线，还是恢复拷贝 CSV？
4. `akshare_data`（5.8GB、4 月 tick、无消费者）是否删除？
5. 空壳库 `aguhuice_test` / `quant_hub`、陈旧 `aguhuice_local` 是否删除？
6. `qre-outputs` 里 17G `refresh/incremental` + 5.4G `gui-console/runs` + 4.3G `backtests` 是否清理（保留 `refresh/registry.json`/`state.json`/`delta`）？
7. 两个上一任务 staging 库（`qre_factor_display` / `qre_readonly_share_browser`）是否等各自任务验收通过后再删？

**本轮未做**：未删除任何文件/表/数据库、未修改生产或 WSL 数据、未跑真实回测、未碰游戏；未 commit/push。

## Task ID

QRE-ECS-SSH-HARDENING（root SSH 与部署发布纪律加固）

## Current Status

已生效待人工验收，未 commit/push（2026-10-27；root 直连已禁，deploy+sudo 为唯一入口）

## Task Note

- 先验证 deploy 密钥登录与 sudo，再禁 root 直连；保留 9090 TCP 转发，仅密钥认证，防锁死。
- 独立 sshd drop-in，备份后 `sshd -t` 再 reload；验证 deploy 新连接、sudo、服务和隧道，root 按预期拒绝。
- 同步 deploy+sudo 部署纪律、备份与云控制台救援路径；不碰 WSL 数据库、worker、因子、UI 或游戏，不跑真实回测，不 commit/push。

### 实施结果（2026-10-27，已生效待人工验收，未 commit/push）

- **先审计后变更（顺序未倒置）**：改动 SSH 前已实际证明 ① deploy 密钥登录成功（uid=1000， authorized_keys 公钥指纹 `SHA256:ghZ0NGRMwpXkAk6CrAnmDILAxRYhJ3lhLCUntkLPooE` 与本机一致）；② `sudo -n` 非交互可用（`uid=0`）；③ 业务文件可读（`/srv/aguhuice/qre/configs/factor_registry.json`、`deploy/saas/metadata.json`）；④ 完整部署链干跑成功（写 `/tmp` → `sudo -n install` 到业务路径 → `sudo -n rm` 清理）；⑤ deploy 可建 SSH 隧道（9091 → ECS 8090，`/saas/new` 200、`/api/saas/factors` 902/902 带 zh）。全程未断开任何既有会话。
- **审计发现的真实缺口（已修，否则一禁 root 就锁死）**：`deploy` 虽在 `sudo` 组，但 `/etc/sudoers.d/deploy` 只放通 `/usr/bin/systemctl` 与 `/usr/bin/docker`，且 deploy 密码为锁定态（`passwd -S deploy` = `L`）——即**改动前 `sudo -n` 实际不可用**，禁 root 后会既不能装文件也不能做 PG 备份恢复/证书/防火墙等运维。已新增 `/etc/sudoers.d/90-qre-deploy`（`deploy ALL=(ALL:ALL) NOPASSWD: ALL`，0440 root:root，`visudo -c` 全绿）。同时修掉一个既有隐患：`/etc/sudoers.d/deploy` 权限是 0644（`visudo -c` 报 bad permissions），已改 0440。
- **sshd 变更**：新增独立 `/etc/ssh/sshd_config.d/99-qre-hardening.conf`（0644 root:root）——`PermitRootLogin no` / `PasswordAuthentication no` / `KbdInteractiveAuthentication no` / `PubkeyAuthentication yes` / `AllowTcpForwarding yes`（9090 管理台隧道依赖 TCP 转发，显式保留）。**必须说明的一处附带改动**：既有 `99-aguhuice-hardening.conf` 的 `PermitRootLogin prohibit-password` 改成了 `no`。原因是 sshd 对同一关键字**取先出现者**，而 `Include sshd_config.d/*.conf` 按字典序展开，`99-aguhuice-hardening.conf` 排在 `99-qre-hardening.conf` 之前——已实测证明：只留新文件时 `permitrootlogin no` 生效，两文件并存时生效值回退为 `without-password`。因此「仅新增一个 drop-in」在物理上无法覆盖 root 登录项，只能改那一行；该文件其余两行（`PasswordAuthentication no`/`PubkeyAuthentication yes`）原样未动。
- **生效值（`sshd -T` 复核）**：`permitrootlogin no`、`passwordauthentication no`、`kbdinteractiveauthentication no`、`pubkeyauthentication yes`、`permitemptypasswords no`、`allowtcpforwarding yes`。`sshd -t` 通过后 **`systemctl reload ssh`**（非 restart），既有会话与隧道未断。
- **验证（全部实跑）**：①既有 root 隧道（pid 115776）reload 后仍 200；②**root 新连接被拒**：`Permission denied (publickey)`；③deploy 新连接 + `sudo -n`（root）+ `qre-saas active` / `qre-worker inactive` / `nginx active` / `ssh active`；④deploy 新建隧道 9092 → `/saas/new` 200、`/saas/console` 200；⑤`fail2ban-client status sshd` 经 `sudo -n` 正常；⑥已把陈旧 root 隧道换成 `admin-tunnel.sh`（deploy@）起的 9090，现网**无任何 root 会话**。
- **脚本与纪律落地**：`deploy/saas/deploy-ecs.sh`（新，可执行）——deploy+sudo 唯一部署入口：拒绝绝对路径 → scp 到 `/tmp/qre-deploy-<STAMP>/` → 远程脚本 `sudo -n install -o deploy -g deploy -m 0644` 到业务路径（先 `cp -a` 留回滚副本）→ `sudo -n systemctl restart qre-saas`（仅此单位，worker 在家不动）→ 应用层 curl 校验；带 `--dry-run`。`admin-tunnel.sh`、`pull-ecs-backup.sh` 的 `HOST` 默认值由 `root@` 改 `deploy@`；`scripts/sync_saas_metadata.py` 用法注释改为指向 `deploy-ecs.sh` 并注明禁 root。
- **deploy-ecs.sh 真实端到端已跑通**（不是只 dry-run）：用与生产 SHA256 完全相同的 `deploy/saas/metadata.json`（`29045e24…`）实跑一次，四步全过（installed → active → MainPID 493988 → api/saas/factors 200 / /saas/new 200），跑完生产文件 SHA256 仍为 `29045e24…`（字节未变）。过程中修掉两个真 bug：scp 不自建远程嵌套目录（先按相对路径 `mkdir -p`）；内联 `bash -c` 字符串被二次转义搞坏（改为生成远程脚本文件再 `sudo -n bash` 执行，路径本地展开写死）。
- **测试**：无 `src/` 改动（仅脚本与文档），无测试引用这三个脚本；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2890 passed + 6 skipped**（与基线一致，零回归）。`bash -n` 三个脚本全过；dry-run 与「拒绝绝对路径」分支均验证。
- **备份与回滚**：本地 `/tmp/qre-ssh-hardening-pre-20261027/`（`etc/ssh/sshd_config`、`etc/ssh/sshd_config.d/99-aguhuice-hardening.conf`、`etc/sudoers.d/deploy` 原样副本）。回滚两步都不断业务：①`sudo rm /etc/ssh/sshd_config.d/99-qre-hardening.conf` 并把 `99-aguhuice-hardening.conf` 的 `PermitRootLogin` 改回 `prohibit-password` → `sudo systemctl reload ssh`；②`sudo rm /etc/sudoers.d/90-qre-deploy`。云控制台救援路径见 `16_ECS_DEPLOYMENT.md` §6。
- **未做**：未 commit/push、未跑真实回测、未碰 WSL 数据库/worker/因子/UI/游戏；worker 仍 inactive 在家，无 schema 变更。

## Task ID

QRE-FACTOR-ZH-COVERAGE（剩余 341 列中文显示名维护）

## Current Status

已部署待人工验收，未 commit/push（2026-10-27；341/341 全部按真实公式维护，0 列遗留 null）

## Task Note

- 维护 Alpha191 191、Alpha101 31、quality/growth `_rank` 与少量财务字段中文名；只能依据真实公式/官方定义/明确字段语义，无法确认保留 zh=null，禁止为覆盖率伪造翻译。
- 保持 canonical、display 图表合同、别名解析与 common/core 不变；生成 registry 与 metadata 并校验。
- 跑注册表/呈现/全量测试，核查自选因子中文展示与搜索；备份后直接部署 ECS 待验收，不 commit/push，不跑真实回测，不碰游戏。

### 实施结果（2026-10-27，已部署待人工验收，未 commit/push）

- **维护 341/341 列，未维护 0 列**：alpha191 191、alpha101 31、quality 87、growth 16、`_pit_financial_panel` 14、candle 1、value 1。中文名覆盖 **554 → 895/895（100%）**，`deploy/saas/metadata.json` 902/902 项全部带 zh。
- **命名依据（全部可溯源，无一条凭感觉翻译）**：alpha191 逐条对照 `indicators_tushare/alpha191/formulas.py` 的 191 个 docstring（GTJA191 标准编号口径，DolphinDB 实现口径与 errata 注释一并核对）；alpha101 逐条对照官方 486 文档表达式表（`docs/agent/change_requests/factor_specs_p4p5p7.md` §三）；quality/growth 逐条对照 `panel_factors/quality.py` 的 `compute_all()`、`panel_factors/growth.py` 的 results 段与 `factor_specs_p1p3.md` §四/§三表达式表；`_pit_financial_panel` 为 Tushare 标准字段语义（`panel_factors/pit_panel.py` 的 FAMILIES 口径：inc=利润表/bs=资产负债表/cf=现金流量表/fi=财务指标，流量列 `_ttm` 后缀）；`cdl_doji_10_0_1` 为 `factors/candle_factors.py` 的 ta.cdl_doji 十字星形态；`etp5_rank` 与既有 `etp5`「五年盈利价格比」同源。
- **口径说明（避免误读）**：quality/growth 的 `_rank` 列是同名计算项的截面排名，统一后缀「·排名」；`gpm_q` 官方描述与 `gpm_ttm` 相同、实现取同一 TTM 口径，故中文名标为「毛利率(TTM口径)」（列名保留 q）；`ar_ap_to_revenue` 为「预收预付净额/营业收入(TTM)」（新准则后 adv_receipts 大面积 NULL，实现用 contract_liab 兜底并减去预付款项）；`npm_tsh` 按官方语义为「归母净利润/平均总股本」（官方表达式写 Equity 均值疑笔误）；`cash_profit_ratio` 为「现金利润偏离比」（(经营现金流TTM−净利润TTM)/净利润TTM）。
- **实现方式（最小侵入）**：`scripts/gen_factor_registry.py` 新增三个模块级字典 `ALPHA191_ZH`(191)/`ALPHA101_ZH`(31)/`FINANCIAL_ZH`(119) 与 `_coverage_zh(table, column)`，在 `build_registry()` 的 `if manual.get("zh")` 之后以 `elif not entry["zh"]` 挂载——**只补空、不改名**，族规则/手工条目既有中文名、别名、common/core、display 全部原样。未走 FAMILY_RULES 正则，避免污染既有族逻辑；未给 `_rank` 列新增别名（别名解析不变）。
- **零漂移核验**：重新生成前后逐字段比对（`configs/factor_registry.json`）——除 zh 外 **0 处差异**（canonical/display/aliases/common/core/params/tables/families/extra_aliases 全等），341 条全部由 null 补为中文名，**无一条覆盖既有条目**；与生产旧版（554 zh）比对同样只有 341 处 zh 差异，证明 display 合同未回归。
- **测试**：注册表/呈现/相关 10 文件 **321 passed**；全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → **2890 passed + 6 skipped**（与基线一致，零回归）。两处测试随覆盖状态更新（仍是同一契约、非放宽）：`test_no_fabricated_zh` 由「应有 null 列」改为「不得空串/不得英文列名冒充 + 覆盖须 100%」；`test_build_factor_groups_zh_falls_back_to_none_for_unregistered` 改用未注册列 `alpha999_unregistered` 验回退，并补断言 `alpha001` 已带中文名。
- **真实浏览器核查（两次）**：①本地 staging 8099（临时库 `qre_factor_display`，未跑回测）；②**生产**（SSH 隧道 9090 → ECS 8090）。两次均：`/api/saas/factors` 902/902 带 zh 且无英文列名冒充；`/saas/new` 进入「自选因子交易」→ 打开因子选择弹窗 → 三栏逐级进「Alpha191 量价因子」，因子列 30 条全部中文名（首条「量能变动与日内收益相关性（反向）」，第 14 条「5日价格变动」）；中文搜索命中（「毛利率」13 条、「十字星」1 条、「五年盈利价格比」2 条、「产权比率年度变化」2 条）；英文列名搜索仍可用；无匹配走空态；全程零 JS error。证据 `.tmp/factor-zh-coverage/`（browser_audit.py、prod_browser_audit.py、factor-picker-cols.png、factor-picker-empty.png）。
- **ECS 部署（R-DEPLOY-001）**：核对生产两文件 SHA256 与上一轮基线一致（registry `6b5187ef…`/metadata `f1e7dbad…`）并拉回本地逐字段比对（仅 341 处 zh 差异）→ 备份 `/tmp/qre-factor-zh-pre-20261027/`（configs/factor_registry.json + deploy/saas/metadata.json）→ scp 两文件并改回 deploy 属主 → **仅重启 `qre-saas`（active，新 MainPID 491196）**，`qre-worker` 保持 inactive 未触碰 → 两文件生产 SHA256 与本地逐一相等（registry `020b0874…`/metadata `29045e24…`）。generator 为开发工具，不同步生产。
- **应用层验证**：`www.aguhuice.com` 本机与 ECS 均无 DNS，故在 ECS 上以 `curl -H "Host: www.aguhuice.com" http://127.0.0.1:8090/...` 端到端：`/api/saas/factors` 902/902 带 zh（`alpha001→量能变动与日内收益相关性（反向）`、`gpm_q→毛利率(TTM口径)`、`cdl_doji_10_0_1→CDLDOJI十字星形态`、`etp5_rank→五年盈利价格比·排名` 等抽查通过）；`/saas/new` 200(103937B)、`/saas/` 200(45033B)、`/saas/help` 200(31830B)、`/saas/login` 200(27552B)。TLS 与 nginx 配置未改动。
- **未做**：未 commit/push、未跑真实回测、未碰游戏与 8092；验收不通过可恢复 `/tmp/qre-factor-zh-pre-20261027/` 两文件并重启 `qre-saas`。建议提交信息 `feat(factors): 维护剩余 341 列中文显示名`。

## Task ID

QRE-FACTOR-DISPLAY-CONTRACT（因子别名与呈现属性统一协议）

## Current Status

已部署待人工验收，未 commit/push（2026-10-27；Step 5 实现，Kimi 复核与部署收尾）

## Task Note

- 每个 canonical 已固化 `display`：`chart_type/panel_id/role/series_type/axis/precision/color/price_basis/render_order`，由 `gen_factor_registry.py` 生成并校验；旧注册表无 display 才走启发式回退。
- EMA/BOLL/overlap 必须 overlay；MACD/PPO/PVO 同参数 DIF+DEA+HIST 同副图；RSI/风险/流动性/Alpha 独立副图；panel_id 含价格口径，避免同列不同口径串键。
- `factor-layout.js`、SaaS metadata 和 symbol/replay 均消费同一合同；NL resolve 与既有 replay/Night Mode 语义保留。
- 新 `tests/test_factor_display_contract.py` 19 例 + factor_registry 40 例，合计 59 passed；全量 **2890 passed + 6 skipped**。真实 Chromium 以生产目录驱动 replay：EMA 主图、MACD 同副图、夜间切换不破坏合同、375 无横溢，证据 `.tmp/factor-display-contract/`。
- Step 5 两次 2 小时超时后由 Kimi 完成验证部署。ECS 备份 `/tmp/qre-factor-display-pre-20261027/`，仅同步运行所需文件并重启 qre-saas；未跑真实回测、未 commit/push。建议提交 `feat(factors): 统一因子呈现属性与图表合同`。

- 因子 canonical 注册表除中文名/别名外，新增 overlay/pane、panel_id、role、series_type、axis、precision、color、price_basis、render_order，作为因子数据成员，禁止页面各猜指标。
- EMA/BOLL 必须 overlay；MACD/PPO/PVO 同副图；RSI/风险/流动性/Alpha 独立副图；panel_id 含价格口径防冲突。
- `gen_factor_registry.py` 生成并校验全量 display 属性；SaaS 静态/replay/NL 共用。`factor-layout.js` 只消费属性，旧数据才启发式回退。
- 保护 replay 与 Night Mode 改动，不碰游戏；完成 Node/全量/Chromium 后直接部署 ECS 待验收，不 commit/push，不跑真实回测。

## Task ID

QRE-SAAS-NIGHT-MODE（保留原色板，仅新增夜间模式）

## Current Status

已部署待人工验收，未 commit/push（2026-10-27；用户否决全部浅色候选，Kimi 复核）

## Task Note

- 三个浅色重装修候选全部否决，8093–8095 已关闭，候选与半成品缓存已删除；现有浅色色板保持不变。
- 仅新增夜间模式：不动字体/排版/间距/布局/组件/动效/文案/数据；红涨绿跌保留，遵守 `12_UI_STYLE_GUIDE.md` 全部长期标准。
- 首帧防闪烁、localStorage、系统偏好、meta theme-color、ECharts 随主题改色；375 不横溢。
- 保护 Step 5 replay 和 Kimi 游戏改动；完成测试后直接部署 ECS 待验收，不 commit/push，不跑真实回测。

### 实施结果（2026-10-27，已部署待人工验收，未 commit/push）

- **改动 7 个产品文件**：新增 `gui/static/night-mode.css`、`gui/static/night-mode.js`；`gui/static/replay.js` 加 `QRETheme.themeChart` 挂钩；`saas/templates/base.html`（meta theme-color + 主题按钮挂载 + css/js 引入）、`login_callback.html`（首帧内联防闪 + 深色 `:root` + 按钮 `tt-btn tt-float`）、`job.html`、`symbol.html`（图表主题化挂载点）。
- **机制**：三态（未选择跟随 `prefers-color-scheme`／显式 light／显式 dark），`localStorage('qre-theme')` 持久化；`<html data-theme>` + 首帧内联脚本防 FOUC；8 个夜间 token 覆盖 bg/card/line/text/muted/accent/accent-deep/accent-soft；ECharts 背景、坐标轴、文字、tooltip、系列色随主题改，保留红绿与数据、不重算不重排。
- **刻意保留**：`#guest-note` 深色告警色（`#B4761F` / `#3D3118`）在夜间保持原样，属告警语义而非主题色。
- **测试**：新 `tests/test_saas_night_mode.py` 24 例（token 集、无旧主紫残留、模板标记、主题函数、图表配色不改数据）；专项 24 passed；相关 6 文件 148 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2871 passed + 6 skipped**（与基线一致，零回归）。
- **浏览器审计**：`138 ok / 0 FAILURES`（exit 0），覆盖 12+ 页面 × 浅/夜 × 1280/1000/375、切换、reload 持久、系统偏好、无白底岛屿、正文与按钮焦点可读、375 不横溢；截图与证据 `.tmp/night-mode/`。
- **两项审计判据修正（工具修正，非产品放宽）**：①`<details>` 关闭时 `content-visibility:hidden` 使 `getBoundingClientRect` 非零并读到过期浅色值（login 4 项失败全在折叠区）→ 先展开再断言；②job `tagChart` 是 treemap 无笛卡尔轴 → 判据改为「含笛卡尔系序列才断言轴色」，浅色轴色取 ECharts 默认 `#6E7079`。
- **ECS 部署（R-DEPLOY-001）**：5 文件与生产基线逐一 `diff` 一致（差异仅夜间模式行，aggHead 等 Step 5 成果已在生产）→ 备份 `/tmp/qre-night-mode-pre-20261027/` → scp 7 文件 → **仅重启 `qre-saas`（MainPID 487122）**，`qre-worker` 保持 inactive 未触碰 → 7 文件 SHA256 与本地逐一相等。
- **应用层验证**：生产域名 `www.aghuice.com` 在本机与 ECS 均无 DNS，本地代理 7897 对该域名 `SSL_ERROR_SYSCALL`，故改用 ECS 上 `curl -H "Host: www.aghuice.com" http://127.0.0.1:8090/...` 做端到端应用层验证（TLS/nginx 未改）：`/saas/new` 200(103937B)、`/saas/` 200(45033B)、`/saas/help` 200(31830B)、`/saas/login` 200(27552B)、`/static/night-mode.css` 200(15250B)、`/static/night-mode.js` 200(8469B)、`/saas/console` 200(68285B)；各页 css/js/按钮/meta 标记计数齐全。
- **未做**：未 commit/push、未跑真实回测；验收不通过可恢复 `/tmp/qre-night-mode-pre-20261027/` 七文件并重启 `qre-saas`。建议提交信息 `feat(saas): 新增夜间模式（浅色不变）`。

## Task ID

QRE-SAAS-REPLAY-BOUNDARIES（P2：重播边界核验与补强）

## Current Status

已部署待人工验收，未 commit/push（2026-10-27）

## Task Note

- **核验结论**：展开/收起、seek 回退、重播重置、重复初始化、markPoints 无未来事件、symbol orders 优先 + 兜底、多因子 overlay/MACD 同面板/chip 三态/动态 grid·height/接管退出/末帧与静态一致——均已实现，补 7 例回归锁定（factor-layout 零改动）。
- **修复 1（聚合计数口径）**：`replay.js` `popEvents` 头部原按事件数计「只」（symbol 页 6 笔同日买单误显示「6 只」）。新增 `aggHead`：按 `ev.sym` 去重计「只」，事件数 > 标的数时披露「（M 笔）」，明细列全部事件；`evChipText` 统一 chip 文案（qty/price 缺省不拼装、不造值）。
- **修复 2（job 事件价量）**：`lab_result._trade_points` 在 round_trips.csv 有 quantity/entry_price/exit_price 列时补足到散点（缺列不加键；仅对新 run 生效、不回填）；job.html 事件带 sym + 价量；symbol.html 事件改 sym/symbol/qty/price 字段。旧产物降级为纯标的 chip。未新增大 payload 结构、未改 worker/引擎/schema。
- **测试**：TDD RED=5 failed → GREEN；新 `tests/test_saas_replay_boundaries.py` 7 passed（replay.js/factor-layout.js 真实文件 vm 加载 + 模板函数抽取 + _trade_points 三态）；相关 6 文件 188 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2863 passed + 6 skipped**（零回归）。
- **真实 Chromium**（临时库+8099 staging，未跑回测）：10/10 零 JS error 零横溢——job「当日入场 5 只（6 笔）」+展开 6 笔价量明细+收起+seek 回退+退出重建；symbol「当日入场 1 只（6 笔）」+EMA5/MACD 面板+末帧已实现 478.00 与静态强一致；375 两视图不破版。证据 `.tmp/replay-boundaries/`。
- **ECS**：四文件与 HEAD 基线一致 → 备份 `/tmp/qre-replay-boundaries-pre-20261026/` → scp 四文件 → 仅重启 qre-saas（worker 在家未动）；无 schema 变更。公网匿名 job58：进入/空仓快进/末帧/退出零 JS error，旧数据纯标的 chip 不造值；9090 隧道 200。
- **遗留**：价量补足仅对新 run 生效；≤5 笔同日同标的仍逐笔展示（chip 含量价可区分）；事件流无虚拟滚动（既有取舍）。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-replay-boundaries-pre-20261026/` 四文件重启 qre-saas。** 建议提交 `fix(saas): 修正重播同日聚合计数并补足事件价量`。

## Task ID

QRE-SAAS-NL-A1（自然语言输入前置校验与 DeepSeek 裁判评估）

## Current Status

DONE（2026-10-26 用户验收通过，DeepSeek 裁判已部署 ECS，本次 commit/push 发布）

## Direction Change

- 删除 Jev/TypeSafe 适配和配置，复用现有 `QRE_NL_LLM_*` 与 `call_llm`，不需要也不读取新密钥。
- DeepSeek 裁判只在缓存 miss 后运行，先占既有编译配额再裁判，通过后才编译；缓存命中零裁判，拒绝也占配额，防止免费刷 token。
- 真实 DeepSeek 评估只跑不超过 12 条分层样本，不跑全量样本或真实回测。

## Task Note

- **规则层**（`gui/saas/nl_input_guard.py` 纯函数，零 IO，位于 empty 检查后、prompt/缓存/配额/LLM 前）：reject（422 `nl_input_rejected`，**不可绕过**）= <6 字符 / 无中英文字符 / 纯数字 / 乱码率≥40% / 无交易语义且 <16 字符；review（422 `nl_input_review`，**可 force 绕过**）= 缺入场（missing=entry）/ 缺出场（missing=exit）/ 无交易语义长文本；pass=其余。词表覆盖中英文常见交易词与 MACD/EMA/RSI/均线/布林/网格等指标别名；经典「MACD 金叉买入，死叉卖出」「EMA 上穿 20 日均线时买入，下穿卖出」「网格交易每跌 2% 买一格」均 pass；50 条人工标注样本规则层 50/50。
- **DeepSeek 裁判**（第二道防线，非单点；用户明确不配置 Jev，改用现有 `QRE_NL_LLM_*`）：复用 `nl_compiler.call_llm` 注入独立裁判 system prompt，严格 JSON 三分类 strategy/not_strategy/unclear（无置信度、不伪造校准结论）；fenced/prose 容错解析，异常/超时/结构错误降级规则层。strategy 维持结论；not_strategy/unclear 升级 review（不硬拒）。**只在 cache miss + 配额计数后运行；缓存命中零裁判；裁判拒绝也占配额；管理员与会员同样经过裁判（admin 仅不限配额）；force 已确认不再裁判（两条路径一致）；DB 故障回退路径同样先限流、非 force 再裁判。** 不记录策略文本、不读取/打印密钥。
- **端点**：`force=true` 仅豁免 review——reject 仍按规则层硬拒；规则层不占配额、不写缓存、不调 LLM；裁判在 cache miss + 配额后运行，拒绝也占配额、不编译不写缓存；A2/A3 缓存命中与限流语义零回归。
- **前端**：new.html `#nl-review-modal`（缺失项+合法示例+返回修改/仍要编译）+ `doNlCompile(force)`；reject 在结果区展示原因与示例（无模态）；NL 入口 h3 隐私 tip-trigger。strategy.html 重编译 `sdRecompile(force)` + 行内确认区。零新增灰色小字。
- **测试**：TDD RED→GREEN；新 `tests/test_nl_input_guard.py` 48 passed；相关 6 文件 265 passed + 1 skipped；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2821 passed + 6 skipped**（基线 2773+6 零回归）；3 个既有测试文件的合成输入按新行为更新为经典合法描述。证据 `.tmp/nl-input-guard/`。
- **评估资产**：`configs/nl_input_guard_samples.json`（54 条中文人工标注）+ `scripts/nl_deepseek_eval.py`（规则层全集离线 54/54；DeepSeek 裁判只跑 ≤12 条分层小样本，真实调用记录混淆/延迟/失败）。**裁判真实小样本已在 ECS 运行**：deepseek-flash、0 失败、延迟 533–1590ms、not_strategy 4/4、strategy 3/4（1 unclear→review）。
- **真实 Chromium**（临时库+8099 staging+stub LLM，未跑回测）：5/5 零 JS error 零横溢——拒绝、review 确认后 force 编译成功、直接成功、strategy 页重新编译闭环、375 不破版（含模态态）。证据 `.tmp/nl-input-guard/`（browser-evidence.json + 5 截图）。
- **主 Agent 复核 3 项 Required Fixes 已解决并重新部署**（2026-10-26）：①领域语境门槛——新增 DOMAIN_WORDS/STRONG_TRADING_WORDS 与 `_has_domain_context`：有入出场词但无股票/价格/指标/交易语境至少 review 不得 pass（修「我想买房，之后卖房」「今天买菜后卖给邻居」在无 Jev 生产直接放行）；50 条合法样本零误杀，54 条样本（含 4 条对抗）规则层 54/54。②strategy.html 重编译区增加同源隐私 tip-trigger；new.html review 模态补 role=dialog/aria-modal/aria-labelledby。③`force` 只认 JSON 布尔 true（`data.get("force") is True`），字符串 "false"/"true" 不视为确认。TDD RED=8→GREEN，guard 测试 60 passed，相关 6 文件 230 passed + 1 skipped，全量 **2833 passed + 6 skipped**；Chromium 重跑 6/6（新增对抗样本用例；截图改几何稳定后拍摄）。备份 `/tmp/qre-nl-a1-review1-pre-20261026/` 后同步四文件仅重启 qre-saas；公网两条对抗文本 422 review、force 字符串 422、合法 MACD cache_hit=true 不回归。
- **ECS**：三文件与 HEAD 基线 SHA256 一致 → 备份 `/tmp/qre-nl-a1-pre-20261026/` → scp 四文件（app.py/nl_input_guard.py/new.html/strategy.html）→ 仅重启 qre-saas（worker 在家未动）；无 schema 变更。公网：reject/review/force/合法编译（cache_hit=true 与真实编译各一）全部符合合同，jobs 10→10，nl_compile_events 2→4；9090 隧道两页 200 且 A1 标记齐全；公网四页 200。
- **主 Agent 复核 2 个路径一致性 Required Fixes 已解决并重新部署**（2026-10-26）：①删除 admin 裁判豁免——管理员不限配额但与会员一样经过 DeepSeek 裁判（原 `not is_admin` 绕过是未经要求的新权限差异）；②DB 故障回退路径改为仅 `not force` 时裁判（原无条件裁判导致 force 用户在 DB 故障时又被拦回，与正常路径不一致）；规则硬拒仍在最前不可绕过。回归：`test_admin_also_refereed`、DB 故障 + force 跳过裁判/裁判拒绝拦截/乱码硬拒。TDD RED=2→GREEN；guard 67 passed；相关 6 文件 237 passed + 1 skipped；**全量 2840 passed + 6 skipped**；Chromium 7/7。ECS 备份 `/tmp/qre-nl-a1-deepseek-review1-pre-20261026/`（app.py）后同步仅重启 qre-saas；公网最小复核：MACD 缓存命中 200 零裁判零配额（配额 5→5）、乱码+force 仍 422、公网三页与 9090 隧道 200。
- **DeepSeek 方向变更落地**（2026-10-26，用户明确暂不配置 Jev）：删除 Jev/TypeSafe 客户端、环境变量、requests 依赖与 `scripts/nl_jev_eval.py`（无死代码）；裁判改复用 `QRE_NL_LLM_*` + `call_llm(system_prompt=…)`；编排改为「规则层 → 缓存快路径/锁内复检 → 配额 → 裁判 → 编译」，缓存命中零裁判、裁判拒绝占配额。测试 67 passed、相关 6 文件 237 passed + 1 skipped、**全量 2840 passed + 6 skipped**；Chromium 7/7（新增裁判 review 场景）；ECS 备份 `/tmp/qre-nl-a1-deepseek-pre-20261026/` 后同步四文件仅重启 qre-saas。公网：规则拒绝/review 不占配额；非策略描述 cache miss 时 DeepSeek 裁判拦截（422 review、配额 +1、缓存不写、events 不记）；合法 MACD cache hit 零裁判；新合法描述裁判+编译两阶段成功。计数证据：jobs 10→10、cache 3→4、events 5→7、guest 配额 3→5。
- **遗留**：裁判无置信度输出、不做阈值校准结论；裁判拦截量不计入运营事件表；规则层不做语义可达性判断。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-nl-a1-deepseek-pre-20261026/` 四文件并重启 qre-saas。** 建议提交 `feat(saas): 增加自然语言输入校验与 DeepSeek 裁判`。

## Task ID

QRE-SAAS-PUBLIC-BETA-OPS（P1：公测运营反馈闭环与关键浏览器自动化）

## Current Status

DONE（2026-10-26 用户验收通过，已部署 ECS，本次 commit/push 发布）

## Task Note

- **范围铁律**：不改回测引擎、worker 执行逻辑、结果数值、配额、NL A2/A3 的限额与缓存语义；不跑真实回测；不做压测/性能/硬件；不触游戏；桌面 1280 与 375 只验证不破版，不做移动端专项；未 commit/push。
- **Schema**（`deploy/saas/cloud_schema.sql`，生产已由 postgres 幂等 apply）：`nl_compile_events`（ok/cache_hit/error_class/scope/created_at；**不存策略文本、API key、原始 IP**；自功能上线起统计）+ feedback `category`（bug/experience/factor/other，缺省 other）与 `status`（open/doing/done/closed，缺省 open）；feedback_id_seq 授权 DO 块（修生产 500，见下）。
- **9090 管理台「公测运营」tab**（`GET /api/saas/console/ops`，admin 门禁不变；窗口 today/7d/30d/all，**today 按 Asia/Shanghai 自然日**）：NL 编译次数/成功率/缓存命中率/失败原因 Top5/统计起点（事件表口径，上线前显示「—」）；回测（kind='full'；smoke 内部试算与用户主动取消不计入）成功率/平均排队/平均执行/失败原因 Top5；游客到注册转化（游客独立会话=guest_key 去重、新增注册=users.created_at，**二者无关联，不计算转化率**——ratio=null + measurement=unlinked，未提交任务的访客不可见）；反馈按类型/状态计数。分母为 0 → null → 前端「—」，不编造历史。
- **NL 编译事件记录**（app.py 四个终态）：快路径命中、锁事务内命中（同连接 + ops_ready 门）、miss 编译后（error_class=compile_nl code）、DB 回退路径补记；超限 403/429 不计入；scope 由 is_admin 提前判定同源给出。
- **反馈分类闭环（最小可用，不建工单系统）**：提交 category allowlist（400）；本人列表透出 category/status；console 筛选 ?category=&status=；`POST /api/saas/console/feedback/<id>/status`（admin；非法 400/不存在 404）；既有用户隔离、每日 20 条上限、管理员鉴权全部保留；ops 表缺失时按旧形态降级不 500。
- **测试**：TDD 先 RED（17 errors，对 HEAD 基线）后 GREEN；新 `tests/test_saas_public_beta_ops.py` 17 passed；相关 5 文件 227 passed + 1 skipped；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2770 passed + 6 skipped**（基线 2753+6 零回归）。证据 `.tmp/public-beta-ops/`。
- **主 Agent 复核 2 项 Required Fixes 已解决并重新部署**（2026-10-26）：①转化比率误导——不再计算 new_users/guest_sessions 之比（可 >100%，生产实测 300.0%）；API 返回 ratio=null + measurement=unlinked，console 卡改「转化率 —」，保留两个真实计数，**未扩展用户追踪 schema**；②today 窗口改 Asia/Shanghai 自然日（`_now_shanghai()` + zoneinfo，原 UTC 零点漏当日凌晨 8 小时）。新回归 3 例（`test_conversion_ratio_never_computed`、`test_today_start_is_shanghai_midnight`、`test_today_window_includes_shanghai_early_morning`），TDD RED=4 failed → GREEN；ops 测试 20 passed；全量 **2772 passed + 6 skipped**（1 例已知 flake 复跑通过）；Chromium 重跑 9/9 零 JS error 零横溢，`console-ops-1280/375.png` 确认无伪转化率；备份 `/tmp/qre-public-beta-ops-review1-pre-20261026/` 后仅同步 ops_support.py + console.html 并重启 qre-saas（无 schema 变更）。
- **关键浏览器自动化资产**（可重复执行）：`deploy/saas/public-beta-audit/{seed.py,browser_audit.py,run_audit.sh}`，复用 `.tmp/browser-venv` Playwright + `.tmp/ms-playwright` Chromium（仅测试工具，未进生产依赖）；场景覆盖游客/登录、新建页、NL 编译 stub、任务等待/失败恢复、结果只读与权限、反馈分类、管理台运营指标；真实 Chromium 9/9、零 JS error、零横向溢出（1280 与 375）。
- **生产缺陷热修**：`feedback_id_seq` 缺 USAGE 导致登录用户提交反馈 HTTP 500（feedback 特性此前从未部署 ECS，首次上线暴露；同 share_links 序列坑）。已生产 GRANT USAGE, SELECT；schema 增加角色存在时幂等 DO 块。
- **ECS 发布**：四文件与 HEAD 基线 SHA256 一致 → 备份 `/tmp/qre-public-beta-ops-pre-20261026/` → postgres apply → scp 五文件 → 仅重启 qre-saas（worker 在家未动）。公网：临时 admin/member 会话完成 ops 鉴权三态、空口径、反馈闭环、游客真实 DeepSeek 编译两次 cache_hit false→true（A2A3 无回归）；编译后 ops all 窗口 nl.total=2/first_event_at=2026-10-26；临时数据全部清理（temp_users=0/feedback=0）；9090 隧道 console 200 含 ops 标记、ops API 无 token 401；/saas/、login、new、feedback、help 200，/saas/console 仍 404。证据 `.tmp/public-beta-ops/production-verification.txt`。
- **未解决/遗留**：NL 指标自功能上线起统计（2026-10-26 前无历史，不回填）；游客访客口径仅覆盖提交过任务的独立会话；转化只有总量比（无跨会话关联）；反馈状态无备注字段（最小闭环）；`nl_compile_events` 无自动清理（仅索引）。**未 commit/push，待用户人工验收；不通过恢复 `/tmp/qre-public-beta-ops-pre-20261026/` 四文件并重启 qre-saas。** 建议提交 `feat(saas): 新增公测运营指标与反馈分类闭环`。

## Task ID

TRADING-GAME-V1-CORE（《我不是股神》WSL 可玩 Demo 首切片）

## Current Status

WSL 可玩 Demo 已跑通，未部署 ECS、未 commit/push（2026-10-26）

## Task Note

- 完成纯交易状态机、随机股票/窗口、匿名逐日揭盲、前复权数据、现有因子、Web API 与可玩页面；真实 Chromium 完成开盘买入，费用与 T+1 正确。
- 开盘只显示 open，收盘才显示完整 K 线与当日指标；真实代码/日期/未来数据不离开服务端。
- 复用 `core.models`、`AShareMarketProfile`、现有因子和淡紫 UI，不复制费率或回测引擎；EMA 使用库内 ema_250（库内无 ema_200）。
- 游戏专项 22 passed，全量 2753 passed + 6 skipped；1280/375 无横溢、无 JS error，证据 `.tmp/trading-game/`。本地入口 `http://127.0.0.1:8092/game`。
- 后续：补齐异常订单/结果细节、持久化与公网中继；不提前做美术、分时、财报、杠杆、扰动或 Steam。

## Current Release

DONE（2026-10-26 用户验收通过，QRE-SAAS-NL-A2A3 含管理台同步，已 commit/push + ECS）：持久限频与版本化编译缓存已发布，9090 管理台总览新增「自然语言编译」卡（限额直接读执行常量 GUEST_NL_DAILY_LIMIT/MEMBER_NL_MINUTE_LIMIT，计数读 nl_rate_limits/nl_compile_cache 真实行，R-ADMIN-001 同源）。游客每日 10 次改 PostgreSQL 原子计数（原 403/code=guest_nl_limit 不变），会员新增 6 次/分钟防突发（超限 429/code=nl_rate_limited/reset_seconds，每日仍不限），admin 不限；同输入编译结果缓存命中不再调用 LLM 也不占配额。发布前复核全量 2753 passed + 6 skipped；公网两次纯编译第一次 cache_hit=false、第二次 true 且 YAML 一致，未创建回测；公网 overview nl 字段与常量/表计数一致。以下各任务保留实施与部署过程记录。

## Task ID

QRE-SAAS-NL-A2A3（持久限频与版本化编译缓存）

## Current Status

DONE（2026-10-26 用户验收通过，已 commit/push + ECS）

## Task Note

- **Schema（deploy/saas/cloud_schema.sql，两表均无序列）**：`nl_rate_limits`（scope/subject_hash/window_start/hits/updated_at，PK (scope, subject_hash, window_start)）与 `nl_compile_cache`（cache_key PK/description/result JSONB/model/prompt_hash/cache_version/created_at/last_hit_at/hit_count + last_hit_at 索引）；按 share_links 模式在 `aguhuice` 角色存在时幂等 GRANT 两表 CRUD，本地无角色跳过。生产已由 postgres apply，两表与授权均核实。
- **新模块 gui/saas/nl_compile_support.py**：`normalize_description`（NFKC+trim+空白折叠）、`build_cache_key`（规范化描述+model+规范化 base_url+完整 build_system_prompt 哈希+`NL_COMPILER_CACHE_VERSION="2026-10-26.1"`）、`consume_quota_on`（单条 INSERT … ON CONFLICT DO UPDATE … WHERE hits<limit RETURNING，原子不突破）、cache get/store/touch、`pg_advisory_xact_lock(hashtext(key))` 同 key 防重复 LLM（不同 key 不串行）、游客 subject 复用 `_guest_key(ip)`、会员 `sha256("nl:user:"+uid+salt)` 截断不落原始 IP。
- **app.py 编排（/api/saas/nl/compile）**：快路径查缓存→同 key 咨询锁+复检→配额（admin 直接放行；游客 guest_daily=10 超限 403/code=guest_nl_limit 原文案；会员 member_minute=6 超限 429/code=nl_rate_limited+scope+reset_seconds）→compile_nl→仅 ok=true 写缓存→响应补 cache_hit。不改 gui/nl_compiler.py 编译/纠错/YAML 校验；not_configured 仍 503 且不缓存；`_guest_nl_hit` 文件计数保留为 DB 故障回退（会员 DB 故障 503 不放开）。
- **管理台同步（R-ADMIN-001）**：`api_console_overview` 新增 `nl` 对象——guest_daily/member_minute 直接读当前执行常量（改动常量即时跟随，无第二套配置）、admin=不限、cache_version、rate_limit_rows/hits 与 cache_entries/hits 读两表真实行；console.html 总览在 Worker 资源卡前新增「自然语言编译」卡（metric 卡 + tip-trigger 解释，无灰色小字）。管理员鉴权不变（匿名 401/会员 403）。
- **验证**：新 `tests/test_saas_nl_compile_cache.py` 23 passed + 1 skipped（本地无 aguhuice 角色跳过 grants 断言）；console 测试 +5（常量一致/常量改动跟随/两表计数/鉴权/页面卡）；相关 4 文件 206 passed；全量 **2731 passed + 6 skipped**（基线 2703+5 零回归）。临时 PG+8099 staging 真实 HTTP 与 Node harness 通过；公网两次纯编译第一次 cache_hit=false、第二次 true 且 YAML 逐字节一致，jobs 表 10→10 未建回测；公网 overview nl 字段与常量/表计数一致。证据 `.tmp/nl-a2a3/`、`.tmp/nl-console/`。
- **遗留/注意**：编译缓存版本覆盖 prompt 与因子目录（完整 prompt 哈希），后处理变化须手动 bump；同会员同分钟的并发编译会按配额行锁自然串行（原子计数固有属性）；缓存表无自动清理（仅 last_hit_at 索引供未来统计）。

## Task ID

QRE-SAAS-SHARE-ABSOLUTE-URL（分享链接补全公网域名）

## Current Status

已部署待人工复验，未 commit/push（2026-10-26）

## Task Note

- **核查**：用户提供的链接实际在服务端和前端均有效（summary 200、readonly_kind=share、真实 Chromium 完整只读渲染），但创建响应只返回 `/saas/jobs/...` 相对路径，不能直接作为外部分享 URL。
- **修复**：`api_share_link_create` 改为 `SAAS_PUBLIC_BASE_URL`（缺省回退 `request.url_root`）+ 任务分享路径；生产配置固定 `SAAS_PUBLIC_BASE_URL=https://www.aguhuice.com`，避免反代协议/Host 漂移。既有相对链接无需撤销，仍可使用。
- **验证**：新增绝对 URL 回归，access_hardening 68 passed；全量 **2703 passed + 5 skipped**。生产真实创建返回完整 `https://www.aguhuice.com/saas/jobs/78?share=...`，公开页面 200，撤销 200；临时链接/session 清理，app.py 哈希一致。备份 `/tmp/qre-share-absolute-url-pre-20261026/`（含 app.py 与 0600 env 备份），未跑真实回测。

## Task ID

QRE-SAAS-SHARE-SEQUENCE-GRANT（分享创建 HTTP 500 权限热修）

## Current Status

已部署待人工复验，未 commit/push（2026-10-26）

## Task Note

- **根因**：生产 `share_links` 由 postgres 建表，应用角色 `aguhuice` 虽有表 CRUD 权限，但缺少 `share_links_id_seq` 的 USAGE，真实 POST `/api/saas/jobs/78/share-links` 因此连续 HTTP 500。此前直接 SQL 插入验证未覆盖应用角色序列权限。
- **修复**：生产执行 `GRANT USAGE, SELECT ON SEQUENCE share_links_id_seq TO aguhuice`；`cloud_schema.sql` 增加角色存在时幂等 GRANT（表 CRUD + 序列），避免下次部署复发。
- **附带 schema 完整性**：全量测试暴露新临时库 `showcase` 懒建表时序问题，将既有 `showcase`/`showcase_daily` 同构定义纳入权威 schema；生产仅 IF NOT EXISTS 跳过，不改业务行为。
- **验证**：新增授权回归后 access_hardening 67 passed、相关 88 passed，最终全量 **2702 passed + 5 skipped**。生产用临时 session 调真实创建/撤销 API 均 HTTP 200，临时链接/session 清理，share_links=0；schema SHA256 一致，showcase/showcase_daily 存在且序列 USAGE=true。备份 `/tmp/qre-share-sequence-grant-pre-20261026/`。未跑真实回测，未 commit/push。

## Task ID

QRE-SAAS-CLASSIC-ACTIONS-UI（经典策略按钮与结果操作卡精修）

## Current Status

已部署待人工验收，未 commit/push（2026-10-26；R-DEPLOY-001 直接部署 ECS，用户人工验收通过后才提交）

## Task Note

- **经典策略页（showcase.html）**：页头第二行 `.opt` 只读/更新/风险备注删除，信息移入 H1 旁 `tip-trigger`（`data-tip="只读展示 · 数据每日收盘后更新 · 过往表现不构成投资建议。"`），主描述保留；表格下 `#sc-hint` 元素与 JS 赋值删除（行进详情已有实际交互）；底部「如何复现这些策略？」灰字长文卡改为精简 CTA——标题「复现经典策略」+ 问号提示（自然语言/自选因子可复现）+ `btn btn-primary`「新建同款策略」（链接仍 `/saas/new`）。策略自身 subtitle 是内容，保留不动。
- **结果操作卡（job.html）**：`#box-actions` 与 `#box-share` 合并进外层 `chart-box hidden#result-actions-card`，标题「结果操作」+ 问号提示；两组改为内部 `result-action-group`，hidden 仍由各自初始化函数控制。`btn-save-lib`/`btn-signal-confirm` 升主按钮（移除 confirm 内联紫色），`btn-signal-open`/`btn-share` 为次按钮；`action-status`/`share-status` 改 `result-action-status` 正常可读状态文本。信号面板「T+1 参考/风险提示」灰字段落移入「扫描范围」标签旁问号提示；radio/select/ID/scope 值不变。新增空安全 `syncResultActionCard()`：任一组非 hidden 才显示外层，两组皆 hidden 则整体隐藏；`initResultActions()`/`initShareButton()` 每个显示/隐藏分支结束后调用；readonly 分支隐藏清单加入 `result-actions-card`。保存/信号/分享 API、状态回填、权限与事件绑定不变，不重复绑定（`actionsBound`/`shareBound` guard 保留）。
- **样式（lab-theme.css）**：仅追加局部规则 `.result-action-group`/`.result-action-buttons`/`.result-action-status`/`.result-action-scope`/`.showcase-cta`，按钮 min-height 44px、gap 10px、inline-flex 居中；≤768px CTA 纵排全宽、操作按钮自适应居中；无新色相、无灰色小字备注样式、不动全站 `.btn-sm`。
- **测试**（TDD 先 RED 后 GREEN，证据 `.tmp/classic-actions-ui/`）：RED=新文件 11 失败 + `test_saas_access_hardening.py` 2 失败（只读隐藏清单 marker 与 readonly harness）；GREEN=新 `tests/test_saas_classic_actions_ui.py` 12 例（静态断言：CTA/删除标记/原 ID 与契约/按钮层级/改动区域无 `.opt`/`syncResultActionCard` 分支调用/只读清单/CSS 局部规则；Node 可见性矩阵：保存+信号+分享、仅分享、游客、只读四形态 + 连续初始化与失败重试不重复绑定 + 空安全）；更新 3 处既有断言（access_hardening 只读清单字符串/known/循环 + share harness 的 sync 透传桩；`test_gui_saas_pages.py` 的 `if (jobData.readonly)` marker）。相关 10 文件 289 passed + access_hardening 66 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2701 passed + 5 skipped**（基线 2689+5，零回归）。
- **真实 Chromium**（`.tmp/browser-venv` + chromium，临时库 `qre_readonly_share_browser` + 8099 临时 staging，seed/worker 协议模拟 completed，未启动真实 worker、未跑真实回测）：9/9 通过、零 JS error、零横向溢出——showcase CTA（删除标记为零、主按钮 44px、两个问号 hover 完整说明）；登录结果页三操作按钮层级（44px×4）、信号面板三 scope radio 与 sector 二级行、confirm 端到端开启监控、分享模态打开/取消；375px 登录态 job/showcase 零横溢、按钮 44px；游客任务页与 showcase 只读（匿名）均整体隐藏结果操作卡。截图 7 张已复核，证据 `.tmp/classic-actions-ui/`（browser-evidence.json、red/green-evidence.txt、public-verification.txt）。
- **发布**：核对 ECS 三文件与本地 HEAD 基线 SHA256 一致后，备份 `/tmp/qre-classic-actions-pre-20261026/`，scp 同步 `showcase.html`、`job.html`、`lab-theme.css`，仅重启 qre-saas（worker 未动）。公网验证：showcase 200 含「新建同款策略」主按钮与两个提示、删除标记为零、全页仅剩 subtitle 一处 `.opt`；job58 200 含 `result-actions-card`/`syncResultActionCard`/新按钮类与只读隐藏清单；`/static/lab-theme.css` 200 且 SHA256 与本地一致（`ffcc286b…`）；`/saas/`、`/saas/help`、`/saas/login`、`/saas/new`、symbols 两页均 200。未跑真实回测。**未 commit/push，待用户人工验收**；不通过则恢复 `/tmp/qre-classic-actions-pre-20261026/` 并重启 qre-saas。建议提交信息（仅验收通过后使用）：`refactor(saas): 精修经典策略与结果操作按钮`。

## Archive: QRE-SAAS-UI-DECLUTTER-001（结果页口径展示与说明页导航精简）

## Current Status

DONE（2026-10-26 用户批准提交并部署；实现 `8accb66` 已 push + ECS，未跑真实回测）

## Task Note

- **三处口径标签隐藏**：job 结果页 `#box-contract` 及其徽标/版本说明删除；showcase 顶部与每行的验证徽标/合同版本删除；个人回测记录 `contractBadge` 删除。`result_contract` API、历史分类、showcase verified 公开门槛和内部分享权限不变。
- **重复说明入口删除**：job 的基准/费用/风险/归因及 symbol 的收益/费用/风险/数据截止处 `/saas/help#...` 链接全部移除；现有 `tip-trigger` 悬停说明保留，`renderContract` 仅继续驱动曲线口径提示。
- **使用说明改版**：桌面为 190px sticky 侧边栏目，七锚点不变，卡片 h2 增至 20px；≤760px 转为静态顶部双列导航。帮助页删除验证状态/新旧口径文案，改「收益口径与数据截止」。
- **验证**：TDD RED=9 项；相关 138 passed；全量 **2689 passed + 5 skipped**。真实 Chromium 6/6（job/symbol/showcase/profile/help 桌面 + help 375），零 JS error、零横向溢出，截图已复核，证据 `.tmp/ui-declutter/`。临时 staging 与临时库已清理。
- **发布**：实现 `8accb66` 已 push。ECS 备份 `/tmp/qre-ui-declutter-pre-20261026/` 后同步六个前端文件并仅重启 qre-saas；公网 job58/symbol58/showcase/profile/help 均 200，删除标记为零，help 侧栏与 20px 标题生效，六文件 SHA256 与 HEAD 一致。纯模板/CSS/测试改动，无 API/schema/引擎/worker/数值/权限改动，未跑真实回测。下一项回归主线：经典策略按钮与结果操作卡 UI 精修。

## Archive: QRE-SAAS-RESULT-UNDERSTANDING（P1 第二切片：结果理解、集中帮助与数据/费用口径）

## Current Status

DONE（2026-10-25 用户批准提交并部署；实现 `9fd3b3d` 已发布，未跑真实回测）

## Task Note

- **范围**：P1 结果理解切片。不改 schema/引擎/worker 执行逻辑/结果数值/配额/NL A2/A3；不跑真实回测；不做压测/性能/硬件。详细设计与实现见 `08_IMPLEMENTATION_BRIEF.md` 与 `09_CODING_HANDOFF.md`，自审见 `10_REVIEW_REPORT.md`。
- **新增公开帮助页**：`GET /saas/help` + `help.html`（七锚点，合同文案同源）；主导航「使用说明」。job/symbol 模块「说明 →」精准深链，主指标卡保持 6 张。
- **口径提示**：五类磨损卡、毛/净收益、费率、基准和重播指标复用 `LabUI.helpTips`；symbol 两条 API 路径注入 `data_until`，VaR/ES 统一损失正数呈现。
- **复核修正**：个股 worker 回传分支只显示 `other_cost`，不再把已包含其中的 transfer_fee 再加一次；本地 fallback 保持订单拆分口径，费用原值与总磨损不变。
- **验证**：全量 2653 passed + 5 skipped；真实 Chromium 10/10，零 JS error、零横溢；移动 375 导航单行，证据 `.tmp/result-understanding/`。
- **发布**：实现 `9fd3b3d` 已 push。ECS 备份 `/tmp/qre-result-understanding-pre-20261025/` 后同步 app.py、base.html、job.html、symbol.html、help.html、replay.js、lab-theme.css 并重启 qre-saas；公网 `/saas/help` 200、七锚点齐全、job 帮助链接生效、58 个股详情返回 data_until=2026-10-09、74 匿名 401，文件 SHA256 与仓库一致。生产证据 `.tmp/result-understanding-production/`。下一阶段：移动端与可访问性；压测与硬件继续暂停。

## Task ID

QRE-SAAS-READONLY-SHARE（P1：默认私有的可撤销只读分享）

## Current Status

DONE（2026-10-26 用户批准提交、推送与 ECS；实现 `08b4a27` 已发布，未跑真实回测）

## Task Note

- **范围铁律**：严格按批准计划实施；不改回测引擎/worker 执行逻辑/结果数值/配额/NL A2/A3；未跑真实回测；未做压测/性能/硬件；未做移动/App 专项（仅 375 验证不破版）。移动端/App 挂起决策（06 同日条目）保留不动。
- **Schema**：`deploy/saas/cloud_schema.sql` 新增 `share_links`（token_hash 唯一 64 位哈希 / job_id ON DELETE CASCADE / owner_id / expires_at / revoked_at / created_at + 两个索引），无明文/前缀/guest_key/last_used；应用层 `_ensure_share_links` information_schema + 进程 guard 懒自愈，CREATE 失败按「分享不可用」安全降级；生产已由 postgres 幂等 apply，表 owner=postgres。
- **令牌**：`secrets.token_urlsafe(32)`；库中只存完整 `sha256("share:"+token+SAAS_AUTH_SALT)`；明文只在创建响应出现一次；创建 URL `/saas/jobs/<job_id>?share=<token>`；校验只允许未撤销、未过期且 job 一致的记录。
- **API**：`POST /api/saas/jobs/<id>/share-links`（登录+本人+completed；游客 401、他人/不存在 404、未完成 409；有效期只接受 1/7/30/0 天，默认 7）；`GET /api/saas/share-links`（仅本人最近 50 条，不回 hash/token）；`POST /api/saas/share-links/<id>/revoke`（仅创建者，重复/他人/不存在统一 404，立即失效）。
- **公开只读通道**：`_require_completed_result` 识别有效 `?share=` 绑定单 job 放行（`readonly_kind="share"`），不依赖登录/游客会话；无效/过期/撤销/错 job 不降级（匿名 401、登录他人 404，错误体与不存在逐字节一致），也不得回退 showcase；范围仅现有结果 GET，不开放 jobs/results 列表、策略/worker/console；generate 对 share/showcase 都 403；写端点仍按原归属。
- **未验证与 showcase**：未验证结果允许 owner 主动分享且合同徽标「旧口径·未验证」原样保留；showcase verified 门不变；游客不能创建分享。
- **前端**：job.html 登录+completed+非只读显示「分享结果」（自定义模态选有效期、只读 input+复制、只显示一次、不写 localStorage）；分享视图 chip「只读分享」+「← 返回首页」，showcase 仍「经典策略展示 · 只读」+「← 返回经典策略」；取消/保存/信号/下载/游客引导全部隐藏；profile「我的分享」列表与撤销二次确认；symbols/symbol 页 token 随 API 与导航传播。
- **验证**：TDD 先 RED 后 GREEN；最终全量 **2688 passed + 5 skipped**；真实 Chromium 12/12 零 JS error、零横溢，证据 `.tmp/readonly-share/`。
- **生产发布**：实现 `08b4a27` 已 push。ECS 备份 `/tmp/qre-readonly-share-pre-20261026/`，postgres apply schema 后同步六个文件并仅重启 qre-saas。公网用 job74 验证有效分享 200/readonly_kind=share、撤销 401；用 job58 复核显式无效或撤销分享参数不得回退 showcase（401），无参数 showcase 仍 200。临时链接已删除，share_links=0，未跑真实回测。下一项：经典策略按钮与结果操作卡 UI 精修。

## Archive: QRE-SAAS-FIRST-SUCCESS-UX-001（P1 首切片：等待状态、离线提示与失败恢复）

## Current Status

DONE（2026-10-25 用户批准 commit + push + ECS；实现 `a84a9a3` 已发布，未跑真实回测）

## Task Note

- **范围**：P1 首次成功路径首切片。不改 schema/引擎/worker 执行逻辑/结果数值/配额/NL A2/A3；不跑真实回测；不做压测/性能/硬件。详细设计与实现见 `08_IMPLEMENTATION_BRIEF.md` 与 `09_CODING_HANDOFF.md`（同名前新节），自审见 `10_REVIEW_REPORT.md`。
- **后端**：`app.py` 新增 `_queue_position`/`_worker_online`/`_job_runtime_fields` 单一只读口径；GET job 补 `worker_online`；summary 409 增补 queue_position/worker_online/strategy_id/error_class/error_message/cancel_requested（failed 返回真实原因）；取消端点接入 P0-2 游客会话归属（同会话可取消、异会话/无 Cookie 401、登录他人 404、终态 409）。
- **前端**：new.html 等待态文案 + AbortError 续轮 + PollTimeoutError 独立超时 + createJob 15s 超时；job.html 队列/离线/取消（自定义模态二次确认）/failed 恢复（登录用户 `/saas/new?strategy=<id>`、游客返回新建页、showcase 只读零入口）；wait-mask aria-live=polite + `.wm-meta` 秒数行（纯视觉）。
- **验证**：主 Agent 复跑聚焦 115 passed；全量 2629 passed + 5 skipped；真实 Chromium 12/12（临时库 + 8099 staging，seed/协议模拟，零 JS error、零横溢、375 取消钮 44px），证据 `.tmp/first-success-ux/`。
- **发布**：实现 `a84a9a3` 已 push。ECS 备份 `/tmp/qre-first-success-ux-pre-20261025/` 后仅同步 app.py、new.html、job.html、wait-mask.js、lab-theme.css 并重启 qre-saas；公网五个文件 SHA256 与仓库一致，页面包含新运行态/取消/恢复标记，58 verified 200、74 匿名 401、Authing 302。生产证据 `.tmp/first-success-ux-production/`。下一阶段进入结果理解与集中帮助；压测与硬件继续暂停。

## Archive: QRE-SAAS-ACCESS-HARDENING-001（P0-2 测试账号、结果 IDOR 与游客归属）

## Task ID

QRE-SAAS-ACCESS-HARDENING-001（P0-2 测试账号、结果 IDOR 与游客归属）

## Current Status

DONE（2026-10-25 用户批准 commit + push + ECS；实现 `0799890` 已发布，未跑真实回测）

发布记录：全量复跑 2590 passed + 5 skipped。ECS 仅同步 app.py 与 cloud_schema.sql 注释并重启 qre-saas；公网双独立游客 Cookie 均为 43 位随机值且 Secure/HttpOnly/Lax，私有 74 匿名 401、verified 58 匿名 200、showcase 仅 58/66、Authing 302。备份 `/tmp/qre-access-hardening-pre-20261025-release/`，生产证据 `.tmp/access-hardening-production/`。

## Task Note

- **ECS 测试账号已移除**（brief 目标 1）：只读核查确认存在（活跃键、值非空、移除前 bypass 实测 200、users 表 1 行遗留）；备份 `/etc/qre-saas.env.bak-access-hardening-20261025-173458`（0600）后注释两键并 restart qre-saas（active）。正式登录验证：登录页 200、Authing 302→demo.authing.cn、callback 假 code 400、me 401、测试账号正确密码 401（bypass 失效）、worker token 401、游客越权 400、showcase 200。env 另增 `SAAS_GUEST_COOKIE_SECURE=1`（下次重启生效）。全程未输出凭证。
- **IDOR 矩阵**（目标 2）：`tests/test_saas_access_hardening.py` 31 例覆盖匿名 401 / 其他用户 404 / 本人 200 / 不存在（错误体与他人一致，不泄露存在性）/ showcase verified 公开只读 200 / 未验证白名单 401-404；写表面 delete 与 showcase generate 403 锁定。
- **游客归属 = 随机会话 Cookie**（目标 3）：`qre_guest_sid`（随机 43 位、HttpOnly、SameSite=Lax、30 天、Secure 可配），归属键 sha256("gsess:"+sid+salt)[:32] 同形同列无 schema 变更；`_guest_identity` 缺失才签发（绝不轮换）；接入 POST /api/jobs、GET /api/jobs/<id>、`_require_completed_result`（8 结果端点）、DELETE /api/results/<id>；游客 NL 限流仍按 IP。
- **历史迁移语义**（目标 4）：旧 IP 归属结果只在同一 IP 的**新会话首次创建任务**时一次性迁移（先迁移后计数，今日旧任务占当日配额）；只读不迁移；第二个同 IP 新会话见空档 401；迁移后旧 key 不归属也不可访问；新会话彼此隔离。
- **不变式**：默认私有、Authing、worker token、结果合同、showcase verified、409/404 语义不变；主动分享不做（P1）。
- **验证**：相关 329 passed；全量 2590 passed + 5 skipped；真实 Chromium 三上下文同 IP 双游客隔离 + 迁移可见 + 移动 375，证据 `.tmp/access-hardening/`。
- **剩余人工验收**：真人 Authing 登录由用户实机确认；users 表遗留测试账号行（无密码哈希）未删除，不影响密码登录关闭与本次权限加固结论。下一阶段按用户最新范围进入 P1 首次成功路径，不做压测或硬件推进。

## Archive: QRE-SAAS-RESULT-CONTRACT-001（P0-1B 结果合同版本、口径标签与旧结果隔离）

## Current Status

DONE（2026-10-25 用户接受未验证隔离规则并批准 commit + push + ECS 部署）

## Task Note

- **新结果带 `result_contract`**：版本 `2026-10-25.1`、`data_until`、两种收益口径
  （曲线=日收益累乘交集口径剔注入；总收益=初始资金加权 Σfinal/Σinitial−1）、
  验证状态。注入点在 worker 回传接收层（`api_result_meta` / `api_report_result_legacy`），
  worker 与引擎零改动。
- **历史不删不改**：`results.result_contract` 可空；历史行零 UPDATE，分类由
  `LEGACY_RESULT_CONTRACTS` 显式例外表决定——58/66 verified（2026-10-19 修正后人工复核）、
  74 unverified（price_basis 通过≠收益口径已验证）、其余历史默认未验证。
  分类函数不接受时间入参（签名被测试锁死），不存在按当前日期动态猜新旧。
- **公开展示**：`/api/saas/showcase` 与 showcase 公开只读通道只放行 verified；
  74 从公开可见消失，但 showcase 白名单行、job、产物全部保留，管理台
  `/api/saas/console/showcase` 仍可见并带未验证原因；属主本人照旧可见自己的 74。
- **权限语义不变**：默认私有、游客 guest_key 归属、X-User-Id dev 后门、
  `_require_completed_result` 的 401/404/409 分支均未改（未验证项对匿名/他人返回与
  未挂白名单相同的响应，不泄露存在性）。
- **页面**：`job.html` 合同徽标（已验证口径=绿 / 旧口径·未验证=红）+ data-tip 两种口径 +
  合同版本与数据截止；`showcase.html` 页头与每行已验证徽标；`_records_scripts.html`
  记录行合同标签。复用现有 badge/tip 组件，无新色相、无新 CSS。
- **验证**：TDD 先 RED 后 GREEN（21 例新文件 + 2 例 JS harness）；相关 180 passed + 1 skipped；
  全量 2559 passed + 5 skipped；真实 Chromium 桌面 1280 / 移动 375 各 3 页通过，
  零 JS error、零横向溢出。证据与详细报告 `.tmp/result-contract/`。
- **发布**：未 commit/push/部署。ECS 需 DBA apply `deploy/saas/cloud_schema.sql`
  的 `results.result_contract` 列；worker 不改不动。

---

# Task Handoff

## Task ID

QRE-SAAS-PARAMETER-TIPS-001（回测参数口径与单位提示）

## Current Status

DONE（2026-10-25 用户批准通过，允许本地 commit + ECS 部署，不 push）

## Task Note

- 新增版本化注册表 `configs/factor_registry.json`（895 个因子字段条目 + market_fields +
  tables + families + extra_aliases）与只读加载层
  `src/quant_research_engine/gui/factor_registry.py`（`normalize_alias` /
  `FactorRegistry.resolve` / `validate_registry` / `coverage_report`）。生成器
  `scripts/gen_factor_registry.py` 采用「规则生成 + 特殊人工维护」：FAMILY_RULES 按列名
  规律生成中文名/参数/别名，MANUAL_ENTRIES 人工补全财务与中文习惯名；未维护条目的 `zh`
  为 null（**不伪造中文名**），展示回退 canonical 并进入覆盖报告。
- canonical `schema.table.column`、YAML、回测、隐藏 select、条件快照、策略还原全部零改动。
  `/api/saas/factors` 只增字段（`zh`/`canonical`/`price_basis`/`aliases`），旧数据缺字段时
  前端回退既有 label。
- 消歧规则：完整 canonical 精确命中 → 归一化别名唯一命中 → family+params 结构化匹配 →
  同名多价格口径默认 close 并 notice（显式 typical_price/average_price 可选）→ 其他歧义
  返回 candidates 不猜。MACD 三输出（DIF=macd / DEA·信号线=macds / 柱=macdh）不混淆。
- 弹窗（`new.html`）按钮/三栏/搜索结果中文名为主 + 价格口径可见 + canonical 悬停对照；
  搜索匹配中文名、canonical、列名、全部别名与大类/子类。LLM Prompt 只保留 canonical
  目录与 25 条核心示例，**不注入全量别名**。
- 文件：`configs/factor_registry.json`（新增）、`gui/factor_registry.py`（新增）、
  `scripts/gen_factor_registry.py`（新增）、`gui/factor_wizard.py`、
  `gui/factor_catalog_llm.py`、`gui/factor_correction.py`、`gui/saas/templates/new.html`、
  `scripts/sync_saas_metadata.py`、`scripts/gen_factor_catalog_llm.py`、
  `deploy/saas/metadata.json`（重新导出）；测试 `tests/test_factor_registry.py`（新增 40 项）、
  `tests/test_gui_factor_wizard.py`、`tests/test_saas_factor_picker.py`、
  `tests/test_gui_saas_pages.py`、`tests/test_gui_factor_correction.py`、
  `tests/test_nl_factor_pipeline.py`。
- 验证：注册表 40 passed；向导 38；弹窗 13；saas pages 74；纠错+NL+编译器+注册表 95 passed；
  全量 `pytest tests/ --ignore=tests/data_test` → **2533 passed, 5 skipped**。
  `gen_factor_catalog_llm.py` / `sync_saas_metadata.py` 均报告「注册表校验通过」。
  真实 Chromium 8091 桌面 1280×900 与移动 375×812 各 13 项通过（中文按钮/三栏/搜索、
  中文别名、英文别名、canonical 搜索、同名 close/典型价可区分、未注册回退、YAML 一致、
  固定值、Esc、零 JS error、零横向溢出）；证据 `.tmp/factor-registry/`。
- 覆盖统计：554/895 列有中文名（61.9%）；341 列未维护（Alpha191 191 + Alpha101 31 +
  质量/成长 `_rank` 族 + 少量财务报告期字段），展示回退 canonical。
- 边界：未运行真实全量回测；未调用真实 LLM（stub http_post + 内存 column_lookup）；
  未 commit、未 push、未部署 ECS。

---

---

## Task ID

QRE-SAAS-FACTOR-PICKER-MODAL（自选因子三栏弹窗选择器）

## Current Status

DONE（2026-10-25 用户认可完成度并批准 commit + push）

## Task Note

- 交互：每个因子位置由三个堆叠下拉改为「当前因子选择按钮 + 三栏弹窗 + 搜索」。按钮显示
  「大类 / 子类 / 因子」，未选时显示「选择因子」；点击父级只更新下级，点最终因子回填并关闭；
  搜索匹配 label/value/group/sub 并展示完整层级；支持关闭按钮、Esc、点遮罩、Tab 焦点锁，
  打开后焦点进搜索、关闭后焦点回原按钮。
- 数据契约：`.wz-left`/`.wz-rfield` select 降级为隐藏数据字段（`.factor-picker-field
  select{display:none}`），仍是唯一值来源；`readGroup()`、`snapshotWzArea()`、`usedFactors()`、
  YAML 预览、固定值切换、策略还原、price basis 归一全部零改动。弹窗复用 `FACTOR_OPTIONS`、
  `factorGroups()`、`factorSubs()` 与既有目录加载结果，不新增 API、不加依赖。
- 文件：`gui/saas/templates/new.html`（弹窗结构 + `openFactorPicker`/`closeFactorPicker`/
  `syncFactorPickerButton`/`fpRender`/`fpPick`/`fpList`）、`gui/static/lab-theme.css`
  （`.factor-select-btn` / `.fp-*` 族 + 768px 移动端降级）、`tests/test_saas_factor_picker.py`
  （新增 10 项）、`tests/test_gui_saas_pages.py`（新增 `TestFactorPickerModal` 2 项）。
- 验证：目标测试 10 passed；与 saas pages 合计 83 passed；相关 SaaS 回归 242 passed；
  全量 2474 passed + 5 skipped。真实 Chromium 8091 桌面 1280 与移动 375 共 64/64 项通过
  （左右因子三级选择、搜索/清空/空态、连续三次开关、Esc/遮罩/关闭按钮、焦点返回、Tab 焦点锁、
  按钮与 YAML 一致、固定值、条件增删、AND/OR、无 JS error、无横向溢出）；
  截图与结果 `.tmp/factor-picker-modal/`。
- 部署：仅同步 `new.html` 与 `lab-theme.css` 两个生产文件并重启 `qre-saas`（未重启 worker，
  未部署测试/文档）。覆盖前备份 `/tmp/qre-factor-picker-pre-20261025-124220/{new.html,lab-theme.css}`；
  ECS 上两文件 SHA256 与本地一致（new.html `fd844541…`、lab-theme.css `1ff80af8…`），
  公网 `/saas/new` 200 且含全部弹窗标记，公网 CSS 与本地逐字节一致。
- ECS 既有未提交改动：11 个 SaaS 模板/静态文件与本地 HEAD 逐字节一致（上一任务
  help-copy 部署遗留，与本任务无关），无覆盖风险。
- 边界：未运行真实全量回测，未 commit、未 push；等用户实机验收。

---

---

## Archive: QRE-SAAS-JOB-STRATEGY-CARD（SaaS 回测详情页「策略信息」折叠卡）

## Current Status

DONE (implementation；**未 commit**——改动留工作区待批准；全量 2388 passed + 4 skipped 零回归)

## Task Note

- 数据链路：`gui/saas/app.py` `_load_job_for_user`/`_load_job_for_guest` SELECT 提取公共
  `_STRATEGY_COLS`（追加 s.entry_mode/nl_text/wizard_state/created_at）；`GET /api/results/<id>/summary`
  响应新增 `strategy` 对象（name/entry_mode/nl_text/wizard_state/yaml/created_at）。
  strategies 表列早已齐备（CR-2026-10-04），NL 原文 = nl_text 列，**无 schema 变更、无遗留缺口**。
- 模板：`gui/saas/templates/job.html` 结果区顶部新增 `#box-strategy`——`.sec-toggle`+`.sec-body`
  默认折叠；摘要行 = 策略名 + 入口类型（自然语言描述/快速向导/策略代码，存量回退+未知兜底）+
  创建时间（LabUI.fmtLocalTime）；展开按入口分态（NL 原文+YAML / 向导条件组可读描述+YAML /
  YAML 原文），YAML 走既有 `pre.compiled-yaml.pv` 深色块+行号+简高亮，零新色相/字体。
- 权限：会员本人/游客同 IP 既有语义不变，策略内容本就属任务所有者可见范畴，无新增泄露面。
- 测试：tests/test_gui_saas.py test_detail_endpoints 补断言 + 新增 test_detail_strategy_info_modes；
  目标 94 passed；全量 2388 passed + 4 skipped。
- 未做：8081 lab_result.html 未同步（任务书标注非必须）；ECS 部署仅需发代码重启（无 DB 迁移）。

---

## Archive: QRE-CUMRET-CHART（收益曲线口径修复：chart_data 新增 cumret 键 + job#58/#66 ECS jsonb 补丁）

## Current Status
---

## Archive: QRE-BATCH-IPO-INJECTION（batch 全市场净值曲线「新股初始资金注入计为收益」聚合 bug 修复）

## Current Status

DONE (implementation; **未 commit**——改动留工作区待批准；
tests/test_full_market_report.py +3（TestBatchEquityCurveIpoInjection），全量 2368 passed + 4 skipped 零回归)

## Task Note

- 根因：`build_full_market_equity_curve` batch 分支逐日直接求和各股 total_equity，
  2010 后 IPO 股票首日带完整 initial_cash（10 万）进入总和，被 daily_return/total_return
  计为收益。job#66：曲线 +220.3% vs 真实 Σfinal/Σinitial−1=−14.76%（与 profit_factor 0.90 勾稽）。
  此 bug 同时解释 job#58/#66 正反策略「双盈利」假象；修复前历史 batch 全量回测总收益率/收益日历均不可信。
- 修法：①batch 分支重写为交集口径 daily_return（昨日∩今日在市股票，注入视为外部现金流）
  + 向量化；②risk.summarize_equity_curve 优先用曲线自带 daily_return/cumulative_return 列
  （shared/个股曲线数值不变）；③strategy_total_return 改 `_aggregate_batch_total_return`
  （Σfinal/Σinitial−1，缺列回退曲线口径）；buy_hold_return 系 per-symbol 均值不受注入影响，不动；
  shared_cash 分支不动；前端直读 equity_curve.csv 无需改。
- 验证：新增 3 例回归（进入日收益不含注入、聚合口径手工复算一致、缺列回退）；全量测试零回归；
  job#66 真实产物离线复核（/tmp/verify_job66_injection_fix.py）：新口径 −14.756% 精确命中，
  修正后日收益 ±0.4% 量级（旧 ±25% 注入尖峰消失）。详见 05_PROGRESS 2026-10-19 条与 06 决策日志同日条。

---

## Archive: QRE-PARAM-PASSTHROUGH（SaaS 高级参数落库与引擎生效一致性修复）

## Current Status

DONE (implementation; **未 commit**——改动留工作区待批准；
tests/test_gui_engine.py +2 / tests/test_worker.py +2，全量 2365 passed + 4 skipped 零回归)

## Task Note

- 核查结论：费率类高级参数（佣金率/最低佣金/印花税/滑点）经 params.profile_overrides
  全链透传且与 ECS 实证一致（job 59-71 落库==worker run 记录；job 62 产物费用非零吻合手算）；
  历史「费用为 0」系 C5 params_json 事故（已修有回归）。
- 实证残留根因：max_holding_days 只落库不透传——worker/runner.py 未传、run_backtest 无形参，
  引擎只读 YAML holding 节；前端仅 YAML 缺键时注入。ECS job 65/66：落库 0（不限）但 YAML=60，
  引擎实跑 60 天。
- 修法：params 为权威来源——engine.py 新增 max_holding_days 形参 + `_override_holding_days`
  （None=不动 YAML，0=不限）；runner 透传（含 0）；8081 /api/run + run_detail.html 重跑链同步；
  saas new.html 留空落库 0 对齐「留空=不限」占位符。
- 验证：新增 4 测试全绿；ECS 库抽查 + 本地 worker run 记录比对完成（详见 05_PROGRESS）。

---

## Archive: QRE-P8-PANEL-DAILY（panel_factors 全体系日更接线：P0-P3/P4/P5/P7/通道B 接入 panel-factors-daily.timer + 8080 纳管）

## Current Status

DONE (implementation; **未 commit**——两仓库改动留工作区待批准；
indicators: tests/test_panel_factors_daily.py 等 24 passed；
QRE: test_gui_admin* 等 146 passed)

## Task Note

- indicators_tushare：新 `scripts/panel_factors_daily.py`（watermark 幂等增量编排，
  8 步串行子进程：pit_panel→value_size→quality→growth→liquidity→risk→alpha101→channel_b，
  pit 失败跳过其下游；--only/--start/--end/--force 修复模式）+ `scripts/verify_p8_incremental.py`
  （20 股抽样单日全市场复算 vs 存量全量值逐值比对 + 连跑两次幂等）+
  `tests/test_panel_factors_daily.py`（10 例 Fake DB）+
  `deploy/systemd/panel-factors-daily.{service,timer}`（已装 /etc，Mon..Fri 17:45，enable）。
- **P5 risk warmup 修复**：回归族 1320 有效样本对窗口原按市场交易日数供给 warmup，
  窗口期停牌 >20 日的 ~290 股被误产 NaN；改 `_pair_aware_warmup_start`
  （个股第 1326 行历史日期取 max），增量与全量逐值一致（2026-10-09 验证 PASS）。
  残留：历史各年 chunk 起点附近旧口径 NaN 未回填（可选全量重跑修复）。
- QRE 8080：`gui/admin.py` 新增 PANEL_FACTOR_TABLES（8 表入 managed，转「日更中」
  参与滞后判定与健康灯）+ TIMER_UNITS 增 panel-factors-daily.timer +
  EXPECTED_COLUMNS_SCRIPT 注入 panel 各模块权威列清单；`gui/daily_jobs.py`
  增「panel-factors」手动管线；`templates/admin.html` UNIT_TO_PIPELINE 增映射。
- 验证：第三轮全市场单日复算 8/8 PASS（2026-10-09，20 股）；幂等（值/行数不变）；
  日更二次运行全 SKIP(fresh) 退出 0；8080 API 确认 8 表 daily_pipeline=true、
  无 pending 徽标、timer installed。
- 首次追数耗时（10-13~10-16 四交易日）：pit 1.3 / value_size 3.9 / quality 1.5 /
  growth 1.2 / liquidity 0.5 / risk 0.9 / alpha101 1.1 / channel_b 1.0 min（合计 ~11.4min）。

---

## Archive: QRE-SYMBOL-PERF-ZERO-TRADE（symbol_performance 零交易股票漏报口径修复——failed_orders 并入 + has_trades 标识列）

## Current Status

DONE (implementation; **未 commit**——commit 待用户/主代理批准；
tests/test_full_market_report.py 66 passed 含 +3 新测试，全量套件零回归)

## Task Note

- 根因（主代理已确诊）：job#58 summary.csv 5531 行 vs symbol_performance.csv 5398 行；
  batch 分支过滤（有成交或有委托才入表，有意设计不动）与 shared_cash 分支
  （symbol 集合仅取 round_trips）口径不一致，零交易/仅失败委托股票漏出。
- 修法（src/quant_research_engine/portfolio/full_market_report.py）：
  ①shared_cash 分支 symbol 集合 = round_trips ∪ failed_orders，rt 空但 failed 非空也出表，
  失败专属行 trade_count=0 / net_profit=0.0 / failed_order_count=N；
  ②batch 分支过滤不动；failed_order_count 上游确认由 batch.py::_summary_row 产出（无需引擎改动），
  缺列兜底 0；
  ③新增 has_trades 布尔列（trade_count>0），同步 _SYMBOL_PERFORMANCE_COLUMNS 与
  COLUMN_LABELS（「有交易」），前端可区分有交易 vs 仅失败委托/未成交。
- 测试：tests/test_full_market_report.py +3（failed_only_symbol_included、
  failed_only_symbol_included_when_round_trips_empty、既有过滤测试补 has_trades/兜底断言）。
- 取舍：加列侵入小且语义直接，优于让前端用 trade_count==0 推断；manifest 校验不受影响。

---

## Archive: QRE-DEAD-PENDING-FIX（回测引擎「dead-pending」静默吞信号 bug 修复——缩量重试 + insufficient_cash 失败登记）

## Current Status

DONE (implementation; **未 commit**——commit 待用户/主代理批准；
模拟器+向量化目标套件 144 passed，新增回归 5 例，真库 000002.SZ 验证 151 笔往返)

## Task Note

- 根因：full_compound 买入 `int(cash // price)` 名义额+费用略超现金时被拒，但既不改写
  failed_order 也不重置 pending_buy_index → 该股后续入场信号全被静默吞掉
  （job#58 共 135 只零交易股票，含 000002/000016/000725）。
- 修法（single_symbol.py 与 single_symbol_vectorized.py 两路径同步）：
  ①`AShareMarketProfile.fit_buy_quantity_to_cash` 逐手缩量直到 名义+费用 ≤ 现金
  （费用走 calculate_cost 同口径，含 min_commission 5 元地板）；
  ②缩量 ≥1 手按缩量成交；仍不足 1 手或一手都买不起 → failed_orders 记
  reason=insufficient_cash 并重置 pending，后续信号可重试；fixed_cash 同语义。
- 资金充足路径未触，既有行为逐字节不变（vectorized↔simulator 相等性套件守护）。
- 真库验证：000002.SZ 2010 起 MACD 金叉单票回测 151 笔往返、首笔 2010-01-19
  买入 9800 股@10.10（9900 缩量 1 手），sim/vec 逐帧相等。
- **遗留（报表层，本次未改）**：full_market_report.py batch 分支 build_symbol_performance
  （:575 起）以 round_trips 为准，零交易股票（即便有 failed_orders）从
  symbol_performance 漏掉、与 summary.csv 口径不一致。
- 测试：tests/test_portfolio_single_symbol.py +2、tests/test_single_symbol_vectorized.py +3。

---

## Archive: QRE-SAAS-SMOKE-INCIDENT (CR-2026-10-11：job 54 smoke 全市场超时事故修复——四 bug)

## Current Status

DONE (implementation; **未 commit**——commit + ECS 部署 + 重启本机 qre-saas-worker 待用户批准；
`-k saas` 238 passed 零回归，saas/workbench/security/portfolio/compiler/worker/spec 套件全绿)

## Task Note

- 四 bug 修法与证据详见 change_requests/CR-2026-10-11_saas_smoke_incident.md：
  ①apply_precheck 空 codes 改为按 run_id seed 随机抽样（绝不放行全市场）+ worker 侧
  smoke 跳过 tag_analysis/symbol_details 全量后处理；
  ②max_holding_days 0/null=不限（yaml_guard 放宽 + spec 显式 0→0/缺省→1 + compiler
  0 值不再被 `or` 穿透 + 三个引擎 holding_period 守卫），顺带 risk.*_pct: 0=不启用
  （校验 [0,1)，spec _optional_pct 归一 None）；
  ③daemon 心跳连续失败 3 次（max_heartbeat_failures 可配）判定 lease 丢失，
  置 canceled 终止子进程、释放槽位、不回传；
  ④build_lab_symbol_detail 新增 stats=/round_trips_by_symbol= 参数，
  build_symbol_detail_files 一次解析逐股复用，两处 O(n²) 消除。
- 新测试 9 例（precheck 抽样/holding 0/risk 0/引擎 holding 0 三例/心跳两例/O(n²) 回归）。
- 真库小样本实测：空 codes+max_codes=1 → 抽 1 只可复现；NL MACD YAML（holding=20、
  risk 0 值）校验通过且 spec 归一正确。
- **部署注意**：无 DB 迁移；commit 后须重启本机 qre-saas-worker 加载新 runner/daemon。

---

## Archive: QRE-NL-FACTOR-PIPELINE (CR-2026-10-09：NL 编译因子名四层防线——MACD signal 编造 bug)

## Current Status

DONE (implementation; **未 commit**——用户明确本轮只本机实现+测试，commit 等批准；
`-k saas` 237 passed 零回归 + 新增 12 全绿；顺手修了一个日期过期 flake)

## Task Note

- 四层全部落地（细节见 change_requests/CR-2026-10-09_nl_factor_pipeline.md）：
  ①configs/factor_catalog_llm.txt 真实目录快照（559 列压缩 12 行，
  gen_factor_catalog_llm.py 可再生成）注入 build_system_prompt + 硬约束；
  ②configs/factor_aliases.json + auto_fix_column 第 0 层别名变体；
  ③compile_nl 修复回路（_fixup_prompt 回喂，最多 2 次，fix_attempts 透出）；
  ④format_unresolved_hint 补「申请新因子」指引（前端 missing_factors 弹层链路不变）。
- 测试 tests/test_nl_factor_pipeline.py +12 全绿；用户报告案例
  macd_signal_12_26_9→macds_12_26_9 有精确断言（test_auto_fix_macd_signal_to_macds）。
- 顺手修 flake：test_saas_signals 信号日期硬编码 2026-10-01/02 在 10-09 过期
  （recent_signals_7d 窗口）→ 改相对今天生成。
- **未 commit**：工作区含全部改动（git status 见汇报）；ECS 部署待 commit 批准后
  下一轮做（configs/ 快照入仓库即上 ECS，无需数据库迁移）。
- 注意：catalog 快照是本地因子库口径，因子库新增列后需重跑生成脚本再提交。
- **2026-10-10 生产实测 hotfix（ff0e39e 后追加）**：①@{} 压缩语法 LLM 误读
  （仍写 macd_signal_12_26_9）→ 目录改平铺全列名（559 列零歧义）；
  ②ECS 无行情库 → lookup=None 纠错/重试层失效 → gen 脚本加写
  factor_catalog_llm.json，_default_column_lookup 失败回退快照；
  ③缺因子入队 OSError 兜底（ECS outputs 权限）。测试同步更新。

---

## Archive: QRE-SHARED-COST-BREAKDOWN (shared 模式交易费用拆分补齐——交易磨损卡佣金/印花税 0 值 bug)

## Current Status

DONE (implementation; `-k saas` 237 passed 零回归、portfolio/shared/market/worker 482 passed；
真库实测数值证据齐；awaiting git finalization 后部署 + 本机 worker 重启)

## Task Note

- 根因链（用户定位，核实无误）：shared.py `_trade_row` 只写 cost 总费用 →
  full_market_report shared_cash 分支不读拆分列 → round_trips.csv 拆分列空 →
  `_fees_summary` 聚合 0 → 前端佣金/印花税 0、总磨损全进「过户费/其他」。
- 修法（引擎口径变更，06 已登记）：shared.py 四路径（普通买/卖、rebalance 买/卖）
  改用 `calculate_cost_breakdown`（total==calculate_cost 原口径不变）；lot 存
  `entry_cost_parts`，`_consume_lots` 按比例分摊（缺拆分 lot 退化归佣金，总额不变）；
  `_trade_row` 补 6 列（键名与 vectorized 完全一致）；full_market_report shared_cash
  分支补读拆分聚合（与 batch 同口径）。存量产物不回填（文档注明）。
- 测试：test_portfolio_shared.py 默认列集合断言补 6 列 + 新增拆分正确性
  （组件和==cost、买入无印花税、卖出印花税>0）；test_full_market_report.py 新增
  shared→round_trips 链路回归（三列非空、组件和≈total_cost）。
- 实测数值证据（真库 shared 2025-06~12 × 000001.SZ+600519.SH，7 笔）：
  每行 commission=10.0（最低 5 元双边）、stamp_tax 4.46~5.12、transfer_fee≈0.19；
  _fees_summary 聚合 佣金 70.00 / 印花税 32.88 / 过户费 1.31 / 总磨损 104.19
  （修复前佣金/印花税为 0、104.19 全进 other）。

---

## Archive: QRE-SAAS-RESULT-ACTIONS (CR-2026-10-05：结果页显式入库 + 交易信号入口；策略库语义纠偏)

## Current Status

DONE (implementation; `-k saas` 237 passed（235 + 2 新增）零回归；staging 三态 +
游客态双端实测通过；awaiting git finalization 后部署；ECS 需手工 apply in_library 列)

## Task Note

- 核心语义（用户原话）：没超额收益的策略不该进策略库。现状是 api_create_job 提交即
  upsert 且列表全量显示 → 改为提交建行不入库。
- 约束与方案：jobs.strategy_id NOT NULL REFERENCES strategies(id)——提交必须建行
  （FK + 记录页展示），故加 `in_library BOOL DEFAULT false` 旗标：提交 upsert 不动
  旗标；策略库列表只显示 in_library=true；详情/回填不受限（job 关联行可读）。
  存量行 backfill true（**DO 块只在列不存在时迁移一次**——幂等 apply 不得翻回
  后来的未保存行，cloud_schema.sql 与应用层 ensure 同口径）。
- 后端：POST /api/saas/strategies/<id>/save（幂等置库，401/404）；POST watch
  隐含置 in_library=true（用户决策：信号依赖策略持久化）；/api/results/<id>/summary
  补 strategy_id（结果页轮询走的是它，不是 /api/saas/jobs/<id>——探针抓出的接线点）。
- 前端 job.html 结果页末尾「下一步」卡：「保存到我的策略库」（已保存回填置灰
  ✓）+「提示交易信号」面板（三选一：本次测试范围/指定板块二级菜单（复用
  /api/saas/universes）/全范围股票 → POST watch 三 scope_type）；游客整卡隐藏
  （现有游客引导条承担注册引导）。
- 测试：test_gui_saas.py 提交入库测试重写（提交后列表空/详情可读/保存后入库幂等/
  FK 禁删不变）；test_saas_signals.py +2（watch 隐含入库、save 401/404）；
  直插 helper 补 in_library=true；模板断言 +4（操作卡三要素）。
- 验证（staging Playwright 全实跑）：未保存态→点保存→「已保存 ✓」disabled+
  链接提示；信号面板三 scope + 板块二级菜单（7 组/31 项）；开启 sector watch
  落库正确且隐含入库；游客 375 操作卡隐藏零横滚；桌面+移动截图
  .tmp/mobile-audit/{desktop-ra-saved,desktop-ra-panel,m375-ra-actions,m375-ra-guest}.png。

---

## Archive: QRE-SAAS-TIER-BETA-RELAX (内测期两层权限调整：游客 10 只/10 年/随机补齐，注册用户全放开)

## Current Status

DONE (implementation; `-k saas` 235 passed 零回归；staging bypass=0 实例游客全流程实测；
awaiting git finalization 后部署 + 生产库 tier_policies 手工 UPDATE)

## Task Note

- 用户拍板（2026-10-05）：游客 近 2 年→10 年（3657 含宽限）、单股→最多 10 只
  （自选不足随机补齐 / 随机股票 N≤10 直用）；每日 1 次、次日清空不变；板块/全市场
  仍 403。member/paid 三值全 0=不限（每日 3 次取消），资源约束全交 R2 槽位体系。
- 随机补齐位置与理由：**worker 侧**（runner.fill_guest_codes，云端打
  `params.codes_auto_fill=N` 标记）。理由：云端 ECS 无行情库（数据不出家门），
  股票清单只在本地；worker 执行前用 universe.all_a_codes 抽样补齐（自选在前、
  无重复、池不足时给足可得数）。runner 抽成独立纯函数便于单测。
- 改动：app.py（GUEST_MAX_CODES=10/GUEST_MAX_DAYS=3657、_TIER_POLICY_DEFAULTS
  member/paid 全 0、游客闸门重写——codes ≤10 放行+标记补齐、>10 403、random_n
  1~10、universe 403、超 10 年 403、文案更新、me 接口 limit≤0 显示「不限」、
  console users quota_limit 读 member 实时值）；runner.py（fill_guest_codes +
  接入）；cloud_schema.sql 种子值同步；前端文案（base guest-strip、new 弹层/
  校验/游客收口（random 对游客放开、上限 10）、profile/login/job/feedback/console）。
- ⚠️ 运维坑（staging 实测抓出）：tier_policies 种子 ON CONFLICT DO NOTHING
  **不随代码常量更新**——部署后必须手工 UPDATE 各库三行，否则旧值生效
  （8092 实测旧行 guest.max_codes=1 把新语义压回「1~1 只」）。19 号文档已登记。
- 测试：test_gui_saas.py 游客链路重写（1 只标补齐/3 只放行+补齐/11 只 403/
  10 年放行/超 10 年 403/缺区间 400/随机 10 放行/随机 11 403/板块 403/日配额不变）+
  member 配额两测试改「不限」新口径；test_gui_saas_console.py 种子值断言更新；
  test_worker.py +4（补齐保留自选/无重复/已满不动/池小于缺口）。
- 验证：staging 8092（SAAS_AUTH_BYPASS=0 游客态实例）Playwright 桌面+375——
  弹层/提示条文案、scope 仅 codes+random 可见、random max=10、提交 random-10
  被云端接受并跳结果页（job 39），零 JS 报错（截图 .tmp/mobile-audit/
  {desktop,m375}-guest-{modal,submit}.png）。

---

## Archive: QRE-SAAS-REPLAY-LAYOUT-FIX (重播速度档换行 bug 系统性调试：全局 select{width:100%} 根因)

## Current Status

DONE (root cause found & fixed; `-k saas` 235 passed 零回归；五档宽度探针全过；
awaiting git finalization 后部署)

## Task Note

- 现象：用户强刷后重播控制条速度档仍单独成行。我上一轮只断言了 DOM 顺序
  （[播放,单步,速度,…] 正确），未测**计算布局**。
- 根因（探针实证）：五档宽度（1920/1440/1280/1024/768/414/375）下 `.rp-sel` 的
  getBoundingClientRect().width 恒等于 `.rp-bar` 全宽（1030px 等）——`base.html:56`
  全局规则 `input,select,textarea{width:100%}` 使速度档 select 独占整行，与视口
  宽度无关，所以任何窗口都换行。（`.rp-date` 因 `.date-input{width:auto}` 旧规则
  幸存，速度档无此豁免。）
- 修复（对症下药 + 结构性加固）：
  ①`.rp-sel{width:auto;min-width:72px;height:36px}`（lab-theme 后加载且类选择器
  优先级高于元素选择器，同时补齐 §1 行内控件 36px 等高——修复前 select 31px）；
  ②控制条改为两个语义分组：`.rp-group-main`（播放/单步/速度，flex-wrap:nowrap
  恒同排）+ `.rp-group-aux`（起始日/快进/计数，允许折行）——不再依赖
  `.rp-bar{flex-wrap:wrap}` 的宽度运气。
  ③中途自查发现「起始日」label 重复渲染（旧直挂 appendChild 与新分组并存，
  截图复核抓出），已去重。
- 验证（同一探针前后对照）：修复前 1920~375 全宽度 `.rp-sel` 独占整行（width=
  bar 宽）；修复后五档宽度 group-main 三子元素中心 y 差 = 0px、`.rp-lbl` 计数 = 1、
  进度条在 chart 正下方、零横滚；symbol 页 1280 同步确认。
  截图 .tmp/mobile-audit/{desktop,m375}-layout-fixed.png。
- 经验：DOM 顺序断言 ≠ 布局断言；涉及换行/独占行的验证必须测
  getBoundingClientRect 计算几何。

---

## Archive: QRE-SAAS-WAIT-MASK + QRE-SAAS-REPLAY-LAYOUT (首页长等待模态遮罩 + 重播控制条布局调整)

## Current Status

DONE (implementation; `-k saas` 235 passed 零回归；staging 锁定/两段式双路径/失败路径/
布局断言全过（含临时 worker 真实执行闭环）；awaiting git finalization 后部署)

## Task Note

- 遮罩组件 `static/wait-mask.js`（全站经 base.html 引入，可复用）：
  `LabUI.waitMask.show/update/hide/isOpen`——半透明深色背板 + 居中淡紫卡片
  （spinner + 阶段文案 + 副文案 + 可选分流按钮）；显示期间禁 ESC、禁背板点击、
  页面交互物理全锁（.wm-lock 禁滚动 + 背板拦截）；z-index 95（高于 .modal-mask 80 /
  cal-pop 60，低于 toast 99——大范围耗时护栏弹层 80 会被压，startRun 在
  confirmBigUniverse 前先关遮罩、确认后再开，已处理层级冲突）；有分流按钮时
  spinner 自动停转（等待语义交还用户）。CSS .wm-* 落 lab-theme.css（focus-visible
  紫环、0.2s 过渡、prefers-reduced-motion spinner 动画关闭、768px 按钮堆叠 44px）。
- new.html 接入：①生成策略——点击即开「AI 正在编译策略…」（副文案 10-40 秒），
  #nl-compile 与 #btn-run-main 同步置灰，finally 关遮罩走现有结果/报错；②运行回测
  两段式——pipeRunning 后开「冒烟校验中…」；游客路径切「提交任务中…」直跳；
  全量提交成功后切「已提交，排队执行中」+ 副文案「任务在云端运行，关闭页面不影响
  结果」+ 两按钮：「后台运行，查看记录」→ /saas/profile、「继续等待」→ 遮罩转
  「任务执行中…」轮询完成后跳结果页（超时/失败同样跳任务页看状态）；失败一律
  abort() 关遮罩走现有 pipeFailAt 报错。
  **踩坑**：wait-mask 按钮包装函数 `b.keepMask || b.onClick()` 短路导致
  keepMask=true 时 onClick 永不执行（「继续等待」假死），改先执行再判定。
- 重播布局（replay.js 两端生效）：速度档与播放/单步并列同一控制排；进度条移出
  控制排，经 `.rp-slider-row` 插到图表容器正下方（接管模式下 insertAfter chartEl，
  自建模式 append 于 chartEl 后）；destroy 同步移除 sliderRow。
- 验证（staging 8091 Playwright 全实跑）：
  - 布局断言两端：bar 子元素序 [播放,单步,速度,起始日,快进] 无 slider、
    `.rp-slider-row.previousElementSibling === chart`（桌面+375）✓；
  - 遮罩锁定：elementFromPoint 命中遮罩层、ESC+背板点击不关、遮罩下按钮点击
    无副作用、提交钮 disabled ✓；
  - 两段式（临时 worker 指 staging 真实执行）：冒烟段「冒烟校验中…」→ 提交后
    「已提交，排队执行中」+ 双按钮文案断言 → 路径A「继续等待」轮询后跳
    /saas/jobs/37 ✓、路径B「后台运行」跳 /saas/profile ✓；
  - 失败路径：NL 编译失败（staging 无 LLM 配置）遮罩正常关闭走报错 ✓；
  - 移动 375：卡片宽 343 自适应、按钮堆叠、零横滚零 JS 报错
    （截图 .tmp/mobile-audit/{desktop,m375}-mask-*.png、m375-replay-layout.png）。

---

## Archive: QRE-SAAS-REPLAY-POLISH (重播组件两项优化：控制条 UI/UX 打磨 + 接管原图表容器模式，用户批准)

## Current Status

DONE (implementation; `-k saas` 235 passed 零回归；staging 接管闭环 + UI 探针 +
reduced-motion 仿真全过；awaiting git finalization 后部署)

## Task Note

- 任务2 接管模式（用户原话「点击后会存在两个K线模块，建议在原K线模块上覆盖」）：
  replay.js 新增 `opts.chartEl`（接管既有容器——先销毁静态实例防 dataZoom/legend 残留）
  与 `destroy(keepDom)`（退出只撤控制条/日历、dispose 图表，容器交还调用方重建）；
  symbol.html 删 #box-kreplay 独立卡，控制条插槽 #kreplay-bar-slot 进 #box-kline，
  退出后 `renderKline(d)` 内存重建静态全量 + dataZoom 恢复；job.html 同理删
  #box-replay，接管 #chart-main，重播期间隐藏基准切换条与区间信息卡（避免口径并存），
  退出 renderMain(d) 恢复。**踩坑**：退出处理器里 `classList.add('hidden').innerHTML`
  链式调用（add 不返回元素）抛 TypeError 中断恢复流程，Playwright 探针抓出。
- 任务1 控制条打磨（ui-ux-pro-max 规则落地，与 12 号冲突处以 12 号为准）：
  ①emoji 图标全换内联 SVG（play/pause/step/skip）+ 文字标签 + title/aria-label；
  ②可点元素 cursor:pointer + hover 淡紫反馈 + :focus-visible 紫环（不去焦点环）；
  ③transition 0.2s（150-300ms 区间），播放↔暂停图标即时切换带 opacity 过渡；
  ④prefers-reduced-motion 媒体查询：事件弹入动画/峰值闪烁/按钮过渡全关
  （仿真实测 transitionDuration≈0）；⑤按钮 36px 等高（§1 行内控件硬规则）、
  8px 间距网格、播放钮主紫选中态与 entry-card.selected 同调性。
- 验证（staging Playwright 全实跑）：
  - symbol：进入重播 DOM 仅 1 个 #chart-kline（无第二模块）→ 浮动盈亏 −18.00 元
    → 退出静态还原 + dataZoom 双组件恢复 ✓；
  - job：进入接管（bench/strip 隐藏）→ 末帧累计收益 0.59% == 静态 ✓ → 退出
    基准条/区间卡/缩放全恢复 ✓；
  - UI 探针：cursor:pointer、高度 36px、transition 0.2s、.rp-btn:focus-visible
    规则存在；reduced-motion 仿真 transition≈0 ✓；
  - 移动 375 零横滚零 JS 报错（两端截图 .tmp/mobile-audit/{desktop,m375}-takeover-*.png）。
- 测试：模板断言随接管模式更新（box-replay/box-kreplay 移除 → bar-slot/exit 按钮）。

---

## Archive: QRE-SAAS-REPLAY-S2 (CR-2026-10-04 切片2：K线级重播（symbol.html 个股详情页）)

## Current Status

DONE (implementation; `-k saas` 235 passed 零回归 + 模板断言；staging 全链路 +
末帧强一致性 + 浮动盈亏手算核对通过；切片1 回归确认；awaiting git finalization 后部署)

## Task Note

- replay.js 向后兼容扩展（切片1 公共 API 未改，job 页回归实测 0.59% 不变）：
  ①series 支持 `type`（candlestick/bar/scatter 等）+ `extra` 任意 ECharts 配置透传；
  ②事件支持 `ev.price` 真实成交价定位（K线买卖点口径，candlestick 序列值取收[1]）；
  ③`opts.initialCursor`（默认近 2 年起播）；④`opts.height`（多副图加高）；
  ⑤yAxes 支持 `pct:false`（价格/量/因子轴不加 %——首版切片1 遗留的「全轴 %」
  在 K 线页暴露为价格轴显示 25% 的 bug，截图复核抓出修复）。
- symbol.html：K线卡标题加「▶ 重播」→ #box-kreplay 卡（可收起）——K线/成交量/
  因子副图逐日推进；事件源优先 orders（真实下单价量），缺失时 round trips 兜底
  （entry_price/exit_price/quantity 字段齐全）；「信」T 淡紫点与「入/出」T+1 相隔呈现。
- 侧边信息卡（onFrame 钩子渲染，组件零改动接入）：当前日 OHLC、成交量、各因子
  当前值、持仓状态（entry_price 入）、**浮动盈亏·毛**（(帧收盘−entry_price)×数量，
  随帧跳动，注明未扣卖出费用）、已实现盈亏累计（exit_date ≤ 帧的 net_pnl 合计）。
- 重播窗口：默认近 2 年起播（initialCursor 计算），全期 3991 根可经日历/进度条
  回看——组件截断渲染每帧全量重绘，实测 3991 根流畅无压力（无需 appendData）。
- 验证（staging 8091 Playwright 全实跑）：
  - 起播帧=近 2 年首日（slider 3506/3990），信息卡 OHLC/vol/rsi 逐帧正确；
  - 持仓中段 seek 2026-03-06：「持仓中（10.84 入），浮动盈亏·毛 −18.00 元」
    == 手算 (10.82−10.84)×900 ✓；
  - **末帧强一致性**：已实现盈亏累计 587.45 元 == 静态页 total_pnl 587.45 元 ✓；
  - 播放/单步/拖拽/快进（跳到 3852）全过；切片1 job 页重播回归 0.59% 不变 ✓；
  - 移动 375 零横滚零 JS 报错（两端截图 .tmp/mobile-audit/{desktop,m375}-kreplay.png）。
- 测试：test_gui_saas_pages.py symbol 页模板断言 +5（replay.js/box-kreplay/
  btn-kreplay/kreplay-mount/info/events）。

---

## Archive: QRE-SAAS-REPLAY-S1 (CR-2026-10-04 切片1：策略级回测重播 + 可复用重播引擎组件)

## Current Status

DONE (implementation; `-k saas` 235 passed 零回归 + 模板断言 +1；staging Playwright
全操作链路 + 末帧强一致性实测通过；awaiting git finalization 后部署)

## Task Note

- 重播引擎组件 `static/replay.js`（saas/lab 共享目录，切片2 个股页直接复用）：
  `QREReplay.core` 纯逻辑（indexDates/binEvents 事件按日归箱/positionCounts 差分展开
  持仓序列/nextEventfulCursor 空仓快进/frameMetrics 截断序列逐帧指标——累计收益/
  最大回撤+新峰值标记/夏普/胜率/盈亏比/持仓数/暴露度）+ `QREReplay.attach` UI 装配
  （播放/暂停、单步、速度 1/2/5/10、起始日复用 LabUI.attachCalendar、可拖进度条、
  空仓快进）。渲染红线：全量内存持有、每帧 [0,cursor] 截断喂 ECharts、rAF 节流。
  样式追加 lab-theme.css `.rp-*` 组件族（淡紫 tokens，768px 断点折行）。
- job.html 接入：收益曲线卡标题加「▶ 重播」，新开 #box-replay 卡（可收起）——
  净值/基准/回撤双 grid 逐日生长；事件流按日弹入（同日同类 >5 只聚合「当日入场 N 只」
  可展开）；指标面板 8 卡随帧重算（峰值刷新 .rp-peak-flash 视觉提示）；
  **时序红线**：图上「信」标记=信号日 T（成交日前一交易日，淡紫小点）与「入/出」
  成交日 T+1 相隔呈现 + 控制区口径文案 + 免责声明。
- 主轴以净值序列交易日为准，事件按日归箱对齐（信号日取成交日在主轴上的前一交易日）。
- 验证（staging 8091 Playwright，全实跑）：
  - core 探针断言：归箱/持仓差分/快进（空仓跳到下一事件或持仓变化日）/frameMetrics
    合成序列数值正确；
  - 操作链路：打开 → 单步 ×3（slider=3）→ 播放（按钮转暂停）→ 暂停 → 拖进度条；
  - **末帧强一致性**：重播累计收益 0.59% == 静态报告总收益率 0.59%（Playwright 断言）；
  - 空仓快进：开头跳到首个入场日 2026-03-04；速度档 10x；事件流 16 行弹入；
  - 起始日日历选 2026-03-07 → slider=5；移动 375 零横滚零 JS 报错（两端截图
    .tmp/mobile-audit/{desktop,m375}-replay.png）。
  - **测试脚本伪 bug 说明**：首轮「事件流 0 行」是脚本在组件自动暂停后又点播放
    （组件重播会清空事件流从 0 开始），非组件缺陷，复测 16 行正常。
- 测试：test_gui_saas_pages.py 模板断言 +5（replay.js 引用/box-replay/btn-replay/
  replay-mount/metrics/events）；组件逻辑无 node 测试设施，按惯例走页面探针断言（已做）。
- 切片2（symbol.html K线级）未做；组件已按复用设计（series/grids/yAxes/events/
  roundTrips 全参数化）。

---

## Archive: QRE-SAAS-SIGNAL-CONSOLIDATE (CR-2026-10-04 模块二 UX 收编：信号功能集成进「我的策略库」，用户拍板)

## Current Status

DONE (implementation; `-k saas` 235 passed（233 + 2 新增）零回归；staging 桌面+375
三态截图与红点闭环实测通过；awaiting git finalization 后部署)

## Task Note

- 产品决策（2026-10-04 用户反馈）：信号不做独立栏目/顶栏导航，收编进策略库。
  页面与接口全部保留，入口改挂在策略库。
- 顶栏：移除「信号」导航项与其红点；未读信号红点改挂「个人信息」导航
  （有未读信号时显示；进入 /saas/signals 或策略详情页信号区 mark-read 后消除；
  红点 span 置于文字前，保住既有 `个人信息</a>` 断言）。
- 策略列表 API 聚合（一条 watch 查询 + 一条按 watch 最近信号日聚合统计，无 N+1）：
  每行新增 watch（状态/范围/快照）、latest_signals（最近信号日 + entry/exit 计数，
  取各 watch max(trade_date) 当日）、signal_unread（最近信号日内
  created_at > signals_last_read_at 的条数 > 0；从未读过则全计未读）。
- 个人信息页策略库行：入口标签徽标 + 第二行小字——已开启=绿字「监控中（范围 N 只）
  · MM-DD：X 入场 Y 离场」；未开启=「开启监控 →」链接跳详情页监控卡；有未读信号时
  行首红点。卡片标题旁加「查看全部信号 →」链接到 /saas/signals。
- 策略详情页：监控卡下方新增「该策略信号记录」区（复用 /api/saas/signals?
  strategy_id=<id> 筛选——接口在模块二已支持该参数；按日期倒序 20/页分页 +
  「查看全部 →」链接 + T+1 免责）；详情页信号区可见即 mark-read（红点消除）。
- 信号中心 /saas/signals 保留但不进任何主导航；其红点元素 id 同步改 nav-records-dot。
- 测试：test_saas_signals.py +2（列表聚合三态：无监控行 null 字段、有监控行
  最近信号日统计取 max 日（10-01 旧日不混入）+ mark-read 后未读消除）。
- 验证：staging Playwright 桌面+375——导航红点 block→详情页 mark-read→none 闭环、
  行内红点/监控中徽标/开启监控链接三态、零横滚零 JS 报错；截图
  .tmp/mobile-audit/{desktop,m375}-consol-{profile,detail}.png。

---

## Archive: QRE-SAAS-SIGNAL-CENTER (CR-2026-10-04 模块二：策略信号监控 + 站内信号中心)

## Current Status

DONE (implementation; staging 验证通过；awaiting git finalization 后部署；ECS 新表
strategy_watches/signal_events 首次手工 psql apply，tier_policies/users 的 ALTER 由
应用懒自愈——这两张表 ECS 上 owner 是 aguhuice，无 owner 踩坑)

## Task Note

- 数据层（懒自愈 `_ensure_signal_tables` + cloud_schema.sql 同步）：
  `strategy_watches`（UNIQUE(strategy_id,user_id)，scope_type ∈
  last_run_universe/sector/all_a/custom，scope_payload JSONB 快照）；
  `signal_events`（UNIQUE(watch_id,trade_date,ts_code,signal_type) 幂等防重）；
  `users.signals_last_read_at`（未读红点）；`tier_policies` 加
  `scan_enabled BOOL DEFAULT true` / `max_watches INT DEFAULT 20`（_get_policy 同步读取，
  缓存兜底默认全开）。
- 用户侧接口：POST/DELETE `/api/saas/strategies/<id>/watch`（默认 last_run_universe
  自动取最近 job 的 params.codes 快照；max_watches 上限 403；scan_enabled=false 403；
  他人策略 404）；`GET /api/saas/signals`（date_from/to、strategy_id、signal_type、
  ts_code 筛选 + 分页，日期真实校验防 PG 500）；`GET /api/saas/signals/unread-count`；
  `POST /api/saas/signals/mark-read`。详情 API 加 watch + recent_signals_7d。
- worker 侧接口（X-Worker-Token）：`GET /api/worker/watches`（enabled + 策略 yaml +
  scope，scan_enabled=false 层级不下发）；`POST /api/worker/signals`（批量，
  ON CONFLICT DO NOTHING，单批 ≤10000，逐字段校验 400）。
- 扫描脚本 `deploy/saas/signal_scan.py`（本机 worker 侧）：拉 watches → resolve_codes
  （快照/custom 用 payload、sector 走 universe_members 本地库、all_a 取最近交易日
  有行情全体）→ load_panel（只拉表达式引用列，因子表按表分组一次 SQL，别名对齐）→
  compute_signals 按 ts_code 分组逐组求值（**shift 不跨股票边界**，与引擎求值器
  evaluate_expression_signal 同一 AST 白名单）判最新交易日 entry/exit → 分批回传。
  单 watch 失败记日志继续；QRE_SIGNAL_SCAN_LOOKBACK_DAYS 默认 40；单 watch 单日
  信号上限 5000。挂载 qre-refresh.service `ExecStartPost=-`（refresh 成功后触发，
  失败不影响 refresh 结果）。
- 页面：strategy.html 监控卡做实（开关 + 范围选择[默认最近回测快照/全A/自定义] +
  最近 7 日信号数 + 删除监控）；新页 /saas/signals 信号中心（筛选 + 分页表格 +
  进入即 mark-read + 免责「日线收盘后 T+1 参考信号，不构成投资建议」）；
  base.html 顶栏加「信号」入口（登录态才显示/查询）+ 未读红点（信号中心页跳过
  未读查询避免 mark-read 竞态回亮——实测发现）。
- 测试：tests/test_saas_signals.py +15（watch CRUD/默认快照/上限/scan 关闭 403/
  权限 401/404、worker 鉴权与下发过滤、幂等回传 inserted=0、400 校验、筛选分页、
  未读/mark-read、详情卡字段、扫描脚本 parse/compute 合成面板正确性+空信号+跨股边界）；
  test_saas_strategy_assets.py 一处断言更新（占位注释→sd-watch-card）。
  **踩坑**：cloud_schema.sql 里 tier_policies 的 ALTER 必须排在其 CREATE TABLE 之后
  （初版顺序错误致临时库 schema apply 失败，测试基建抓出）。
- 验证：staging 8091 实测 watch 创建→worker 拉取→信号回传→未读红点（block）→
  信号中心 mark-read→红点灭；桌面+移动截图零横滚零 JS 报错。

---

## Archive: QRE-SAAS-STRATEGY-ASSETS (CR-2026-10-04 模块一：策略库 → 策略资产)

## Current Status

DONE (implementation; `-k saas` 218 passed（208 + 10 新增）零回归；staging 8091 桌面
1280 + 移动 375 截图验证零横滚零 JS 报错；向导快照回填实测逐键正确；
awaiting git finalization 后部署；ECS 需手工 apply strategies 新列)

## Task Note

- 数据层：strategies 加 `entry_mode TEXT`（nl/wizard/yaml）+ `wizard_state JSONB`；
  `_ensure_strategy_asset_columns` 懒自愈（先查 information_schema 再 ALTER——ECS 表
  owner 是 postgres 的既有踩坑），存量推断迁移（nl_text 非空→nl 否则→yaml，幂等）；
  cloud_schema.sql 同步。`_infer_entry_mode`/`_norm_wizard_state` 规范化入参
  （非法 entry_mode 400；wizard_state 仅 dict 落库）。
- 写入链路：POST /api/saas/strategies 与 api_create_job 同名 upsert 均落
  entry_mode/wizard_state；upsert 用 COALESCE 保留旧快照（未传不覆盖）。
- 读取：列表 API 加 entry_mode；新 `GET /api/saas/strategies/<id>/detail`
  （登录 401 / 他人 404）返回策略全字段 + 全部历史 job（状态/区间/标的数/收益/超额，
  symbol_count 兜底口径同 /api/results）。
- 新页面 /saas/strategies/<id>（strategy.html）：源文件卡按 entry_mode 还原——
  nl=原文大文本框+「重新编译」（走 /api/saas/nl/compile，编译结果入 YAML 预览待保存）；
  wizard=快照条件组只读还原+「在向导中编辑 →」跳 /saas/new?strategy=<id>&mode=wizard
  （无快照明示降级 YAML 编辑）；yaml=代码编辑框；当前生效 YAML details 折叠展示。
  操作区：保存修改（同名 upsert）/另存为新策略/载入复测。历史回测卡（点击行跳结果页，
  复用 records 徽章风格）。信号监控卡留 `<!-- CR-2026-10-04 模块二占位 -->` 注释。
- 个人信息页策略库卡：名称旁加入口标签徽章（自然语言/自选因子/策略代码）+「详情」链接。
- new.html：提交 payload 加 entry_mode=curEntry() + wizard_state=collectWizardState()
  （快照口径 {entry/exit:{groups:[{comb,conds:[{left,op,fixed,right}]}],dividers}}）；
  nl_text 截断 200→2000（原文可还原）；loadStrategyFromQuery 按 entry_mode/mode 参数
  还原入口——nl 回填原文、wizard 等因子目录就绪后 restoreWizardState 重建条件组
  （10s 超时降级 yaml）、其余进 yaml 入口；顺手修 staging bypass 下 `!saasToken()`
  门导致回填不生效（改 isGuest() 判定）。
- 验证：Playwright 桌面+移动截图（.tmp/mobile-audit/{desktop,m375}-sd-{yaml,wizard,nl}.png、
  desktop-new-backfill-{wizard,nl}.png、records 两端）零 JS 报错零横滚；向导回填探针实测
  conds 逐键还原（ema_5 crosses_above ema_200 / rsi_14<30 / exit crosses_below）。
- 测试：tests/test_saas_strategy_assets.py +10（懒自愈+存量推断、保存/upsert/快照
  COALESCE/400、job 提交落模式、详情 401/404/200 历史列表、页面结构含模块二占位断言）。

---

## Archive: QRE-SAAS-MOBILE-ADAPT (移动端 web UI 适配：375px 逐页审计 + base.html 统一移动端规则)

## Current Status

DONE (implementation; `-k saas` 208 passed 零回归；staging 8091 移动端 375×812 全页
零横滚零 JS 报错 + 交互冒烟通过；桌面 1280px 回归截图无破坏；awaiting git finalization 后部署)

## Task Note

- 审计先行：Playwright（viewport 375×812 + isMobile + hasTouch）逐页截图 + 探针
  （页级 scrollWidth、溢出元素 Top5、<44px 点击目标计数、pageerror 收集），脚本与
  截图在 `.tmp/mobile-audit/`（gitignore 覆盖）。修复前问题清单：
  ①records/profile/login 页级横滚 767px（记录表 #jobs-table 712px 溢出）；
  ②job 页 625px（费率长 chip nowrap 392/424px + 交易磨损 .wear-cards 5 列网格
  卡片 min-width 溢出 + .wb-row 磨损条 label 170px/val 190px 固定宽）；
  ③symbol 页 571px（同上 + 交易明细表 517px）；④new 页无横滚（.yv YAML 行内滚动
  属容器内行为）；⑤全站小点击目标偏多（36px 控件/日历格 26px）。
  用户反馈的「header 两行」「textarea resize」现状已正常（960px 断点顶栏单行、
  textarea resize:none 均在），本次复核确认。
- 修复（全部集中在 saas/templates/base.html 内嵌样式末尾新增
  `@media (max-width:768px)` 规则块，模板结构零改动，桌面零改动）：
  表格 .tbl/.detail-table 块级 overflow-x 横滚；.meta-chips .chip 允许折行；
  按钮/导航/tab min-height 44px；输入控件 16px+44px（防 iOS 聚焦放大，checkbox/
  radio 例外）；日历格/翻页钮 40px（.cal-pop 前缀提优先级）；.metric-card
  min-width 96px；.page-head h1 22px；磨损块 .chart-box .wear-cards 降 2 列 +
  .wb-row 改 grid 96px/1fr/auto。
- **踩坑**：lab-theme.css 在 base.html 内嵌样式之后加载，同优先级裸类名覆盖被静默
  压掉（wear-cards 初版不生效，探针复核发现）→ 用 .chart-box 前缀提优先级
  （与 §9「ID/高优先级选择器压过」约定一致），已登记 12 号文档 §10。
- 验证：修复后全页 scrollWidth=375 零横滚、零 JS 报错；交互冒烟——三入口卡切换、
  日历弹层 31 个可点日、选「指定股票代码」填 000001 提交，流水线走通到
  「结构校验通过→冒烟测试 小范围验证中」（staging 无 worker，执行留生产验证）；
  桌面 1280px 五页回归截图无破坏（chips 单行、6 卡一行、磨损块原样）。
- 12 号文档新增 §10 移动端适配规则（768px 断点/44px 触达/表格横滚等落地细则与
  审计结论），变更记录已登记；测试无模板断言受影响（纯 CSS）。

---

## Archive: QRE-SAAS-R3-SLICE2 (R3 后台资源可视化 切片2：资源调配封装，方案 C=A+B 混合)

## Current Status

DONE (implementation; `.venv/bin/pytest tests/ -q -k saas` 207 passed（200 + 7 新增）零回归；
worker 侧 +4 单测；本地闭环冒烟通过（含期望配置比对日志）；awaiting git finalization 后部署)

## Task Note

- B 侧（云端期望配置 + 比对）：新表 `worker_configs`（worker_id 主键单行/worker，
  desired_light_slots/desired_heavy_slots/desired_light_min_avail_mb/
  desired_heavy_min_avail_mb/version(每次+1)/updated_at/updated_by）；
  `_ensure_worker_configs` 懒自愈（先查 information_schema.tables 再 CREATE，沿用
  切片1 owner 踩坑教训）；cloud_schema.sql 同步。
- `POST /api/worker/status` 响应新增 `desired_config`（无配置 → null）；worker daemon
  `_check_desired_config` 与当前生效 limits 比对：不一致记「期望配置 vN 待应用
  （逐键 当前→期望）+ worker-tune.sh 提示」，同 version 只提示一次；恢复一致记
  「期望配置 vN 已生效」。
- 管理台：console overview 的 workers_detail 每项新增 desired_config 与
  config_mismatch（`worker_config_mismatch` 纯函数：期望为 None 的键不约束，
  旧 worker 未上报 limits 视为不一致）；console.html Worker 卡显示「当前生效 vs
  期望 vN（时间/操作人）」两行，不一致值橙色加粗 + 不一致徽章 + 橙底行；不一致时
  显示可复制的 `bash deploy/saas/worker-tune.sh ...` 命令（复制按钮）；4 值编辑表单
  「设为期望」提交 `POST /api/saas/console/worker-config`（admin 门禁，校验非负整数，
  upsert + version+1，updated_by=user#uid）。
- A 侧：新脚本 `deploy/saas/worker-tune.sh`（bash）——4 参数校验非负整数，sed 更新
  /etc/qre-saas-worker.env（缺键追加，改前备份 .bak-<ts>），EUID 检查 sudo 自提权
  （`sudo VAR=.. bash $0 ...`），重启 qre-saas-worker 并打印状态；测试钩子
  QRE_WORKER_ENV_FILE 覆盖目标文件、QRE_WORKER_SERVICE 显式置空跳重启（本机 tmp
  文件实测：就地更新/追加/备份/非法值 exit 2 全过）。
- 一致性闭环：console 用「上报 limits == 期望」判定；worker 重启后上报自动回一致态，
  无确认回执。
- 测试：tests/test_saas_worker_status.py +7（保存接口 401/403/400×3、upsert version
  递增单行、status 响应回带/无配置 null、overview mismatch 三态流转、纯函数边界）；
  tests/test_worker_status.py +4（同 version 只记一次/新版本再提示、一致不记、
  应用后「已生效」、无配置静默）。
- 部署要点：**ECS 首次需手工建表**（owner 踩坑）：
  `sudo -u postgres psql aguhuice -f` worker_configs 段；本机 staging 库自动懒建。

---

## Archive: QRE-SAAS-R3-SLICE1 (R3 后台资源可视化 切片1：worker 实时状态上报 + 管理台展示)

## Current Status

DONE (implementation; `.venv/bin/pytest tests/ -q -k saas` 200 passed（基线 190 + 10 新增）零回归；
worker 侧 +9 单测；本地 test_client 闭环冒烟通过；awaiting git finalization 后 ECS 部署)

## Task Note

- 云端新端点 `POST /api/worker/status`（X-Worker-Token 鉴权，401/503/400 分层）：
  body {worker_id, mem_available_mb, mem_total_mb, slots:[{name,kind,busy,job_id}],
  limits:{light_slots,heavy_slots,light_min_avail_mb,heavy_min_avail_mb}}，
  整个负载落 `workers.status`（JSONB）+ `status_at`，同时刷新 last_heartbeat_at。
- workers 表新增 status JSONB / status_at TIMESTAMPTZ 两列：懒自愈 ALTER 模式
  （`_ensure_worker_status_columns` + 进程级 `_WORKER_STATUS_ENSURED` 标记，照抄
  weight_class 模式）；cloud_schema.sql 幂等追加（放在 workers CREATE TABLE 之后）。
  **踩坑 ×2**：①overview 里懒自愈 ALTER 必须在开读连接之前执行——读连接事务持有
  workers 共享锁，嵌套第二连接 ALTER 排他锁会自我等待（test_legacy_worker 用例实测
  挂死暴露）；②ECS 上 workers 表 owner 是 postgres（schema apply 所建），app 账号
  ALTER 即使 IF NOT EXISTS 也报 must be owner（上线首报 500 实测）——ensure 改先查
  information_schema，列在则不发 ALTER；新列首次手工 psql apply（已执行）。
- worker 侧：daemon.py 线程安全槽位状态表（`_slot_set`/`slots_snapshot`），
  `_slot_loop` 启动即注册空闲、claim 后置 busy(job_id)、finally 复位；
  后台 status 线程（`_status_loop`，间隔 env `QRE_WORKER_STATUS_SECONDS` 默认 15s，
  启动即报一次），上报失败仅记日志不中断；单槽旧模式 run_forever 等效上报
  （light_slots=1/heavy=0，槽位名 main）。client.py 加 `report_status`
  （stdlib urllib 不变）；slots.py 加 `mem_total_mb`（/proc/meminfo MemTotal，
  非 Linux 返回 None 降级）。mem_available_mb 为 inf 时降级 None（JSONB 落不了 Infinity）。
- 管理台：console overview JSON 新增 `workers_detail` 数组（name/last_heartbeat_at/
  online(心跳<60s)/mem_available_mb/mem_total_mb/slots/limits/status_at；**注意**：
  既有 `workers` 键是 {total,online} 汇总对象被 ov-jobs 卡片消费，未改动，明细走新键）。
  console.html 总览 tab 新增「Worker 资源」卡（#ov-worker-res，位于队列深度条与
  服务器资源卡之间）：每 worker 一张卡——绿/灰在线点、内存可用条（可用/总量 MB，
  未上报显示「旧版 worker」）、轻/重槽位格（忙碌紫底高亮 + title 显示 job_id，
  空闲灰底）。只读展示，无远程调参。
- 测试：tests/test_saas_worker_status.py +10（鉴权 401/503/400×2、落库+心跳刷新、
  overview 明细透出、旧 worker NULL 降级、缺列旧库懒自愈 ALTER、页面区块断言）；
  tests/test_worker_status.py +9（mem_total 解析/缺失、payload 组装与 inf 降级、
  上报成功/失败兜底、run_once 与 _slot_loop 槽位 busy 跟踪、status 线程周期上报）。
- 验证：`-k saas` 200 passed；/tmp/r3_smoke.py 本地闭环（daemon → CloudClient →
  Flask test_client → overview workers_detail 槽位/内存正确）。
- 部署要点：ECS git pull 后 restart qre-saas（懒自愈 ALTER 自动补列，无需手工 psql）；
  本机 worker restart 后 15s 内开始上报。env `QRE_WORKER_STATUS_SECONDS`
  有默认值 15，两端 env 文件无需改动。
  ⚠️ 2026-10-03 晚已收敛为唯一系统级 `qre-saas-worker`（见 16 号文档 C3 收敛条目），
  上文「qre-worker（user 级）」均已退役。

---

## Archive: QRE-CALENDAR-YEAR-PICKER (回测区间日历 年→月→日 钻取选择，共享组件两端同步升级)

## Current Status

DONE (implementation; full test suite green (2212 passed + 4 skipped, 复跑确认); 仅本地 staging 验证、未部署 ECS；awaiting user-approved git finalization)

## Task Note

- 范围：共享静态文件 `static/lab-ui.js`（LabUI.attachCalendar）+ `static/lab-theme.css`
  （cal-pop 组件族三条新规则）；8081 lab 与 SaaS 模板零改动（两端同源引用，自动同步升级）。
- 交互：点头部年月标题（新 .cal-title 按钮）逐级上钻——日视图→年份视图
  （12 年/页九宫格 .cal-grid-ym 4 列 + .cal-cell，翻页 ±12 年，标题「YYYY – YYYY 年」）
  →选年进月份视图（当年 12 个月，翻页 ±1 年）→选月回日视图；Esc 逐级返回
  （年→月→日→关闭弹层），年视图再点标题回日视图。头部 .cal-nav 翻页箭头各视图复用，
  无可翻内容时禁用。
- 约束：maxDate 禁未来逻辑与「数据截至 X（最近交易日）」页脚提示不变；新增可选
  opts.minDate 下界（年整年/月整月超界格子 :disabled 置灰禁点，clamp 夹取下界），
  调用方未传 minDate 行为与旧版完全一致（lab.html/new.html 零改动兼容）。
- 样式：选中起/止日所在年/月 .cal-cell.sel 紫底白字（--lav），与选中日一致；
  禁用格 #D5CFE3 同 .cal-day:disabled；无新色相、无循环动效。
- 键盘：标题/格子/翻页均原生 button 可 Tab 聚焦（:focus-visible 紫环全局生效），
  Esc 逐级回退/关闭。
- 测试：现有断言仅查 #cal-pop/attachCalendar 存在性（test_gui_lab.py:205、
  test_gui_saas_pages.py:96），无需修改；项目无 node 侧 JS 测试设施，按约定不新建。
  全量 pytest tests/ -q → 2212 passed + 4 skipped 零回归
  （test_gui_risk_report 一例首轮偶发失败，单测复跑通过，与本次 JS/CSS 改动无关）。
- 验证：staging 8091 Playwright（~/.kimi-code/skills/smart-web-scraper/qre-calendar-verify.js）
  截图 /tmp/qre-shots/cal-{0-page,1-date,2-year,3-month,4-back-to-date,4b-future-guard,5-final}.png；
  DOM 探针实测：三视图切换、年视图 2027 置灰+下一页禁用、maxDate=2026-09-28 当月
  29/30 禁点 28 可选、钻取选值正确（起始 2020-03-02/截止 2026-01-15）、Esc 回退与关闭、零 JS 报错。
- 12 号文档 §3.7 与变更记录已登记（QRE-CALENDAR-YEAR-PICKER）。未 commit、未部署。

---

## Archive: QRE-SAAS-EXPOSURE-METRICS (区间信息卡新增持仓暴露度/持仓期年化收益两张联动卡)

## Current Status

DONE (implementation; full test suite green (2212 passed + 4 skipped); 仅本地 staging 验证、未部署 ECS；awaiting user-approved git finalization)

## Task Note

- 范围：saas/templates 的 job.html、symbol.html、base.html；lab 侧零改动。
- 数据口径：持仓暴露度 = 有持仓交易日数 ÷ 区间交易日数。数据源用结果已有
  round trips（job 级 chart_data.trades.points entry/exit 日期；symbol 级
  d.trades 全量），每笔 [entry,exit] 展开到交易日轴成逐日持仓布尔掩码，
  同日多笔重叠按 1 天去重；产物无逐日仓位序列，此为最准口径。
  持仓期年化 = (1+区间策略收益)^(252/持仓天数)−1（252=年交易日数）。
  区间无持仓 → 两卡均显示「—」；口径写 title 悬停提示；job 级 >500 笔
  sampled 时提示「按前 500 笔估算」。
- 联动：掩码在 renderMain/renderEquity 构建一次，updateRangeStrip（rAF 节流）
  切片求和，随滑块重算，与既有区间卡同链路。
- 样式：base.html #range-strip 由 repeat(5,1fr) 改
  repeat(auto-fit,minmax(130px,1fr)) 按卡数自适应（≤960px 仍降 2 列），
  卡片沿用淡紫底 metric-card 族（QRE-SAAS-DETAIL-CARD-UI）。
- 测试：零新增零修改；全量 2212 passed + 4 skipped 零回归。
- 验证：staging 8097 job 26，Playwright 宽+窄屏截图
  /tmp/qre-shots/expo-{job,symbol}-{wide,narrow}.png；探针实测 7 卡、缩放联动
  （80.00%/1.33% → 89.47%/4.41%）、无持仓区间「—」、数值抽查
  1.0059^(252/112)−1≈1.33% 正确、零 JS 报错。
- 12 号文档变更记录已登记（QRE-SAAS-EXPOSURE-METRICS）。未 commit、未部署。

---

## Archive: QRE-SAAS-DETAIL-CARD-UI (公网回测详情页/个股详情页卡片 UI 四项验收修改)

## Current Status

DONE (implementation; full test suite green (2212 passed + 4 skipped); 仅本地 staging 验证、未部署 ECS；awaiting user-approved git finalization)

## Task Note

- 范围：只改 SaaS 侧 src/quant_research_engine/gui/saas/templates/
  （job.html、base.html），8081 lab 侧零改动。
- ① 区间信息卡末尾留白：根因是 lab-theme.css 把 .metric-strip 纠偏成
  repeat(6,1fr) 六列网格，五卡只占 5/6。base.html 加
  `#range-strip{grid-template-columns:repeat(5,1fr)}` 整行均分；≤960px 降 2 列。
- ② job.html 模块顺序对齐 12 号文档 §8：box-fees（交易磨损）+ box-risk（FRM）
  DOM 移到 box-main（收益曲线）之后、box-tags（归因）之前。
- ③ symbol.html 顶部 7 简介卡：`#sum-strip` 改
  `repeat(auto-fit,minmax(200px,1fr))` + padding 10px 14px + 数值 15px
  （对齐 §1.3 个股页口径），宽屏 5+2 舒展布局、宽高比约 3.4:1，窄屏自动降列。
- ④ 总结性卡片淡紫底：#metric-strip/#sum-strip/#range-strip 的 .metric-card
  统一 var(--tint) 底 + var(--tint-deep) 边（既有 token，无新色相）。
  均用 ID 选择器压过 lab-theme.css 后加载的同族规则。
- 踩坑（已记入 12 号文档变更记录）：Jinja 模板内联 CSS 中 `{#id` 连写会被当
  Jinja 注释起始 → 500 TemplateSyntaxError，须写 `{ #id` 留空格。
- 测试：零新增零修改（既有模板断言不含模块顺序，全绿）；全量
  2212 passed + 4 skipped 零回归。
- 验证：本地 staging（8097 + aguhuice_local + job 26；为截图把本地 run
  20260927T040759327205 的 per-symbol 产物复制到 outputs/saas_uploads/job_26/
  _symbol_details/ 并手工补 equity 字段——纯本地 staging fixture，不入库）。
  Playwright 宽屏 1440 + 窄屏 390 截图 /tmp/qre-shots/cardui-{job,symbol}-{wide,narrow}.png；
  DOM 探针：range-strip trailingGap=0、卡底 rgb(241,237,248)=--tint、模块顺序正确、
  零 JS 报错。
- 12 号文档变更记录已登记（QRE-SAAS-DETAIL-CARD-UI）。未 commit、未部署。

---

## Archive: QRE-SAAS-SYMBOL-UX-SHARED-FIX (per-symbol 产物回传 shared 模式数据缺陷修复)

## Current Status

DONE (implementation; deployed to ECS via scp 临时部署（最终 git pull 对齐由用户做）; full test suite green (2212 passed + 4 skipped); awaiting user-approved git finalization)

## Task Note

- 根因：shared（共享资金）模式引擎不产出 per-symbol 目录（`<output_dir>/<ts_code>/`
  仅 batch 有），build_lab_symbol_detail 的 equity/orders/failed_orders 全 None；
  此前验证的 job 19 恰为 batch 模式所以漏测。job 21（真实用户 shared 单票）线上
  收益曲线/买卖点缺失即此因。job 20 无产物属正常（smoke 0 笔交易）。
- 修法（worker/runner.py，SaaS 链路专属，lab 版零改动）：新
  `_enrich_shared_symbol_detail`——orders/failed_orders 从任务级 CSV 按 symbol
  过滤；wear 聚合块从 round_trips 真实费用列算出；equity 仅单票 shared run 取
  任务级 equity_curve.csv（口径正确），多股保持 None 不编数；回填
  summary.total_ret_pct。symbol.html：renderWear 优先消费 d.wear；round_trips
  口径交易明细补「费用」列。
- 存量修复：job 21 用本地 run 目录重跑 builder 生成修正 gz（10.9KB，equity
  480/kline 480/orders 19）scp 覆盖 ECS uploads/job_21/_symbol_details/。
- 验证：公网 demo01 新 shared 单票 job 23 全链路（裸代码 603970 → 新 worker →
  回传）API 与页面全模块渲染，截图 /tmp/qre-shots/pub-fix-symbol23.png 零 JS 报错。
- 部署：scp symbol.html + restart qre-saas；runner.py 本地 restart
  qre-saas-worker。临时部署，最终 git pull 对齐由用户做。
- 测试：tests/test_saas_symbol_ux.py +5；全量 2212 passed + 4 skipped 零回归。
- 未 commit。

---

## Archive: QRE-AUTH-MEMBERSHIP (Authing 身份层登录接入，A2-A6；18 号设计文档)

## Current Status

DONE (implementation; full test suite green (2207 passed + 4 skipped); 仅本地+staging 验证、代码未部署 ECS；awaiting user-approved git finalization + Authing 控制台回调白名单确认)

## Task Note

- 实施流程与设计文档 §6 的 Guard 方案不同：OIDC 授权码 + Authing 托管登录页跳转
  （与控制台已配置的回调 URL 匹配，零前端 SDK）。18 号文档已注记。
- A2：deploy/saas/cloud_schema.sql 幂等追加 users.authing_id（部分唯一索引）/
  avatar_url/member_since/member_expire_at；aguhuice_local 已 apply。
  **ECS 部署前须先 psql apply cloud_schema.sql**。
- A3：新模块 src/quant_research_engine/gui/saas/authing.py（换票/JWKS 缓存/验签，
  requests+pyjwt 惰性导入）；app.py 新增 GET /saas/login/authing（302+state）、
  GET /saas/login/callback（验签→按 sub 建档/关联→本地 session→
  login_callback.html 落 localStorage 跳工作台）、POST /api/saas/auth/authing
  （JSON 版）、POST /api/saas/auth/bind（绑定旧邮箱账号，迁移 authing_id）。
- 依赖：pyproject 加 pyjwt[crypto]>=2.8 + requests>=2.31（uv.lock 已更新）；
  ECS 精简 venv 已 pip install 完成。
- A4：login.html——Authing 主按钮 + 邮箱密码/绑定旧账号两个 details 折叠区；
  已登录不再自动跳工作台（保证绑定入口可达）。新模板 login_callback.html。
- A5：tests/test_saas_authing.py +22（本地 RSA mock JWKS 正反例/建档幂等/绑定四态）；
  全量 2207 passed + 4 skipped 零回归。
- A6：AUTHING_* 四键已写 ECS /etc/qre-saas.env 与本地 .env.saas-staging（0600）。
  代码未部署：等 commit 后 ECS git pull + apply schema + restart qre-saas。
- staging 实测（8091+aguhuice_local+真配置）：跳转 Authing 托管页链路通；
  **⚠️ Authing 报 redirect_uri_mismatch**——需用户在控制台「应用配置→登录回调 URL」
  确认白名单含 https://www.aguhuice.com/saas/login/callback。真实短信/扫码留用户实测。
- 截图：/tmp/qre-shots/auth-login-page.png / auth-login-expanded.png /
  auth-authing-hosted.png（mismatch 错误页）。

---

## Archive: QRE-SAAS-FEEDBACK-FACTOR-REQ (内测意见反馈页 + 申请新因子页 + 缺因子拦截跳转 + 全站侧边栏)

## Current Status

DONE (implementation; full test suite green (2185 passed + 4 skipped); 仅本地+staging 验证、未部署 ECS；awaiting user-approved git finalization)

## Task Note

- 侧边栏：此前 SaaS 页面无侧边栏（仅顶栏）。base.html 新增统一 `.sidenav`
  组件（「意见反馈」/saas/feedback、「申请新因子」/saas/factor-request 两入口，
  所有 extends base.html 的页面自动获得），样式用既有 tokens（--tint/--accent），
  ≤960px 降级为顶部横排；当前页高亮由 base.html 公共 JS 按路径标记。
- 反馈（需求 1）：新表 `feedback(id,user_id,content,page,contact,created_at)`。
  **仅登录用户可提交**（游客 401 并引导登录；决策记录见 06 日志）；
  content 必填 ≤2000 字，page/contact 可选；单用户每日 20 条上限（429）。
  端点：POST/GET /api/saas/feedback（本人列表）；管理台只读
  GET /api/saas/console/feedback + console.html 新「反馈」tab。
- 申请新因子（需求 2）：独立页 /saas/factor-request（因子名称* / 计算公式 /
  用途 / 关联策略），复用既有 POST /api/saas/factor-requests（幂等迁移
  factor_requests 补 formula/purpose 两列，旧载荷兼容）；页内含「我的申请」
  列表（状态徽章）。支持 ?factors=a,b&strategy=x 预填（缺因子弹层跳转来源）。
- 缺因子拦截（需求 3）：①NL 入口——编译返回 missing_factors 弹层标题改为
  「当前数据库中不含此因子」，新增「去申请新因子 →」跳转按钮（预填因子+策略名），
  保留原「提交因子需求」快捷提交。②向导/YAML 兜底——startRun 校验段新增
  unknownYamlFactors()：解析 YAML factor_fields 别名，与已加载因子目录比对，
  未知则流水线第①步失败 + 同弹层（目录未加载时跳过，NL 路径服务端已校验）。
- 部署注意：ECS 需先 apply deploy/saas/cloud_schema.sql（幂等，已验证对
  aguhuice_local 重跑安全），再 rsync gui/saas/ 与重启 qre-saas。未 commit。
- 验证：新 tests/test_saas_feedback.py +21（反馈 CRUD/权限三态/日上限/隔离、
  factor 扩展字段回透与审核兼容、新页面元素、全页面侧边栏断言、禁链扫描、
  弹层跳转与兜底校验断言）；全量 pytest 2185 passed + 4 skipped 零回归。
  Playwright（本地 8095 staging + aguhuice_local）截图 13 张存
  /tmp/qre-shots/saas-*.png：侧边栏/反馈提交/申请预填提交/console 反馈 tab/
  缺因子弹层跳转落地/向导兜底拦截，零 JS 报错。

---

## Archive: QRE-SAAS-LARGE-UNIVERSE-GUARD (公网 SaaS 大范围板块/全市场提交耗时护栏)

## Current Status

DONE (implementation; full test suite green; 仅本地+staging 验证、未部署 ECS；awaiting user-approved git finalization)

## Task Note

- 背景：公网新建策略页选大板块/概念或全部 A 股（5531 只）提交全量回测耗时
  分钟级起，lab 版早有护栏，SaaS 侧缺失。
- 阈值口径（与 lab 版一致）：universe.py `LARGE_UNIVERSE_THRESHOLD=3000`；
  全部 A 股恒提示；板块/概念成员数 >3000 提示；指定代码/随机 N（≤2000）不触发。
- 计数来源：板块成员数用 /api/saas/universes 既有 `items[].count`；全部 A 股
  补新元数据字段 `all_a_count`（universe.py 新 `all_a_count()` =
  reference.stock_basic 行数）；`scripts/sync_saas_metadata.py` 生成逻辑更新，
  deploy/saas/metadata.json 已重生成；/api/saas/universes 双路径透出，缺失
  降级 None。
- 前端 saas/templates/new.html：流水线第③步提交 full job 前弹
  `#big-univ-modal`（12 号规范 .modal-mask/.modal 组件，非原生 confirm），
  文案含预计股票数与「几分钟到十几分钟」；确认才提交，取消收起流水线。
- lab 侧零改动。测试 +3（test_gui_saas.py metadata 透出+降级、
  test_gui_saas_pages.py 弹层断言、test_gui_lab.py all_a_count fake engine）。
  全量 pytest 零回归。未 commit；未部署 ECS（metadata.json 需随部署 scp，
  见 sync_saas_metadata.py docstring 命令）。

---

## Archive: QRE-SAAS-SYMBOL-UX (股票代码规范化/显示脱敏 + 超额收益修复 + per-symbol 产物回传打通公网个股详情 + 板块弹层修复)

## Current Status

DONE (implementation; deployed to ECS via rsync 临时部署（最终 git pull 对齐由用户做）; full test suite green; awaiting user-approved git finalization)

## Task Note

- A 代码规范化：`gui/saas/symbol_norm.py`（新，纯函数：normalize_ts_code /
  normalize_ts_codes / strip_ts_suffix / resolve_ts_code；60/68→SH、00/30→SZ、
  4/8/920→BJ；非法代码 ValueError 中文友好报错）。POST /api/saas/jobs 在游客校验
  之前规范化 params.codes 并落库（内部存储/API 保持带后缀原样）。
  显示脱敏：base.html 公共 `dispCode()` 剥后缀；symbols.html / job.html 下钻 /
  symbol.html 标题与 URL 一律无后缀（URL /saas/jobs/<id>/symbols/000001，API 端
  resolve_ts_code 先按本任务实际交易个股匹配、再按号段推断，非法 400）。
  8081 lab 侧零改动。
- B 超额收益「-」：根因是引擎 shared_cash 模式 strategy_performance 恒写
  buy_hold_return=None（8081 同数据同样「—」，非公网独缺）。修法在 worker
  runner._fill_excess_return：excess 为空时按实际交易个股区间等权买入持有补齐
  （附 buy_hold_note 口径说明），DB 不可用保持 None。存量 8 条 completed job
  （1/2/3/7/8/15/16/17）已用本地行情库算好经 psql 回填 ECS results.chart_data。
- C per-symbol 产物回传（ECS 无行情库的打通方案）：worker runner
  build_symbol_detail_files——回测后对实际交易个股逐个 build_lab_symbol_detail，
  剔除基准序列（任务级 chart_data 已有，ECS 按个股净值日期对齐注入）后 gzip 写
  `<output_dir>/_symbol_details/<ts_code>.json.gz`，登记 artifacts 随既有
  result/files 通道上传（15MB 上限，按 |总净盈亏| 降序截断；collect_result_files
  让 _symbol_details 优先进 20MB 清单）。ECS api_result_symbol_detail 优先读
  上传 gzip，缺失回退本地 build（staging 不变）。saas/templates/symbol.html 重写
  对齐 lab 版个股页模块（概述 7 卡 → 收益曲线+区间五卡 → 交易磨损 →
  日K+买卖点+因子副图 → 交易明细 → 下单记录 → 失败订单），旧任务无产物优雅降级。
- D 板块弹层：job.html 下钻表补齐 lab 版 10 列 + 列头排序（null 恒排末位）+
  截断提示；点击个股行跳个股回测详情（此前无响应）。
- 部署/验证：rsync 6 个 saas 文件到 ECS + restart qre-saas；本地 restart
  qre-saas-worker 生效 runner；公网 demo01 实测 job 19 全链路（提交裸代码
  000001/600519 → worker 回测 → 产物回传 → 页面全模块渲染，截图
  /tmp/qre-shots/pub-*.png，零 JS 报错）。
- **顺手修生产事故**：ECS PG workers 表（E1-E3 迁移所建）未授权 aguhuice，
  worker claim 全部 500（任务停摆）——已 GRANT 修复并加默认权限，心跳恢复。
- 测试：tests/test_saas_symbol_ux.py +31；test_gui_saas.py 一处断言更新
  （非法后缀 400 / 无交易合法代码 404）。全量 pytest 零回归。
- 未 commit。恢复命令见 16 号文档第 5 节运维速查。

---

## Archive: QRE-SAAS-ADMIN-TUNNEL (SaaS 管理台撤公网改 SSH 隧道访问 + PG 每日备份；方案 A，用户拍板)

## Current Status

DONE (implementation; deployed to ECS; full test suite green; awaiting user-approved git finalization)

## Task Note

- 2026-09-27 追加 QRE-SAAS-UI-ALIGN-FIX（用户验收发现公网与 lab 版 UI 差距，已部署）：
  顶栏对齐 lab 版（品牌 15px/700 深色、纯文本导航 14px 灰、无胶囊/激活底色、hover 主紫）；
  入口卡选中态补「标题+描述变主紫」（lab 版实测为 style.css .entry-tab.active 遗留蓝
  #1E40AF，SaaS 用 var(--accent) 等效）；回测区间修 `input{width:100%}` 撑破
  .date-input（加 .date-input{width:auto}），日历弹层与 lab 版一致。改动全部在
  saas/templates/base.html 覆盖块；禁链注意：CSS 注释里 "8081" 也撞
  TestNoAdminLinks，用「lab 版」代称。随本轮部署后公网「管理台」入口同步消失
  （注入 JS 删除生效），/saas/console 保持 404。Playwright 截图 /tmp/qre-shots/。
- nginx（仓库 deploy/landing/nginx-aguhuice.conf，已 scp 同步线上并 nginx -t / reload）：
  `location = /saas/console`、`= /api/saas/console`、`/api/saas/console/` 直接 return 404。
  实测：公网 /saas/console → 404、/api/saas/console/overview → 404、/saas/new → 200；
  ECS 本机 127.0.0.1:8090/saas/console → 200（隧道通路）。
- base.html 删除顶栏「管理台」注入 JS；tests/test_gui_saas_console.py 断言反转为不注入。
  坑：注释里写 "deploy/saas/admin-tunnel.sh" 含子串 "/admin" 会撞禁链断言，须改写措辞。
- 隧道：deploy/saas/admin-tunnel.sh（ssh -N -L 9090:127.0.0.1:8090 root@47.119.127.40），
  浏览器开 http://localhost:9090/saas/console，管理员账号正常登录。
- PG 备份：ECS root cron `17 3 * * * /srv/aguhuice/backups/pg-backup.sh`（pg_dump custom，
  保留 7 天）；本地 WSL cron `23 4 * * * .../deploy/saas/pull-ecs-backup.sh` scp 拉最新
  dump 到 ~/quant-workspace/backups/ecs-aguhuice/（留 7 份）。两端手动触发已验证
  （aguhuice-20260927-105046.dump，两端均 300,547B）。
- 全量 pytest 2130 passed + 4 skipped 零回归；check-progress-docs.sh 通过。
- 未 commit。恢复命令见 16 号文档第 5 节运维速查。

---

## Archive: QRE-SAAS-ADMIN-E1E3 (SaaS 后台管理：E1 总览 / E2 用户与因子审核 / E3 worker 运维)

## Current Status

DONE (implementation; full test suite green; awaiting user-approved git finalization)

## Task Note

按 15 号文档 E 阶段实现 SaaS 管理后台（本地开发，不部署）：

- schema（deploy/saas/cloud_schema.sql 幂等迁移）：users + role/status 两列；
  新 workers 表（claim/heartbeat 时 upsert，3 分钟阈值判在线）。
- 权限：users.role='admin' 判定；_require_admin 门禁（401/403）；禁用账号
  登录 403 + 既有 session 立即失效；/api/saas/me 返回 is_admin。
- 管理 API 前缀 /api/saas/console/*（不用 /admin——禁链纪律含注释，决策入
  06 日志）：overview / users（tier 调整、禁用恢复）/ factor-requests 审核
  （approve/reject+note）/ workers / jobs（失败查看、retry 回队、cancel）。
- 页面 /saas/console（console.html 五 tab，lab-theme 组件规范）；顶栏
  「管理台」入口仅 is_admin 时注入（base.html 公共 JS）。
- 测试管理员账号：先正常注册再 SQL 提升——
  `UPDATE users SET role='admin' WHERE email='<邮箱>'`；本地测试用例使用
  admin@example.com / boss@example.com（测试临时库，非真实账号）。
- 测试：tests/test_gui_saas_console.py +12；全量 2130 项零回归
  （test_gui_risk_report 一次瞬时失败复跑即绿，同 09-20 flake 记录）。
- 未 commit。E3 裁剪留后续：worker 指令下发、家里 PG 状态卡（需 worker 协议扩展）。

---

## Archive: QRE-UI-DESIGN-SYSTEM-DOC (UI 设计系统文档：8081 lab 冻结版蒸馏为自包含规范)

## Current Status

DONE (documentation only; awaiting user-approved git finalization)

## Task Note

重写 docs/agent/12_UI_STYLE_GUIDE.md（8.6KB→25.3KB）：设计 tokens
（色板/字体/圆角/阴影全量色值）、布局体系（页面骨架/栅格/36px 行内控件
等高硬规则）、组件库（按钮 7 变体/表单/折叠区/三入口卡+PCB/徽章/toast/
弹层/表格排序/日历/流水线/磨损条）、ECharts 图表约定（系列配色硬规则、
主图双 grid、treemap 三档显隐、K线买卖点）、动效规范（reduced-motion
硬规则）、降级语义、禁链纪律（含注释也扫）、SaaS 复刻约定。每条标注
源码 文件:行号。8081 lab 侧代码零改动。验证：check-progress-docs.sh 通过。
未 commit。

---

## Archive: QRE-WORKER-RUNNER (A3：worker 执行端闭环——取消传播/两步回传/产物清单/env 新名)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

runner.py +collect_result_files（sha256 清单、20MB 上限、幂等覆盖）；
daemon.py 取消传播（心跳见 cancel_requested → fail(canceled) + 丢弃结果，
引擎单体不可中途杀的取舍已注释）+ 两步回传（QRE_WORKER_UPLOAD_FILES
默认关）+ claim 长轮询；client.py +upload_files（multipart）/upload_fn 注入
/env 新名优先（QRE_SAAS_BASE_URL 等）；python -m quant_research_engine.worker
入口。服务端顺带修：fail canceled 终态、meta 对 completed 幂等。测试 +4，
worker+saas 55 passed。未 commit。下一步 A4：本地双进程真实端到端
（saas app + daemon 真引擎 smoke job 跑通）。

---

## Archive: QRE-JOB-API (A2：Flask 侧 job API 按 17 号协议改造——claim 长轮询/心跳迁移/两步 result/fail 分类/取消/幂等/惰性回收)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

按 docs/agent/17_JOB_PROTOCOL.md 改造 gui/saas/app.py 过渡版（不另起炉灶）。
schema 幂等迁移（jobs 加 8 列 + 列改名 + 状态枚举 done→completed，旧库升级
实测通过；坑：先 DROP 旧 CHECK 再 UPDATE）。端点：worker claim（长轮询
30s/空响应 200+null/SKIP LOCKED）/heartbeat（progress+message，首跳
leased→running，带 cancel_requested）/result/meta→files（upload_token+
sha256，SAAS_UPLOAD_DIR 落盘）/fail（error_class 分类）；用户
POST/GET /api/jobs、POST /api/jobs/<id>/cancel（queued 直消/执行中置标记/
终态 409）。惰性租约回收（无后台线程）+ 硬超时 expired。/api/saas/* 别名
兼容；worker/client.py 与 saas 模板同步。测试 test_gui_saas.py +11
（TestProtocolA2），全量见 05。未 commit。遗留：claim capabilities 过滤、
parent_job_id 派生 full、文件分块续传（见 05 条目）。

---

## Archive: QRE-BATCH-STREAMING-EMPTYCSV (流式批量回测空 CSV 崩溃修复：EmptyDataError 容忍)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

run 20260914T125635220084（5 年全市场）死于聚合阶段 "No columns to parse
from file"：无交易个股的空 DataFrame（无列）落盘为无表头空文件，磁盘代理
read_csv 读回抛错（非流式路径空 DataFrame 一直在内存所以从不触发）。
修复仅 streaming_batch.py 一处：`_DiskBackedSingleResult._read` 捕获
pd.errors.EmptyDataError 返回空 DataFrame（读侧容忍，字节兼容既有产物）。
测试 +1（空结果个股全链路 write_batch_result 不炸）。失败 run 产物不可信
（共享 output_dir 已被后续 run 部分覆盖且 run_manifest 缺失），建议重跑。
未 commit。前一任务 QRE-BATCH-STREAMING（见下档）。

---

## Archive: QRE-BATCH-STREAMING (批量回测内存峰值控制：流式分块，OOM 7.7G → 实测 299MB@500只×2年)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

OOM 根因（profiling 实锤）：装配器一次性加载全池 frame（500×2y 即 691MB RSS，
5000×5y 膨胀至 7.7G）。修复：新 `portfolio/streaming_batch.py` 流式分块
（QRE_BATCH_CHUNK_SIZE 默认 250；块内跑既有 BatchBacktestEngine → 逐股落盘
→ `_DiskBackedSingleResult` 磁盘懒加载代理 → 释放），gui/engine.py 与
apps/cli.py 的 batch 路径在 >250 只或全市场时走流式，小样本不变；产物格式
零变化（500×2y 产物逐位一致）。tests/test_streaming_batch.py +2，全量
2071+4 绿。未重启 qre-gui-lab（进行中的全市场 run 不动），改动下次 run 生效。
未 commit。前一任务 QRE-LAB-UI-LANDING（见下档）。

---

## Archive: QRE-LAB-UI-LANDING (设计稿 synthesis.html 视觉层与已批准结构调整原位落地 8081 lab 版)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

规范来源 docs/agent/12_UI_STYLE_GUIDE.md；性能依据 13_UI_PERF_NOTES.md。
8080 管理台零改动（diff 只含 lab_* 模板 / gui/lab_result.py / lab 测试 /
新增 lab-theme.css + lab-ui.js + lab_symbols.html）。

- 主题抽到 static/lab-theme.css（tokens/字体/动效/组件类，仅 lab 模板 link），
  交互组件抽到 static/lab-ui.js（PCB 排线 / 日历 / 流水线步骤态）。
- lab.html：三入口并列卡+PCB；预览栏（#strategy-yaml 迁至参数区后为唯一真相源，
  pv-params-line 参数合并行、复制按钮）；param-sname 公共策略 ID（applyNameToYaml
  提交时写入 name，用户手改后不再自动覆盖）；LabUI.attachCalendar 日历（最大可选
  = /api/admin/refresh state.last_data_date，禁未来函数）；唯一「运行回测」流水线
  ①/api/validate（先验 ID 合法字符）→②saveToSandbox+smoke+waitForCheck→③/api/run
  沿用原 payload 与 >3000 只护栏，后端零改动；各入口旧最终按钮（btn-save-smoke/
  wz-save-smoke/wz-fill-editor/btn-validate/btn-run）删除，startBacktest 保留未用。
  记录表加「股票数量」列（原有标的数更名）+ 状态徽章 + 删除改 #run-del-mask 二次
  确认弹层（/api/lab/runs/<id>/delete 不变）。
- lab_result.py：build_lab_chart_data 新增 fees_summary（round_trips.csv 费用列
  全量聚合；缺文件/缺列返回 None 前端整块隐藏）；新路由 /lab/runs/<run_id>/symbols。
  worker 复用该函数（SaaS job chart_data 随之带 fees_summary，纯增量键无回归）。
- lab_result.html：顺序 概述→收益曲线→box-fees 磨损→FRM→归因 treemap→big-link
  个股明细入口；dataZoom 区间卡 rAF 节流；配色换淡紫规范。
- lab_symbols.html（新）：A 层聚合成全量个股表，排序/搜索/完整代码回车直跳。
- lab_symbol.html：顺序 概述→收益曲线（区间卡五卡+滑块 rAF）→box-wear 磨损（该股
  orders/trades 聚合）→K线→交易明细→下单记录→失败订单；配色同步。
- 术语纪律：沙箱/晋升仍禁；「冒烟测试：单股票 × 短期区间」为用户本轮批准文案，
  test_gui_lab 去术语断言已放行「冒烟」一词。
- 测试：test_gui_lab.py / test_gui_lab_result.py 更新 + 3 新用例；lab 65 全绿；
  全量 pytest tests/ -q → 2067 passed + 4 skipped（基线 2065+4，净增 2）。
- 验证：sudo systemctl restart qre-gui-lab 后 /、/lab/runs/<id>(+symbols+symbol)、
  两个静态文件、chart-data 全 200；fees_summary 真值已对账。
- 未 commit。前一任务 QRE-WORKER-ARTIFACT-PERSIST（见 05_PROGRESS）。

## 遗留风险

- 浏览器观感未截图实测（无头环境）：PCB 排线/日历弹层/流水线动画建议人工开 8081 过一遍。
- 流水线第②步 smoke 用策略默认标的（saveToSandbox/smoke 语义），第③步才应用参数区
  区间/标的——与母板 SAAS-011 原流程语义一致，未改。
- 预览栏未做行号/语法高亮（设计稿有）；落地为纯 textarea + 参数合并行，后续可补。

---

<details><summary>历史交接存档</summary>

# Task Handoff

## Task ID

QRE-WORKER-ARTIFACT-PERSIST (缺陷修复：SaaS Worker 回测产物拷回持久存储，/tmp 沙箱丢失导致详情页全空)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

worker/runner.py：execute_job 在 run_backtest 返回后（成功/失败都执行）
调新 `_persist_artifacts`——/tmp 沙箱 output_dir 整体 copytree 到
RUNS_DIR/<run_id>/artifacts/（旧副本先清），record 的 artifacts map 绝对
路径与 output_dir 改写指向持久副本并重写 status.json；/tmp 原件保留。
非沙箱路径不受影响。测试 tests/test_worker.py +2（持久副本存在+路径
改写+删沙箱后 loader 可用+重跑先清后拷；fixture 补 RUNS_DIR 隔离）。
未 commit。前一任务 QRE-SAAS-012（标的范围富化，见下档）。

---

## Archive: QRE-SAAS-012 (8081 标的范围富化：申万行业/东财·同花顺概念/聚类池/通用行业 七组归类)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

新 `gui/universe.py`（只读：list_universes 七组 + universe_members 解析
codes）；lab.py 挂 8081 专属 /api/lab/universes[/members]（_cached TTL，
8080 不挂）；lab.html 标的范围原位改三选单选（全部 A 股/板块概念可搜索
下拉+成员数提示/自定义代码），提交前解析为 codes 传既有 /api/run，
引擎零改动；>3000 只或全市场 confirm 护栏。真库验收：七组数据齐全
（sw1 电子 618、ths CPO 98 等），members 解析正确。测试 +4（20 总），
全量 2063+4 绿。未 commit。遗留：用户 8081 验收；部署 ECS 时 universe
数据源在 Worker 侧（本地大库）直接可用，云端不落明细的设计不变。

---

## Archive: QRE-SAAS-011 (lab 页面原位减法：删「新增因子」tab + 一键回测流程后台化 + 导航清理)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

用户批评 QRE-SAAS-010 重做模板（「我说过在原页面的基础上进行更改」）；
纠偏：lab*.py 冻结解除，8081 lab 页面原位减法。改动：lab.html 删因子
tab（按钮/面板/TAB3 JS 全块）+ 缺因子改弹窗（POST /api/lab/factor-requests
JSONL 落 outputs/factor_requests.jsonl，TODO(M4) 迁云）+ 「存入沙箱+冒烟」
两按钮统一为「开始回测」（自动 smoke→轮询→通过自动 promote 全量回测，
失败显示人话）+ 可见文案去术语（沙箱/冒烟/晋升 → 我的策略/验证/发布）；
base.html nav 改 block（8080 默认不变），lab 三模板覆盖去 /admin 链接。
gui/lab.py 加 factor-requests 路由。saas/templates（SAAS-010）废弃保留
备查。8080 未动、引擎/worker/security 未动。验收：8081 restart 后首页
200、无禁词/无 admin 链接、/api/lab/runs 200、申请落盘实测。测试
test_gui_lab.py 更新 +1（17 总），lab 相关 107 passed，全量回归见 05。
遗留：用户 8081 验收新首页；ECS 部署；factor_requests 迁云。

---

## Archive: QRE-SAAS-010 (SaaS 前端以 lab 观感重做 + 流程后台化；SAAS-009 方向修正落实)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

用户 2026-09-07：SaaS 前端以验收过的 lab 页面为蓝本做减法移植
（SAAS-009：自研模板验收不通过）。模板全部重写（gui/saas/templates/，
lab*.py 只读未动）：base.html 换 lab 风 CSS 全套；new.html 两 tab +
策略代码预览（高级）折叠 + 单一「开始回测」（后台静默 smoke→通过自动
提交 full→跳结果页，零「沙箱/晋升/试算」字样，缺因子弹窗保留）；
dashboard 过滤内部 smoke job、无管理面入口；job.html 结果页对齐
lab_result.html（指标卡/meta chips/基准切换+滑块+回撤副图/归因 treemap
三 tab+排行表+下钻静态明细）。保留 SAAS-009 防刷新环修复（bypass 注入
模板，requireLogin 跳过）。CR-0004 追加用户分层构想（仅文档）；
03_ROADMAP 加 Milestone 11。测试 27 passed（+4：新断言 + 零术语词表），
全量 2058+4 绿。8081 lab 未动。未 commit。遗留：用户 8081 观感验收、
ECS 部署（M4）、个股详情页（后续）。

---

## Archive: QRE-SAAS-008 (8081 重定位为 SaaS staging：qre-gui-lab 切换为 SaaS 应用 + 本地 Worker 常驻)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

用户 2026-09-07 决策：8081 = SaaS staging（预发），ECS = 生产；流程约定
「改动 → 8081 验证 → 用户验收 → 部署 ECS」（已记入 11_AGENT_STATE）。
lab*.py 一行未动，8080 未碰。变更：`qre saas` CLI 子命令；saas app 加
SAAS_STUB_ECHO=1 开关（auth/code 响应带 dev_code，生产严禁）；8081 服务
qre-gui-lab（沿用服务名）ExecStart 切换为 qre saas，env 走
.env.saas-staging（0600，gitignore 已覆盖）；新系统服务 qre-saas-worker
（轮询 8081/5s/只读大库账号）已 enable --now。repo 侧新增
deploy/saas/qre-saas-staging.service 与 qre-saas-worker.service。
端到端已验证（dev_code 登录→smoke→worker done 65s，8080 无恙）。
测试 +2，全量 2054 passed + 4 skipped 零回归。未 commit。
遗留：ECS 部署（M4：OSS/备案/生产 env）；8080 因子审核界面（SAAS-007 后续）。
用户使用说明见 05_PROGRESS.md QRE-SAAS-008 条目与本文件下方。

### 使用说明（staging 日常）
- **免登录**（2026-09-07 用户决策，SAAS_AUTH_BYPASS=1）：直接打开
  http://<本机>:8081/saas/ 即可用；/saas/login 自动跳工作台。
  所有操作归属默认用户 staging@local。生产 ECS 保持验证码登录
  （bypass 严禁开启）。
- 任务进度：http://<本机>:8081/saas/ 自动刷新。
- 服务状态：systemctl status qre-gui-lab（SaaS 应用）/
  qre-saas-worker（Worker）；日志 journalctl -u qre-saas-worker -f。
- 改了代码要验收：sudo systemctl restart qre-gui-lab（worker 按需）。

---

## Archive: QRE-SAAS-007 (SaaS 因子治理：缺因子申请人工审核通道 + 页面链接清理)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

用户新规：用户对因子零增/改/读操作；缺因子引导换策略 + 可申请入库
（运营按热度人工审核离线计算）。判断：saas 无独立因子浏览入口（快速
向导的因子下拉=构建策略必要交互，保留）；四模板本就无 /admin·8080/
8081·factor-admin·factor-create 链接（已加参数化断言固化）。实现：
cloud_schema.sql +factor_requests 表（幂等）；POST/GET
/api/saas/factor-requests（24h 同集合去重 409、用户隔离）；new.html 缺
因子模态框（missing_factors 触发，「换个策略」/「提交因子需求」→
已提交）；dashboard.html 底部折叠「我的因子申请」状态列表。未 commit、
未动 8080/8081/lab*.py、未改 NL 编译器。测试 +10（API 4 + 禁链·元素 6），
test_gui_saas_pages.py 21 总。遗留：8080 管理台审核界面（后续任务）。
前一任务 QRE-SAAS-004（四功能前端 + 归因打通，见下档）。

---

## Archive: QRE-SAAS-004 (CR-0004 M1：SaaS 四功能前端——登录/工作台/新建回测/结果页)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

全部在 `gui/saas/` 内：templates/{base,login,dashboard,new,job}.html +
saas/app.py 挂 4 个页面路由与 2 个 API。vanilla JS 无框架（同 admin.html
风格），echarts 复用 gui/static/echarts.min.js（saas app static_folder 指向
共享目录，不双份）。页面：/saas/login（验证码两步、token localStorage、
登录即注册）；/saas/（任务列表+状态徽章+每 5s 自刷+失败原因）；
/saas/new（NL tab：示例 chips→POST /api/saas/nl/compile→YAML 可编辑；
向导 tab：/api/saas/factors 二级下拉+出入场阈值+高级选项折叠；强制先
smoke 试算通过才允许提交 full）；/saas/jobs/<id>（指标卡+净值 vs 基准+
回撤图，数据全来自 result.chart_data，5s 轮询，下载按钮 artifacts 空隐藏
TODO(M4)）。API：/api/saas/nl/compile 直接调既有 compile_nl（含
factor_correction 纠错层，LLM key 服务端 env）；/api/saas/factors 直接调
factor_wizard.build_factor_groups；GET /api/saas/jobs/<id> 收紧为登录+属主
校验（他人 404）；列表加 data_until。未 commit、未动 lab*.py/8080。
测试 tests/test_gui_saas_pages.py +11（页面 200/关键元素/echarts 静态/
NL 与因子路由 401·400·200·503/groups 结构）；既有 saas/worker 测试补
鉴权头。全量回归见 05。遗留：下载按钮接 OSS（M4）、真实浏览器观感
走查。注：归因热力已同日补齐（见 05 QRE-SAAS-004 补条目）——runner
chart_data 补 tag_analysis（trim：板块聚合全量+个股 TOP/BOTTOM 各 50），
job.html 加行业 treemap + 板块下钻 + 个股贡献榜。
另：同日完成 QRE-SAAS-M4-DRYRUN 真机闭环演练（详见 05 顶部条目）——
SaaS app + Worker 本地同机全链路真实跑通（真实 DeepSeek NL 编译 +
smoke/full 两 job done + 归因数据齐全），修复 yaml_guard experiment 键
白名单漏项（NL 产物含 market_profile/frequency 会被误杀）+ StubSender
SAAS_STUB_LOG 落盘开关。结论：达到「备案下来即可部署」的代码状态。

---

## Archive: QRE-SAAS-005 (CR-0004 M2：NL 生成代码沙箱加固——表达式 AST 白名单 + Docker 隔离执行器)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

威胁模型：NL 写策略=声明式 YAML 无代码执行，但信号表达式求值器
（evaluation/signals.py）允许任意 getattr/方法调用（注入面）；NL 写因子
生成 Python 源码在 indicators_tushare subprocess 执行（唯一真执行点，
已有 AST 白名单但无执行隔离）。实现（全新文件，引擎零改动）：
①`security/yaml_guard.py`——validate_expression AST 白名单
（禁裸调用/裸属性/下划线标识符/字符串常量/下标等，方法链白名单 30 个）
+ validate_strategy_yaml 严格 schema（节/键白名单、类型、因子引用标识符
+schema 白名单防 SQL 注入）；接线 worker runner.execute_job 执行前强制，
不过 → job failed。②`worker/sandbox.py`——run_sandboxed（禁网/512m/
1cpu/100 pids/只读根/nobody/120s 强杀按名 kill/输出限 1MB），docker 前缀
可注入（SANDBOX_DOCKER_SUDO）。③deploy/saas/sandbox.Dockerfile
（python:3.12-slim+pandas/numpy/pandas_ta，本次未实机构建，测试用
python:3.12-slim 直跑）。未 commit、未动 lab*.py/8080、未碰
factor_correction.py。测试 tests/test_security_sandbox.py 34 passed
（schema 正反例 + 真容器禁网/内存/超时/只读 6 条）。遗留：因子冒烟
沙箱化接入 factor-create 流程（禁网下数据须预导出挂载，M4 时定）、
沙箱镜像实机构建、SaaS 前端入口挂 yaml_guard（8081 裁剪切片）。

---

## Archive: QRE-SAAS-M3 (CR-0004 M3：Worker 客户端本体——出站轮询云端任务、本地跑回测、结果回传)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

新 `src/quant_research_engine/worker/` 包（client.py / runner.py /
daemon.py）+ `apps/cli.py` 新增 `qre worker` 子命令（纯追加，与
gui/barometer 同模式）+ `deploy/saas/qre-worker.service`（user 级模板，
注释含安装命令，未安装）。lab*.py / 8080 零改动，未 commit、未重启服务。
①client.py CloudClient：stdlib urllib（venv 无 requests），超时 30s +
指数退避重试（仅传输错误/5xx，最多 3 次，4xx 抛 CloudError）；env
SAAS_CLOUD_URL/SAAS_WORKER_TOKEN/SAAS_WORKER_ID；request_fn 注入点供测试
直连 saas app test_client。②runner.py execute_job 复用既有链路不 fork：
`gui.engine.run_backtest`（同 8081 批量回测入口）；smoke=既有 precheck
（20 股+180 天），full=全量；summary=extract_run_summary、
chart_data=lab_result.build_lab_chart_data；artifacts=[] TODO(M4) OSS；
data_until=净值曲线末日。③daemon.py：轮询 lease（默认 15s）→ 执行 +
心跳线程（默认 60s）→ done/failed 回传；异常全兜底不死；SIGTERM 等手头
任务完成再退（TimeoutStopSec=900 兜底）。本地大库：引擎数据层全 SELECT
只读（已核查 data/postgres/assembler/portfolio/risk_report，写点均为本地
文件），QRE_MARKET_DB_URL 注入 qre_worker_ro 只读账号即可，零改造。
测试 tests/test_worker.py 10 passed：端到端 done 闭环（mock 引擎层 +
真实 lab_result 组装）、daemon 单轮/空轮、失败回队→耗尽、心跳线程、
重试/放弃/4xx 不重试/错 token、CLI 注册。tests/test_gui_*.py+test_cli.py
909 passed 零回归。遗留：OSS 产物上传（M4）、沙箱加固（SAAS-005）、
真实云端联调（M4 部署后）、systemd 实机安装。

---

## Archive: QRE-SAAS-006 (CR-0004 M2：SaaS 登录鉴权——验证码登录 + Bearer session + 限流/配额，替换 X-User-Id 占位)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

全部改动限于 `gui/saas/app.py`、`deploy/saas/cloud_schema.sql`、
`tests/test_gui_saas.py`；lab*.py / 8080 零改动，未 commit、未重启服务。
①发送层可插拔（SAAS_AUTH_CHANNEL）：email=默认（smtplib STARTTLS 10s
超时，SAAS_SMTP_* 配置）；sms=占位抛「短信通道未开通」；stub=测试通道
记录到 app.extensions['sent_codes']。②新路由：POST /api/saas/auth/code
（6 位码、5 分钟、sha256(code:target:salt) 落 sms_codes、发送失败 502、
不暴露注册态；限流：同 target 60s、同 IP 10 次/小时，内存计数重启清零）、
POST /api/saas/auth/login（compare_digest 校验最新未用未过期码→一次性
used→无用户自动注册 email/phone 按 @ 判定→sessions 表 30 天 token）、
GET /api/saas/me。③jobs 用户侧路由切 Bearer token；X-User-Id 保留为
SAAS_DEV_AUTH=1 dev 后门（默认关）。④配额：当日任务数（含 smoke）>=
quota_daily → 429。⑤schema 幂等迁移：users+email（部分唯一索引）/
phone 可空、sms_codes+channel（phone 列实存 target，注释说明）、
新增 sessions 表；已实测连 apply 两次幂等。worker token 鉴权不动。
测试 22 passed（+11：全流程/错码/过期/复用/限流两档/502/无 token/
dev 后门开关/配额）；tests/test_gui_*.py 子集 584 passed 零回归。
遗留：图形验证码（TODO 注释，内测省略）、Worker 客户端（M3）、
8081 前端四功能 UI、生产 SAAS_AUTH_SALT/SAAS_SMTP_* 配置。

---

## Archive: QRE-SAAS-001/002 (CR-0004 8081 SaaS MVP M1 切片：云小库 schema + 云侧任务队列协议 + QRE-SAAS-004 骨架 app)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

全部为新文件，既有 8080/8081 路由与冻结 lab*.py 零改动、未 git commit、
未重启任何服务、未碰沙箱。①QRE-SAAS-001：`deploy/saas/cloud_schema.sql`
五表（users/sms_codes/strategies/jobs/results）幂等可 apply（前置已验证）。
②QRE-SAAS-002 + SAAS-004 骨架：新 `src/quant_research_engine/gui/saas/`
（__init__.py + app.py），`create_saas_app()` 独立 Flask app，路由全挂
`/api/saas/`：用户侧 POST /api/saas/jobs（yaml+params+kind=smoke|full，
X-User-Id 占位鉴权、用户不存在自动建行 phone=pending_<id>，登录为
QRE-SAAS-006）、GET /api/saas/jobs[/<id>]（状态/error/done 时 result
摘要，列表 50 倒序）；Worker 侧 POST /api/saas/worker/jobs/lease
（X-Worker-Token 校验 env SAAS_WORKER_TOKEN，未配置 503；事务内
SELECT ... FOR UPDATE SKIP LOCKED 取最旧 queued 或 lease 过期且
attempts<max_attempts 重排 → attempts+1/leased/15min 租约/leased_by，
返回含 strategy yaml+params）、.../heartbeat（顺延 15min 校验 leased_by）、
.../result（done 写 results ON CONFLICT(job_id) 幂等 + job done；
failed 则 attempts 耗尽置 failed 否则清租回 queued）。DB 走 env
SAAS_DB_URL，SQLAlchemy text() 全参数化，驱动复用项目既有 psycopg3
（postgresql+psycopg:///）。测试 tests/test_gui_saas.py +11（真实本地
PG 临时库：psql 以 van 经 unix socket 建/销库 + apply schema + 每用例
TRUNCATE）：全生命周期、lease 过期重排、attempts 耗尽置 failed、token
错 401、token 未配置 503、用户隔离、他人心跳/回传 409。新测试 11
passed；全量 `pytest tests/ --ignore=tests/test_gui_saas.py` →
1963 passed + 4 skipped 零回归。遗留：Worker 客户端本体（M3）、登录
鉴权（QRE-SAAS-006）、8081 前端四功能裁剪 UI。

---

## Archive: QRE-NL-FACTOR-AUTOCORRECT-001 (NL 编译链路因子名自动纠错层：存在性校验 + 保守自动替换 + 候选提示 + prompt 注入真实目录)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

痛点（05 已记录）：DeepSeek 编造库中不存在的因子列名（rsi14/MACD 等），
NL 编译产出 YAML 因因子缺失而失败，用户只见红色报错。本任务在
引擎/编译器侧（8080/8081 共用，8081 gui/lab*.py 页面仍冻结）落地：
①新 `gui/factor_correction.py` 纯函数层——`auto_fix_column`（保守：
归一化等价 rsi14→rsi_14 / 唯一距离 1 且次优差距 ≥3 / 唯一前缀，
其余一律不动给候选）、`suggest_similar_columns`（归一化编辑距离
Top-5）、`correct_factor_fields`（同表候选优先，同表空则跨标准因子表
兜底，列名对表写错直接换表）、`COMMON_FACTOR_TARGETS` 常用清单、
中文提示格式化。②`gui/nl_compiler.compile_nl`：missing_factors 判定前
先纠错——全部纠正成功则重写 YAML 正常返回（warnings 标注「已自动纠正
X→Y」，响应带 corrections）；仍有未解决项则照旧入补因子队列，error 从
「编译失败」改为 actionable 提示（每因子 Top-5 候选 + 常用因子清单），
响应带 suggestions。③prompt 注入：build_system_prompt 追加「严禁编造
因子名」硬约束 + COMMON_FACTOR_TARGETS 常用已落库列。④
strategy_lab_routes 手工 YAML 通道（/api/strategies/create mode=manual）
同样先纠错再入队，8080/8081 共享生效。测试 +17
（tests/test_gui_factor_correction.py：编造名纠错/精确匹配不动/无匹配
给候选/歧义前缀不纠正/prompt 注入/compile_nl 集成），全量 1960
passed + 4 skipped（1943 + 17）。未 git commit。

---

## Archive: QRE-GUI-POOL-MOM-006 (「聚类动量」页 v5 榜单可读性：横向滚动 + 首列 sticky + 精简列开关 + 详情面板上移)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

用户反馈：concept 榜单 17+ 列横向溢出挤压、点池名后详情在页面最底部
需长滚。修复（admin.html + style.css，pool_momentum.py 零改动）：
①momTable 包 .mom-scroll 横向滚动容器 + 首列池名 sticky（热力行首列
background:inherit，行仅 heat 非空才输出 style）；②默认精简列（池名/
股票数/当前窗口 fwd/速度/加速度/共振/回避徽章/事后×3），扩展列标
mom-col-x + .mom-compact 隐藏，「#btn-mom-cols 展开更多列」开关切全量
列（colspan 随视图 concept 9/20、state 13/24）；③删除底部
data-section="mom-detail" 折叠区，新 #mom-detail-panel 固定在
#mom-summary 之下、榜单之上（标题 + #mom-detail-close 关闭按钮 +
scrollIntoView，点其他池原地替换）；④成员明细包 .mom-members-scroll
限高 420px 内部滚动（表头 sticky 沿用全局规则）。测试 +2（78 总：
v5 模板标记 + CSS 断言），全量 1942 passed + 4 skipped。qre-gui 已重启
active；curl /admin 200 含新标记、overview（真库 2026-09-03：concept
1066/state 14）与 detail API 200。未 git commit。

---

## Archive: QRE-GUI-POOL-MOM-005 (「聚类动量」页 v4 底部减速回避名单：⚠ 回避徽标 + 顶部回避卡 + 声明卡补句)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

依据 M7 全历史结论（fwd_ret_3 最弱 Bottom10 未来 3-5 日继续跑输约
0.2%/日，NW t=−3.86，FDR q=0.001；顶部信号全部无效）：纯函数
compute_bottom_avoid（组内 fwd_ret_3 最低 10 个标 avoid，None 与
n_stocks<10 剔除）+ avoid_list 摘要；overview payload 加 avoid/
avoid_bottom_n/avoid_min_stocks，历史回看按选中日截面保持 point-in-time；
榜单行加「⚠ 回避」徽章（title 注明依据）、顶部 #mom-avoid 汇总卡
（点击跳详情）、声明卡补「顶部无选股价值，主要价值=底部回避名单」。
测试 +11（76 总），全量 1940 passed + 4 skipped。qre-gui 已重启
active；真库 2026-08-31 concept 回避名单居首「申万L3:疫苗」−5.73%。
未 git commit。

---

## Archive: QRE-GUI-POOL-MOM-004 (「聚类动量」页 v3 历史回看：日期选择器 + 事后验证列 + 验证摘要条)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

overview 加 trade_date 参与 fwd 可选日期列表（下拉切换 point-in-time 榜单）；
纯函数 compute_post_returns（post_w = T 后 w 日 fwd_ret 复利，不足窗口→NULL
未满窗口）加「事后3/5/20日」三个可排序列；纯函数 accel_top_summary（加速度
Top10 post_5 均值/中位/胜率 vs 全体，按 pool_type 各一行）渲染摘要条；
detail 加 end_date、members 传选中日期。测试 +11（65 总），全量 1929
passed + 4 skipped。qre-gui 已重启 active；真库：2025-09-05 concept 加速度
Top10 post_5 +0.19% vs 全体 +0.88%（该日无超额，如实呈现）。未 git commit。

---

## Archive: QRE-GUI-POOL-MOM-003 (「聚类动量」页升级 M7 v2 前瞻口径：fwd_ret 主口径 + 事件池统计)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

M7 v2 新列（fwd_ret/fwd_ret_3/5/20/50/next_premium/survive_3/5/win_rate_1）
接入 8080 聚类动量页：速度/加速度/热力/共振全部切 fwd 口径
（compute_acceleration/compute_heat 加 metric 参、resonance 判 fwd），
回看 ret_w 降级对照列；overview 默认展示最近 fwd 已补齐日 + fwd_lag
红色提示（末日 NULL=正常 T+1 滞后）；state 分区 artifact 池加事件 4 列
（has_event 行级标记，对标同花顺涨停复盘）；详情主线 fwd、回看浅色辅线；
声明卡改写。测试 +9（54 总），全量 1918 passed + 4 skipped。qre-gui 已
重启 active；真库实测榜单日 2026-08-31，concept fwd_ret_3 榜首
「昨日打二板以上表现」+15.38%。未 git commit，等用户审批。

---

## Archive: QRE-GUI-POOL-MOM-002 (「聚类动量」页三项优化：池内个股明细 / 表头排序 / 行热力色阶)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

①新 API /api/admin/pool-momentum/members（pool_type/pool_key/trade_date，
后者缺省=最新）：成员 concept=cluster.company_tags 快照、state=当日
daily_tags；`compute_member_metrics` 纯函数即时算 stock_daily（51 日窗口，
复权/vwap/均量比口径与 M7 管线逐位一致——华为概念成员等权 ret_3 与池表值
完全相等、有效成员 770==n_stocks）；名称 reference.stock_basic 降级可选。
②主榜单全部数值列+成员表全列点击排序（▼/▲，None 恒末位，前端
momGenericSort / Python 侧同口径 sort_rows）。③行热力：compute_heat
（ret_w 截面分位 heat∈[-1,1]，红涨绿跌）随窗口切换重算；「长弱短升」
改左侧绿边+加粗避免与热力背景冲突。测试 +21（45 总），全量 1909 passed
+ 4 skipped。qre-gui 已重启 active，curl 实测全 200。未 git commit。

---

## Archive: QRE-GUI-POOL-MOM-001 (8080 管理台新增「聚类动量因子研究」tab：cluster-ashare M7 池动量管线只读展示)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

用户直接指派 demo 只读页。新 `gui/pool_momentum.py`（market_risk.py 同款
只读数据层：_store/_cached TTL 300s/自降级）只读 `cluster.pool_momentum_daily`；
纯逻辑（rank_desc 竞争排名 / compute_acceleration 速度=ret_50 排名·
加速度=ret_50 排名−ret_3 排名·长弱短升=速度后半区且短窗前 10% /
resonance_flag 价量三同正 / sort_by_acceleration）零 DB 可测。
app.py +/api/admin/pool-momentum 与 /api/admin/pool-momentum/detail；
admin.html +「聚类动量」tab（偏差声明卡：concept 池当前快照前视偏差
demo 接受、state 池 point-in-time 无偏差；窗口 3/5/20/50 切换；concept/
state 两榜单含 4 窗 ret + 4 窗 vwap_ret + vol_chg + 速度/短窗排名/加速度/
共振标记；长弱短升高亮；点击池名看 250 日 7 序列 inline SVG，复用
riskSvgLine，零新前端框架）；style.css 纯追加。8081 零改动。
测试 +24（tests/test_gui_pool_momentum.py）；全量 1888 passed + 4 skipped。
qre-gui 已重启 active，/admin 200、两 API 真库实测正常
（2026-09-01：concept 1066 / state 14）。未 git commit，等用户审批。

---

## Archive: QRE-GUI-LAB-RESULT-030 (B 层关键词换代：jieba 碎片词 → 东财+同花顺概念板块成分；8080 总览加「概念标签源」卡片)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

跨仓任务（cluster-ashare 改造 + 本仓消费/展示）：①cluster-ashare 新
`src/tags_lb_concept.py`（东财 akshare + 同花顺自带分页抓取双源采集，
layer='B' source='em_concept'/'ths_concept'，upsert 幂等 + 失败板块
extra_passes 补抓），`scripts/drop_lb_jieba.py` 删除旧 NLP B 层
（97,838 行 + 5,206 字典行，已执行），`tags_lb.py` 标 DEPRECATED，
`run_mvp1 build-tags` 周更接线（deploy 注释同步）。②本仓 admin.py 新
`overview_concept_tags`（B 层 source 分布，自降级），app.py 总览 payload
加 concept_tags，admin.html 加「概念标签源（B 层）」卡片。③8081 归因端
零改动验证：tag-analysis B 层已显示真概念词（华为概念/CPO概念/PCB 等）。
测试：本仓 1840 passed + 4 skipped（+7）；cluster-ashare 204 passed（+12）。
遗留：东财接口当日长时段断连，504 板块入库 290，网络恢复后重跑幂等补齐
（方法见 cluster-ashare README 已知限制）。

---

## Archive: QRE-GUI-LAB-PORT-017 (回测台新端口移植：新增策略 + 回测管理两页面 → 独立 Flask 应用 @8081)

## Current Status

DONE (implementation; awaiting user-approved git finalization)

## Task Note

纯移植，零优化/美化/功能增删。新 `gui/strategy_lab_routes.py`::
`register_strategy_lab_routes(app)` 共享注册（create_app 尾部调用，
路由表与 git HEAD 逐条相等 59/59）；新 `gui/lab.py`（create_lab_app /
launch_lab_gui）+ `templates/lab.html`（「新增策略」自 index.html
strategy tab、「回测管理」自 admin.html onboard tab 脚本精确切片，
含排序 JS/搜索/toggle/删除/gate 徽标，附 /runs 页面）。CLI：
`qre gui --lab`（默认 8081，--port 优先）；`qre gui` 不变。systemd：
`deploy/hardened/qre-gui-lab.service`（端口 8081、
SyslogIdentifier=qre-gui-lab）已 sudo 安装 enable --now
（enabled/active）。测试 `tests/test_gui_lab.py` +12；全量
`uv run pytest -q` → 1807 passed + 4 skipped（基线 1795 + 12）。
冒烟：8081 / 双 tab、/api/admin/refresh stopped 118/118（与 8080
一致）、/admin/strategy/<id> 200；8080 / 与 /admin 200。两个 service
均已重启。无 CR（纯移植无设计决策）。未 commit。详见
09_CODING_HANDOFF.md 顶部、05_PROGRESS.md 顶部。
上一任务：QRE-GUI-SORT-016 / QRE-GUI-DERIV-FRESH-015（见 05/09）。

---

## Archive: QRE-DERIV-ADAPTER-013 (衍生品数据适配层：yc_curve/cb/opt 三个只读 loader + 示例管道，CR D1.5/D2.2/D3.2)

## Task Note

新 `src/quant_research_engine/data/derivatives.py`（只读适配层，QRE 唯一读
derivatives schema 的代码）：`load_zero_curve`（yc_curve 即期 8 节点，
yield%÷100 视为年复利→连续复利近似披露；当日无数据取 ≤trade_date 最近日，
`latest_curve_date` 披露实际日期）、`load_cb_terms`/`cb_cashflows`/
`cb_bond_floor`（现金流近似：常数票息/期限取整付息网格/面值到期无赎回
溢价/利差默认 100bp → convertible_bond_floor + cb_daily.bond_value 对比）、
`load_option_chain`（settle JOIN opt_basic，T=actual/365，r=0.25y 节点，
逐合约 implied_vol，平值隐波断言 (1%,150%)）。已知缺口：库内无 ETF 日线
（510050.SH 不在 stock_daily/index_daily），标的价缺失时须传
`underlying_price`，示例脚本用平值 put-call parity 反推（披露）。
示例 `scripts/derivatives_adapter_smoke.py` + 测试
`tests/test_data_derivatives.py` 15 个（纯函数 11 + DB 冒烟 4 无库 skip）。
冒烟 2026-08-21：曲线 1.164%–2.110%；5 只存续转债债底 99.14–101.74 vs
bond_value 105.4–111.2（差异主因到期赎回溢价未含，可解释已披露 CR §11）；
50ETF 平值 K=3.0 call/put IV 13.67%。全量 1795 绿 + 4 skipped
（基线 1784 + 11 净增）。未 commit、未重启 qre-gui。详见
09_CODING_HANDOFF.md 顶部、05_PROGRESS.md 顶部、CR §11。
上一任务：QRE-GUI-DERIV-CARD-012 / QRE-RISK-GUIDE-011（见 05/09）。

---

# Task Handoff (archive: QRE-RISK-BAROMETER-M3-010)

## Task ID

QRE-RISK-BAROMETER-M3-010 (大盘/板块风险风向标 M3：日更 timer 接入 + GUI 风向标页 + 阈值首轮校准观察)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

M3（CR 末阶段，CR 状态改「✅ M1–M3 已完成」）：deploy/hardened/
qre-barometer.{service,timer}（Mon..Fri 18:30、Persistent、hardened 护栏、
默认最近交易日单日模式，未 sudo）；`qre barometer` CLI；admin TIMER_UNITS
+ install_hint + daily_jobs PIPELINES 登记；/admin 新「大盘风险」tab——
新 `gui/market_risk.py::market_risk_overview`（只读 market_risk.daily、
_cached 300s、分区降级）+ 路由 /api/admin/market-risk + 仪表盘红黄绿灯/
五序列 inline SVG/行业+动态簇热力表/预警双判据详情（复用现有样式，零新
前端框架）；阈值首轮校准观察入 06（red 11/1850=0.59% 全为已知风险事件，
初值保留）。真库冒烟 ok（2026-08-20 总分 63.3 green）。1778 tests green
（+14）。未 commit、未重启 qre-gui、未装 timer（sudo 留主代理/用户）。
细节见 `09_CODING_HANDOFF.md` 顶部。上一任务：QRE-RISK-BAROMETER-M2-009
（M2 装配+回填，1764 green，b0713d7）。

# Task Handoff (archive: QRE-RISK-BAROMETER-M2-009, 风向标 M2 数据装配与回填)

## Task ID

QRE-RISK-BAROMETER-M2-009 (大盘/板块风险风向标 M2：数据装配 + 历史回填 + market_risk_daily 产出)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

M2 在 M1（commit 64addd7，1754 绿）上落地：新 `risk/barometer_job.py`
（risk 包唯一读写 DB 层，业务表只读）——pct_chg/100 收益面板 +
total_mv 市值 + stock_basic.industry 行业 + cluster.daily_tags 当日簇
（<5 跳过）→ M1 纯函数 → 独立 schema `market_risk.daily` 表
（PK (trade_date, scope)，ON CONFLICT 幂等 upsert）+ JSON 产物
outputs/market_risk/<date>.json；年分块 + 312 交易日 buffer。真实回填
2019-01-02→2026-08-20 完成：220,034 行 / 1,850 日 × 120 scope，~21min。
方向性验证全过：2020-02-03 red（突破 85.2% P100）、2024-02 微盘连续 red
（总分 P99–100）、常态 green；全样本 red 11 天均为已知风险事件。
簇分数 M2 不算（成员逐日变动，披露）。1764 tests green（+10）。
未 commit、未重启 qre-gui。细节见 `09_CODING_HANDOFF.md` 顶部。
上一任务：QRE-RISK-BAROMETER-M1-008（M1 纯函数内核，1754 green，已提交 64addd7）。

# Task Handoff (archive: QRE-RISK-BAROMETER-M1-008, 风向标 M1 纯函数内核)

## Task ID

QRE-RISK-BAROMETER-M1-008 (大盘/板块风险风向标 M1：cross_section + barometer 纯函数内核)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

M1 在 R7（1724 绿）上落地（依据已批准 CR
`docs/frm/CR_2026-08-23_market_risk_barometer.md` §5 M1 阶段）：新
`risk/cross_section.py`（纯函数零 DB、向量化——EWMA 方差面板与单列口径
atol 1e-15 一致、截面波动率中位/90 分位、等权/市值加权离散度、滚动 60 日
平均两两相关等权 + w_i·w_j 偶权近似、VaR 突破计数/占比严格 r<−VaR 同
HIT 口径、cross_sectional_summary 一把梭 σ forecast shift(1) 防前视）；
新 `risk/barometer.py`（组合法封装 100% 复用 volatility/tail 出 EWMA σ
与 VaR/ES 95/99、252 日滚动分位分数 warmup 降级 None、红/黄/绿预警
双判据、build_barometer 全市场+板块统一 dict、分组映射调用方传入不感知
来源）；`risk/constants.py` 加 BAROMETER_CORR_WINDOW=60 /
BAROMETER_SCORE_WINDOW=252 / ALERT_CORR_LOOKBACK=20 / ALERT_CORR_JUMP
=0.10 / ALERT_BREACH_RATIO_MAX=0.03 / BREACH_CONFIDENCE=0.99 /
CROSS_SECTION_SIGMA_QUANTILE=0.90 全回显。1754 tests green（+30：
cross_section 17 + barometer 13）。未 commit、未重启 qre-gui（用户约束）。
细节见 `09_CODING_HANDOFF.md` 顶部。上一任务：QRE-RISK-PORTFOLIO-007
（R7 组合层汇总，1724 green，待审批）。

# Task Handoff (archive: QRE-RISK-PORTFOLIO-007, R7 组合层汇总)

## Task ID

QRE-RISK-PORTFOLIO-007 (FRM 风险管理模块 R7：组合层汇总 + risk_report 扩展 + GUI 卡片 + 可选闸扩展)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

R7 在 R6（期权内核 + DGV-VaR，1696 绿）上落地组合层与集成（依据已批准 CR
`docs/frm/CR_2026-08-23_risk_derivatives_extension.md` R7 阶段，CR 状态已改
「R5–R7 已完成」）：新 `risk/portfolio.py`（纯函数零 DB，
`summarize_mixed_portfolio`——股票腿沿用 R1–R4 收益序列法
performance_summary + EWMA VaR/ES 参照、债券/转债腿 DV01 可加/D·C 市值
加权 + 可选 KR01 按节点加总、期权腿组合 Greeks 加权求和、config 显式给
dgv.spot_shock_sd 才计算 DGV-VaR；仅股票输入退化为仅 equity 节）；
`risk/report.py` config 显式传入非空 bond_positions/option_positions/bond_kr01
才追加 `portfolio` 节（meta.sections 回显）+ markdown 渲染「组合与衍生品风险」；
GUI `_risk_display` + run_detail.html 追加「衍生品风险（组合层）」卡片
（有节才显示）；`risk/constants.py` 加 GATE_DV01_MAX/GATE_GREEKS_MAX
（默认 None=不启用），`evaluate_gate_risk` 启用时追加组合 DV01/Greeks 限额
判据，默认关闭时返回与 R4 逐键一致。1724 tests green（+28：portfolio 14 +
report 7 + gui 7）。默认 run 产物零变化，老格式 report 三处（markdown/GUI/
闸）健壮性专项测试覆盖。未 commit、未重启 qre-gui（用户约束）。细节见
`09_CODING_HANDOFF.md` 顶部。上一任务：QRE-RISK-OPTIONS-006（R6 期权内核，
1696 green，待审批）。

# Task Handoff (archive: QRE-RISK-OPTIONS-006, R6 期权内核 + DGV-VaR)

## Task ID

QRE-RISK-OPTIONS-006 (FRM 风险管理模块 R6：期权计算内核 + DGV-VaR)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

R6 在 R5（commit 5472832）上落地期权内核与 DGV-VaR 适配器（依据已批准
CR `docs/frm/CR_2026-08-23_risk_derivatives_extension.md` R6 阶段，纯函数
零 DB 零行情）：新增 `risk/options.py`（BSM 式 15.6–15.9 无股息/q/离散
股息 S₀−D、Black's 式 15.12/15.13、隐波 brentq（IV_BRACKET）、CRR
式 14.4–14.7 欧式+美式含 q、第一层 delta、美式 Greeks 数值差分、
Greeks 全组 Table 16.2 含 q 版与期货期权版 rho=−f·T、组合 Greeks
加权求和）与 `risk/derivatives_var.py`（ΔV ≈ Δ·δS+½Γ(δS)²+vega·δσ、
非中心卡方累积量解析矩、正态/Cornish-Fisher 分位 VaR、VaR 序列对接
backtest_var.backtest_var_summary 复用 HIT/LR）；`risk/constants.py`
追加 IV_BRACKET/DEFAULT_TREE_STEPS=50/GREEK_SHOCK_*，全部结果 dict
回显。教材数值全复现：BSM 例 d1=0.2001/c=8.3069/p=7.9715+parity、
隐波 7.00→25.14%、美式 put 节点值 3.058/0.494/5.699（欧式 2.838）+
收敛 3.082/3.067/3.059/3.055（参数 S=29,K=30,r=3%,σ=25%,T=1 经教材
原文 p193 核对）、PDE 恒等式 1e-10、纯 gamma 解析二阶矩 Var=½Γ²sS⁴、
CF-VaR 对 MC rel 5%、VaR 序列回测违约率 ≈1% 不拒绝。1696 tests
green（+39）。既有 risk 模块零行为改动。未 commit、未重启 qre-gui
（用户约束）。细节见 `09_CODING_HANDOFF.md` 顶部。上一任务：
QRE-RISK-RATES-005（R5 利率与债券内核，1657 green，待审批）。

# Task Handoff (archive: QRE-RISK-RATES-005, R5 利率与债券内核)

## Task ID

QRE-RISK-RATES-005 (FRM 风险管理模块 R5：利率与债券计算内核)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

R5 在 R1–R4 已完成的 risk 包上落地利率与债券计算内核（依据已批准 CR
`docs/frm/CR_2026-08-23_risk_derivatives_extension.md` R5 阶段，纯函数
零 DB 零行情）：新增 `risk/rates.py`（式 16.1–16.5 复利换算、PV/FV、
spot↔折现因子、书4 Ch9 附息债 bootstrap 零息曲线、线性/对数线性插值、
远期利率连续式与式 10.5、par yield 式 16.7/10.4）与 `risk/bonds.py`
（YTM brentq、actual/actual 与 30/360 应计利息、式 12.6 久期凸性、
式 12.1/12.3 effective duration/convexity、DV01 与 D↔DV01 换算、
组合聚合与 DV01 对冲配比、式 12.4 平行移动二阶近似、书4 Ch13 KR01
含 ΣKR01=DV01 自检、书3 Ch16/17 转债债底折现与 spread duration）；
`risk/constants.py` 追加集中参数（day count/插值/key rate 节点/Δr bp/
YTM bracket，全部结果 dict 回显）；`pyproject.toml` 补 scipy 显式依赖。
教材数值全复现：bootstrap d=0.991909/0.980944/0.969406/0.956909、
par yield 2.2103%、平坦曲线年金解析解 P/D/C、DV01↔D 自洽、
ΣKR01=DV01、+100bp 二阶近似 vs 重定价 rel 1.9e-5。1657 tests green
（+52）。既有 risk 模块零行为改动。未 commit、未重启 qre-gui（用户
约束）。细节见 `09_CODING_HANDOFF.md` 顶部。上一任务：
QRE-RISK-GATE-004（R4 晋升闸风险判据，1605 green，待审批）。

# Task Handoff (archive: QRE-RISK-GATE-004, R4 晋升闸风险判据)

## Task ID

QRE-RISK-GATE-004 (FRM 风险管理模块 R4：晋升全量回测闸加入风险判据)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

R4 在 R3（risk_report.json 随 completed run 自动生成）上给晋升全量回测闸
（QRE-GUI-PROMO-GATE-001，commit cfb860d）加风险维度：`risk/constants.py`
集中阈值（`GATE_ES99_MAX=0.03`、`GATE_VAR_CONFIDENCE=0.99`）；
`gui/risk_report.py::evaluate_gate_risk(run_id)` 读该 run 的
risk_report.json——99% ES（历史模拟日收益口径）> 3% 或 99% 覆盖率
Kupiec LR `reject_5pct` → `risk.status=warning`；report 缺失/损坏 →
unavailable 不阻断；`strategy_create.finalize_promotion_gate` 写 gate json
新 `risk` 节，主判据照旧；`refresh_registry.gate_blocks_daily` 扩展为
failed 或 risk=warning 且非 forced 即阻止日更（force 通道照评估不阻断）；
admin.html 闸列 warning 追加「⚠ 风险警示」徽标（tooltip ES99 + VaR 回测
结论）+ style.css `.gate-risk`。1605 tests green（+6 净增：四情形 + force
覆盖 + 徽标渲染）。存量 gate json 无 risk 节行为不变。未 commit、未重启
qre-gui（用户约束）。细节见 `09_CODING_HANDOFF.md` 顶部。上一任务：
QRE-RISK-INTEGRATION-003（R3 集成，1599 green，commit 6852eaa）。

# Task Handoff (archive: QRE-RISK-CORE-002, R2 VaR 回测/压力测试/Bootstrap)

## Task ID

QRE-RISK-CORE-002 (FRM 风险管理模块 R2：VaR 回测 + 压力测试 + Bootstrap 推断)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

R2 在 R1（commit 96db59d）上落地三模块 + 报告扩展，公式以 FRM 知识摘要
为准：`backtest_var.py`（书2 Ch6：HIT 序列、覆盖率 Bernoulli LR + 精确
二项、独立性 Christoffersen 转移矩阵 LR——摘要未点名，注释标注出处
差异、多重检验假阳性 1−(1−α)ⁿ、backtest_var_summary 统一 dict）；
`stress.py`（书4 Ch8：A 股四历史情景库、回放=累计损失/峰谷/Peak/VaR +
相关性崩溃提示、reverse stress β 穿透反查市场冲击分位/σ 倍数）；
`inference.py`（书2 Ch13：arch CircularBlockBootstrap 块长 √n 给年化
收益/夏普/最大回撤算置信区间 + iid 对照 + MC 标准误 σ/√b）；`report.py`
升 R2（var_backtest 默认开用 EWMA μ=0 VaR、stress/bootstrap config 可选
开启）。46 个新测试全为已知答案核对（LR 手算 4.13085、转移计数手算、
情景回放手算 −0.119179/0.05/2.5、reverse β=2 穿透、bootstrap 固定 seed
CI 含真值 + MC 标准误核对、AR(1) 下 iid 低估 CBB）。1578 tests green
（+46 净增）。未 commit、未重启 qre-gui（用户约束）。细节见
`09_CODING_HANDOFF.md` 顶部。上一任务：QRE-RISK-CORE-001（R1 核心包，
1532 green，commit 96db59d）。

# Task Handoff (archive)

## Task ID

QRE-GUI-CREATE-GAPS-001 (新增策略/因子闭环四缺口)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

GUI「新增策略/新增因子」全链路四缺口补齐：①策略冒烟状态闭环——
engine._execute_and_finalize 终态钩子回写 `<name>.smoke.json`
（completed/failed + 关键指标 + finished_at，原子写），run 标记改由
run_backtest(mark=...) 预合并，list_sandbox 自愈滞留 running；前端沙箱列表
三色渲染 + 失败原因摘要 + 轮询刷新。②晋升状态闸——promote /
promote_factor 加 `force`，sidecar 非 completed → 409 smoke_not_passed，
force=true 管理员通道响应注明。③因子冒烟 120s 同步阻塞改异步——
start_smoke_job 复用 daily_jobs.start_script_job（lock_key=factor-smoke:<name>），
POST 即返 job_id + GET /api/factor-create/smoke/<job_id> 轮询 + 前端轮询，
120s 超时与 JSON 解析口径不变。④删 style.css .p3c-hidden 死代码。
1437 tests green（+20 净增）。未重启 qre-gui（用户约束），真实 E2E 待重启。
细节见 `09_CODING_HANDOFF.md` 顶部。

# Task Handoff (archive)

## Task ID

QRE-M5C-MINED-FACTOR-STRAT-001 (M5c：因子工厂 Top3 因子 → QRE 正式策略闭环验证)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

cluster-ashare M5c 联动任务：cluster.mined_factors Top3（MF_001/002/003）
转译为 cs07a/b/c（strategies/catalog/cross_sectional/），经沙箱→冒烟→晋升→
全市场近 1 年回测（批次 b21f1008ec98）→ report-audit 全通过。
截面分位语义由 cluster-ashare 物化表 cluster.mined_factor_flags 承载，
QRE 零代码改动。回测结论：近 1 年未复现 M3b 超额（超额 -11.1~-11.6%），
建议三因子转「衰减观察」——状态调整与是否 commit 均待用户审批。
细节见 `09_CODING_HANDOFF.md` 顶部。

## Task ID

QRE-STRATEGY-FIT-ANALYSIS-001 (M10.1, CR-0003 F3 phase 1)

## Current Status

DONE (implementation; review PASS in `10_REVIEW_REPORT.md`; awaiting user-approved git finalization)

## Task Note

This handoff now covers QRE-CONTINUOUS-REFRESH-001 (M10.3). Summary: watermark-gated continuous refresh — `orchestration/refresh.py` + `scripts/refresh_batch.py` (check-only/force/rolling window), per-strategy delta report with manifest/audit parity, systemd user units documented (not installed); small-sample e2e passed; no full-scale execution per standing instruction.

## Current Owner

KIMI_CODE

## Problem Summary

The quick batch (106 strategies × 5,292 symbols × 2024) ranks strategies only by market-wide returns, which buries strategies with strong class-specific edge (user's example: 3% market-wide / 12% best-class). This slice adds the strategy-fit analysis layer: winner-stock enrichment across board/industry/cap/liquidity classes, noise filtering, and multiple-testing-adjusted rankings — reading existing batch artifacts only, no new backtest runs (user instruction 2026-07-19).

## Implementation Summary

Planning only so far (per approved roadmap order M9.1b → M10.1 → M10.2 → M10.3):

1. New `analysis/strategy_fit.py`: batch loading, read-only metadata join (class columns are absent from batch summary.csv — documented gap), configurable noise filters (min trades / min class size / NaN), **significance-tier winner selection** (exact binomial test on per-symbol win rate vs p=0.5 at 90%/99%/99.9% + magnitude gates — user refinement replacing top-10%), strategy-level meta-test vs false-positive expectation, hypergeometric enrichment (pure Python), BH-FDR adjustment, `class_edge` flagging.
2. `scripts/strategy_fit_report.py` command writing summary/classes/markdown report + `report_manifest.json` (new kind, `qre report-audit`-compatible).
3. Runner `--metadata-columns` passthrough so future batches embed class columns (optional for v1).
4. v1 explicitly excludes time-window stability (needs a per-symbol monthly-returns artifact — follow-up v1.1 recorded in CR-0003).

Previous task `QRE-VECTORIZED-ENGINE-001` (M9.1b) finalized in commit `c86441b` (42.8× speedup, metric-identical).

## Standing User Instructions

- No full-scale backtest runs until the core engine work is mostly complete (2026-07-19). Small-sample-first (R-QRE-009) applies to the future full-history (M9.4) runs.
- This slice complies: it executes zero backtests (reads existing CSV/JSON artifacts + one read-only metadata query).

## Hard Constraints

- No new dependencies; pure Python statistics (hypergeometric via `math.comb`, BH-FDR).
- Deterministic outputs; manifest audit parity (R-QRE-007); read-only DB access only (R-QRE-005).

## Validation Evidence

```bash
uv run pytest -q → 1045 passed
real batch: 106 analyzed / 5 skipped; metadata 5,256 symbols
qre report-audit outputs/strategy_fit/f365c8a07b33/report_manifest.json --require-match → status=ok, 0 issues
```

</details>


## 2026-10-24 当前交接

FRM 间歇缺失已修复：根因是 result/files 20MB 上限按文件名字典序挤掉 risk_report.json；现已给 FRM 最高回传优先级并补回归测试。job58/66/74/78 云端报告已回填，58/66 使用收益修正后的净值重算。后续重点为既定待办：统一无权页、Web 文案精简、NL 编译加固等。

## 2026-10-27 当前交接：游戏终端修复 + M10.4 首片

- Night Mode、重播边界、因子呈现合同、341 列中文名、SSH 加固五项已获用户明确验收通过；不再列为待验收。
- 《我不是股神》由 DeepSeek 在当前 `src/quant_research_engine/game/` 基线完成修复：定位游戏 OHLC 前复权而因子为后复权口径，价格型因子按 `value / qfq_anchor` 对齐，非价格因子不换算；界面重做为主 K 线/成交量/MACD/RSI 一体化终端，右侧集中回合、委托、账户与成交。主 Agent 重跑游戏专项 `28 passed`，`http://127.0.0.1:8092/game` HTTP 200，并已查看桌面/移动截图。**待用户试玩验收，未部署 ECS、未 commit/push。** 上游 `ema_250` 在 2026-10-12…2026-10-26 尚有 11 点独立重算不一致（max_abs=0.287911），未掩盖、未全库重算。
- M10.4 ML 聚类首个分析切片由 Step 5 完成并经主 Agent 复核：新增 `analysis/ml_cluster.py`、`scripts/strategy_fit_ml_report.py` 与测试；DBSCAN + noise=-1，保留 M10.1 的 90/99/99.9 tier 和超额门控，sklearn 惰性导入。`strategy_fit_ml_cluster_manifest` 已登记 `ReportManifest`，真实产物内容校验 `issues=[]`。
- 真实只读产物：`outputs/strategy_fit_ml/f365c8a07b33/`；默认 eps=1.0 下 81 策略为 41 insufficient、40 all_noise，未伪造聚类结论；Step 5 的 eps=2.0 敏感性试运行有 5 策略成簇，说明结果对参数敏感。全程未跑新回测。
- 验证：ML 影子环境相关 `158 passed`；主环境相关 `469 passed, 14 skipped`；游戏 `28 passed`；`git diff --check` clean。全仓最新结果为 `2902 passed, 20 skipped, 1 failed`，唯一失败是 `test_showcase_roller.py::TestParams::test_build_roll_params_holding_override` 仍读取已按用户批准删除的外部 `qre-outputs/.../strategy.yaml`，不是本轮 ML/游戏断言失败，后续应把该测试改为自包含夹具。
- 下一步：用户试玩游戏；M10.4 的 UI/元数据扩展另行立项；主线下一项为 P2 会员分层、付费权益与微信信号推送，先对齐颗粒度再实施。

## 2026-10-27 工程收口 + M10.4 敏感性交接

- 用户选定本周主线：工程收口 + ML 工具化。DeepSeek 实施，Kimi 复核，未部署 ECS、未 commit/push、未碰游戏。
- 全仓唯一已知红灯已修复：`test_build_roll_params_holding_override` 原依赖已批准删除的外部 run YAML，现改为模块内最小 YAML + `tmp_path`，断言语义未弱化。
- M10.4 新增可选 `--eps-grid`：默认关闭时主产物与 manifest 合同不变；开启后输出 `ml_cluster_sensitivity.csv`、`ml_cluster_sensitivity_strategies.csv`、`ml_cluster_sensitivity.json`，不覆盖主产物，不登记进主 manifest。
- 真实只读敏感性：eps=1.0 → 0 成簇/490 noise；eps=1.5 → 2 成簇/5 簇/451 noise；eps=2.0 → 5 成簇/12 簇/396 noise。默认保守结论对参数敏感，后续 UI 必须标注筛查证据。
- 验证：`tests/test_showcase_roller.py` 14 passed/1 skipped；全量 `2906 passed, 24 skipped, 4 warnings`；ML 影子环境相关 `165 passed`；`git diff --check` clean。
- 遗留：41/81 策略显著股票 < 5，任何 eps 都 insufficient；网格只改善参数敏感性可见性，不改变样本不足事实。

## 2026-10-27 经典策略 FRM 日收益分布修复交接

- 根因：SaaS `risk-analysis` 端点只转 risk_report 视图，未生成直方图所需日收益序列；8081 有该逻辑，SaaS 漏接。生产 job 58/66 修复前 `has_report=true` 但响应无 `histogram`。
- 修复：新增 `daily_returns_from_cumret()` / `histogram_from_cumret()`，SaaS 端点用 `chart_data.cumret` 差分还原日收益；不用 `total_equity.pct_change`，不误用 per-symbol 曲线。
- 验证：相关 189 passed；全量 `2909 passed, 24 skipped, 4 warnings`；ECS 已部署，job 58/66 直方图 40 箱、点数 = n_obs。
- 状态：已部署待用户验收，未 commit/push。

## 2026-10-27 TradingView 化 Spike 交接

- DeepSeek 完成共享图表内核选型 Spike，生产代码零改动；CR：`docs/agent/change_requests/CR-2026-10-27_tv_chart_core_spike.md`。
- 推荐 A（增强 ECharts）做第一阶段主力，B（Lightweight Charts 5.2.1）仅在 `symbol.html` K 线区受控试点，C 自研不进第一阶段。
- 实测：4000 点重播 A rAF 40–41ms/帧，B 17.5–17.9ms/帧；375 下 B 无横向溢出。B 的 attribution 合规是硬阻塞。
- 下一项待用户批准：A 路先修 ResizeObserver + 重播增量更新；B 路是否并行试点由用户决定。

## 2026-10-27 A 路图表修复交接

- DeepSeek 完成 A 路两个痛点修复，Kimi 复核并部署 ECS；未 commit/push。
- 改动：`symbol.html` 单例 ResizeObserver + 当前实例 resize；`replay.js` 可见窗口裁剪（默认 240 点）+ 事件窗口过滤 + resize 归属解绑。
- 测试：新增 5 例；相关 127 passed；全量 2914 passed/24 skipped，另有 1 个 PG teardown 环境性 error，目标文件复跑 21 passed。
- 性能：4000 点重放同步每帧 39.1→9.5ms，rAF 45.8→16.8ms。
- 生产：qre-saas active，job58/static replay 200，生产 replay.js 含 `visibleWindow`。
- 待用户确认：重播曲线左端不再固定 0；`job.html` 旧 dispose resize 警告遗留。

## 2026-10-27 A 路遗留修补交接

- `job.html` resize 已加 dispose 守卫；重播策略/基准系列新增 `zeroBase`，左端回到 0，指标仍全量口径。
- 测试：相关 130 passed；全量 2917 passed/24 skipped。
- 生产已部署，`/saas/jobs/58` 200，生产 replay.js 含 `windowDisplayData`，job 页面含 dispose 守卫。未 commit/push。

## 2026-10-27 静态 K 线 TV 化首片交接

- DeepSeek 实施，Kimi 复核并部署；范围仅 `symbol.html` + 新测试。
- 交付：左侧工具栏、顶部 OHLC/因子信息区、右侧价格标尺、底部时间轴、缩放/重置、量/因子开关；因子合同与 Night Mode 不变。
- 测试：新增 10 例；相关 159 passed；全量 2927 passed/24 skipped。
- 生产：job58 个股页 200 且包含 `kline-tools`；未 commit/push。
- 遗留：重播界面未 TV 化；移动端信息密度仍高；面板全关的隐藏格分支未在浏览器触发。

## 2026-10-27 K 线重播 TV 化首片交接

- DeepSeek 实施，Kimi 复核并部署；范围仅 `symbol.html` + `replay.js` 最小可选透传 + 新测试。
- 重播布局复用静态 TV 规格：右侧标尺、底部时间轴、x 轴全联动；顶部信息区随当前帧更新 OHLC/量/涨跌/因子值。
- `replay.js` 仅新增可选 `yAxes[].position/formatter`、`opts.axisPointer`、`axisLabelIndex`；`job.html` 默认路径输出不变。
- 测试：新增 6 例；相关 141 passed；全量 `2936 passed, 24 skipped, 4 warnings`。
- 浏览器：`.tmp/replay-tv/` 33/33 通过，1280/375 已由主 Agent 目视确认。
- 生产：job58 个股页 200，`/static/replay.js` 含 `opts.axisPointer`。未 commit/push。
- 遗留：重播 tooltip 仍统一加 `%`；重播容器高度未与静态 460px 归一；375 信息区仍 ellipsis。

## 2026-10-27 重播遗留清理交接

- Step 5 实施，Kimi 复核并部署；范围仅 `replay.js` + `symbol.html` + 测试。
- tooltip：新增 `formatTooltipValue()`；K 线重播关闭统一 `%`，价格/因子按原值，成交量按万，candlestick 显示 OHLC；job 默认路径仍 `%`。
- 高度：静态/重播共用 `klineHeightForPanes()`。
- 375：`.kline-ohlc` 窄屏换行，不截断 OHLC/因子值。
- 测试：相关 120 passed；全量 `2946 passed, 24 skipped, 4 warnings`。
- 生产：job58/920832 200，replay.js 含 `formatTooltipValue`。未 commit/push。
- 遗留：`#kreplay-note` 旧灰字备注未清。

## 2026-10-27 重播灰字备注清理交接

- Step 5 实施，Kimi 复核并部署；`#kreplay-note` 动态段落删除，必要口径迁到 `#btn-kreplay` `data-tip`。
- 测试：相关 122 passed；全量 `2948 passed, 24 skipped, 4 warnings`。
- 生产：job58/920832 200，旧 note 0，按钮 data-tip 1。未 commit/push。

## 2026-10-27 历史旧个股详情按需刷新交接

- Step 5 实施，Kimi 复核并部署；新增 `factor_basis=qfq_anchor_v1` 标记，旧详情显示“刷新详情”，调用 `generate?refresh=1` 重算。
- 主 Agent 追加修正：showcase/分享只读详情 200 也返回 `readonly/readonly_kind`，前端只读视图不显示刷新入口。
- 测试：相关 263 passed；全量 `2956 passed, 24 skipped, 4 warnings`。
- 生产：job58/920832 200；showcase 详情返回 `readonly=true`；前端含只读刷新守卫。未 commit/push。

## 2026-10-27 K 线画线工具首片交接

- Step 5 实施，Kimi 复核并部署；范围仅 `symbol.html` + 测试。
- 新增趋势线/水平线/清除画线；像素坐标转真实日期价格，降级不造点；重播禁用画线。
- 测试：相关 131 passed；全量 `2961 passed, 24 skipped, 1 failed`（已知 timing flake，目标文件复跑 24 passed）。
- 生产：job58/920832 200，趋势/水平入口存在。未 commit/push。
- 遗留：画线不持久化；未跑浏览器实机。

## 2026-10-28 个股详情加载失败修复交接

- 根因：历史 gzip 产物因子序列含裸 `NaN`（PG 存 NaN 非 NULL），SaaS 读取出口 `_jsonable` 不过滤非有限浮点，Flask 写出非法 JSON，浏览器 `resp.json()` 抛 SyntaxError → 页面显示「加载失败，请稍后重试」。
- 修复：`lab_result.json_safe()` 成为唯一实现，lab 路由 / SaaS `_jsonable` / worker `_json_sanitize` 三处共用；`_fetch_factor_panels` 加 `math.isfinite` 过滤。
- 测试：相关 152 passed；全量 `2960 passed, 24 skipped`。
- 生产：ECS 已部署并验证通过（4 只原失败/正常样本 + 160 只严格 JSON 扫描 bad=0）。未 commit/push。
- 遗留：无。历史产物不重写（读取出口已覆盖）。

## 2026-10-28 job#78 个股详情刷新入口修复交接

- 根因：`showSymbolDetailRefresh()` 对 `Element.children`（HTMLCollection）调 `.some()`，浏览器抛 TypeError，被 catch 吞成「加载失败」。触发条件＝私人 job + 缺 `factor_basis` 的旧产物；showcase 只读路径被跳过，故此前只验只读页面未暴露。
- 附带修掉测试盲区：harness 的 `children` 改为 HTMLCollection 形态，此类 bug 以后可被测出。
- 测试：`test_gui_saas_pages.py` 94 passed；全量 `2960 passed, 24 skipped`。
- 生产：ECS 已部署，真实 DOM + 真实 job#78 产物端到端验证通过。未 commit/push。

## 2026-10-28 指标设置与面板管理交接

- A 路增量 append 经实测论证不做：单帧 setOption 2.03ms / p95 2.8ms，相对 16.7ms 预算余量 8×。
- 新增「指标」工具栏入口与模态面板：因子呈现方式集中切换、副图排序、单独收起、恢复默认。
- `factor-layout.js::plan()` 第三参 `paneOrder` 可选，缺省行为不变；静态图与重播共用同一顺序。
- 边界：只管理详情产物内已有因子；任意指标取数需另立项（ECS 无行情库）。
- 测试：相关 162 passed；全量 `2964 passed, 24 skipped`。
- 生产：ECS 已部署并真实浏览器验证通过。未 commit/push。

## 2026-10-28 B 路 LWC 试点阶段 0–2 交接

- attribution 决断：文本链接 + 品牌水印；LWC 5.2.1 vendored + LICENSE 随包；禁 CDN。
- `QRELwcAdapter` 纯函数适配层 + `renderKlineLwc()` + 引擎开关（默认 echarts，ECharts 路径保留作回滚）。
- API 三处实测校正已写入 23 号文档与 CR，后续实现不得再凭记忆。
- 阶段 3（重播 LWC adapter）未做；重播进入前销毁 LWC 实例。
- 测试：全量 `2972 passed, 24 skipped`；生产真实浏览器验证通过。未 commit/push。

## 2026-10-28 年化下限修复交接

- 根因：持仓不足一年时 `(1+收益)^(252/持仓日)` 属外推；920556.BJ 24 天 +945.61% → 5e12%。
- 修复：`LabUI.holdingAnnualized/holdingAnnualNote/ANNUAL_MIN_TRADING_DAYS` 单点实现，
  symbol/job 两模板共用；模板内自带公式已删除。
- 数据体检结论（未修）：坏 tick 全市场 79 行 / 26 只，全是 920xxx.BJ，2015-2017 集中。
- 测试：全量 `2975 passed, 24 skipped`；生产三例验证通过。未 commit/push。
- 待决：是否清洗 26 只坏 tick；是否排除 2015-2017 的 920xxx.BJ。

## 2026-10-28 使用说明侧边栏玻璃胶囊交接

- 全新功能：此前无当前项高亮、无 JS。新增 `static/help-nav.js`（导出 `window.QREHelpNav`，纯函数 + init，带 `typeof document` 守卫供 Node vm 测试）。
- 动画用 WAAPI 关键帧而非 transition（外层 linear，每帧自带 easing，避免二次平滑）；拉伸系数上限 18%，由位移距离驱动。
- `help.html` 加 `<span class="help-pill">` 与 `{% block scripts %}`；CSS 在 `lab-theme.css` 追加，夜间在 `night-mode.css` 末尾覆盖。
- 测试：`tests/test_saas_help_nav.py` 7 例；全量 `2988 passed, 24 skipped`。
- 生产已部署（MainPID 520962，回滚副本 `/tmp/qre-deploy-20261028T040519Z.bak`），真实浏览器验证通过。未 commit/push。

## 2026-10-28 全站卡片磨砂玻璃交接

- 新增 `static/card-fx.js`（单委托 pointermove + rAF，导出 `window.QRECardFx` 纯函数供 Node vm 测试）；`lab-theme.css` 追加玻璃/装饰层/光斑/倾斜规则；`night-mode.css` 追加暗色玻璃 token；`base.html` 加一行脚本引入。
- 测试 `tests/test_card_fx.py` 18 例；全量 `3006 passed, 24 skipped`；生产七页无头自验通过。CR：`CR-2026-10-28_card_frosted_glass.md`。未 commit/push。

## 2026-10-28 因子前复权锚点（600330 EMA 偏离）根因修复交接

- 根因三层：① 因子表 hfq vs K 线 qfq@K线末日 的固有口径差；② SaaS 优先下发
  worker gzip 快照且永不失效 → 1013 个存量产物全是旧口径；③
  `_latest_adj_factor` 取全局最新日，区间结束后再除权就除错倍数（"修了又坏"的真因）。
- 改动：`src/quant_research_engine/gui/lab_result.py`（`_latest_adj_factor` 加 `as_of`，
  调用点传 `dates[-1]`）、`src/quant_research_engine/gui/saas/app.py`（缺 `factor_basis`
  一律 `data = None` → 404 `can_generate`）、`tests/test_gui_lab_result.py`（新增
  `TestQfqAnchorDate` 2 例）、`tests/test_gui_saas.py`、`tests/test_saas_symbol_ux.py`、
  `tests/test_saas_result_help.py`（夹具补 `factor_basis`）。
- 存量补救：ECS 打包 1013 个陈旧产物 → 本地 rescale → 回传 install 成功；
  线上复扫 `total=1013 新口径=1013`。
- **未 commit/push**；ECS 部署待随本轮一起做（或已完成，见 11_AGENT_STATE）。
- 环境约束备忘：ECS 无行情库（不能重算因子，只能改快照）；本地 run 产物已清空
  （`outputs/gui-console/runs` 空，无 `status.json`）→ worker `_execute_symbol_detail`
  不可用，"刷新详情"按钮对存量 job 实际无效。

## 2026-10-28 K 线双引擎互斥交接

- 根因：`#chart-kline` 同一容器，ECharts 与 LWC 各自只清自己 DOM；`renderKlineLwc` 只调
  `lwcDispose()` 不清 ECharts → 切 TradingView 视图后双图叠加（实测 scrollHeight 400→800）。
- 修复：`klineDisposeEngines()` 双清 + 兜底清空容器，三个调用点（`renderKlineLwc`/`renderKline`/
  引擎开关）全改走它。
- 测试：`TestKlineEngineExclusive` 2 例（含 RED 验证）；四个 harness 抽取区扩展 + DOM 桩补齐；
  全量 `3011 passed, 24 skipped`。
- 真实浏览器复现旧 bug 并验证修复；已部署 ECS（MainPID 542952）。CR：`CR-2026-10-28_kline_engine_exclusive.md`。
- 未 commit/push。

## 2026-10-28 平均持股周期 + 风险调整收益交接

- 新增 `static/perf-metrics.js`（`QREPerfMetrics`）、`tests/test_perf_metrics.py`、
  `docs/agent/24_PERF_METRICS_CONTRACT.md`、CR。
- 改 `job.html` / `symbol.html`（各加一张持股周期卡 + 一个 `#ra-strip`；symbol 交易表加持股周期列）、
  `gui/engine.py::SUMMARY_METRIC_FIELDS`、`gui/lab_result.py` chart_data metrics。
- 基准规则：策略级 = 第一个 closes 非空的指数；个股级 = 区间买入持有该股（kline 收盘按 equity 日期对齐）。
- 测试 10 例（含 JS/Python 交叉验证 1e-9 + 两次 RED）；3 个 Node harness 补 `renderRiskAdjusted` 桩；
  `test_job_keeps_six_main_metric_cards` 按本意改写为 7 张。全量 `3018 passed, 24 skipped`。
- 已知限制：存量 job 交易数 >500 且 DB 无新键 → 平均持股周期显示「—」；新回测全部有值。
  存量 symbol 的持股周期与 α/β/IR 立即可用。
- 未 commit/push。

## 2026-10-28 LWC 图例开关修复交接

- 只改 `symbol.html::lwcRenderLegend`；ECharts 路径 / renderFactorChips / factor-layout.js /
  指标设置模态均未动。
- 两 bug：restore 态回读自身导致 `__vol__`/`__marks__` 死锁；图例从 overlays/panes 建导致
  隐藏组没有 pill。修复 = `restore` 参 + 点击实时读状态 + 图例改从 `plan.chips` 建。
- 测试 `TestLwcLegendToggle` 3 例（RED 验证通过）；`test_lwc_kline_adapter.py` 13 passed；
  全量 `3024 passed, 24 skipped`。真实浏览器端到端通过。CR 已建。
- 未 commit/push。

## 2026-10-28 小卡条 UI 统一交接

- 只改 `base.html` 一段 CSS + `test_perf_metrics.py` 四个源码合同例。
- 统一内容：六条小卡条同一套 flex 规则 + `--tint` 紫底；密集条 min 130px、简介/ra 条 min 250px。
- 效果：symbol 1440 呈 4+4+3 全紫底；job 指标条 7 卡一行；375px 正常换行；无半空行、无白底卡。
- 测试：`test_perf_metrics.py` 14 passed（RED 验证通过）；全量 `3028 passed, 24 skipped`。
- 真实浏览器端到端通过，截图 `.tmp/perf-browser/symbol-cards.png`。CR 已建。未 commit/push。

## 2026-10-29 小数据卡统一「白底紫框」交接

- 新增 `src/quant_research_engine/gui/static/card-class.css`（**这类卡的唯一样式权威**，
  在 lab/night 之后加载）；改 `base.html`（加 link + 删上轮紫底/flex 规则）、
  `job.html`、`symbol.html`（去 `wc()` 内联强制色 + 磨损条毛/净收益按盈亏上色 6 处）、
  `tests/test_perf_metrics.py`（`TestMetricStripStyleContract` 重写为 8 例）、CR 新建。
- 覆盖四类：指标条/简介条/区间条/风险调整收益条/重播条/交易磨损/风险分析（job+symbol 两页）。
- 规则：白底 `#fff` + 紫框 `var(--lav)`；中性值 `--lav-deep` 紫，盈亏 `--pos` 红 / `--neg` 绿；
  flex-wrap + flex-grow 每行填满；密集条 min 130px、简介/ra 条 min 250px。
- **未来改这类卡只改 card-class.css**；新增小卡条只把容器 ID 加进它的 flex 规则，
  不要再写 ID 级背景覆盖、不要内联强制色（测试会抓）。
- 测试 8 例 RED 验证两次；`test_perf_metrics.py` 18 passed；全量 `3032 passed, 24 skipped`。
- 真实浏览器六视口组合 + 磨损/风险条全通过，截图 `.tmp/perf-browser/symbol-cards.png`。
- 未 commit/push。

## 2026-10-29 小数据卡改磨砂玻璃交接

- 只改 `src/quant_research_engine/gui/static/card-class.css`（基类 + 磨损/风险收回规则）；
  token / night-mode / card-fx / 模板均未动。
- 规格：`--glass-bg` + `--glass-sheen` + `--glass-line` + `--card-radius`(24px) +
  `--glass-hi`/`--glass-shadow` + `backdrop-filter:blur(28px) saturate(140%)`
  （含 `-webkit-` 前缀）；**禁用 `background` 简写**。
- 设计意图本就是玻璃（night-mode 暗色玻璃名单与 card-fx 的 TILT_SEL 都早含 .metric-card），
  本轮只是把 CSS 补上。
- 测试 `test_all_cards_frosted_glass` 逐项断言；`test_perf_metrics.py` 18 passed；
  全量 `3032 passed, 24 skipped`。真实浏览器六组合 + 磨损/风险条全通过。
- 未 commit/push。

## 2026-10-29 平均持股周期成因提示 + 链路测试交接

- 改 `job.html` / `symbol.html`（tooltip 分「有值/无数据」两种文案）、
  `tests/test_gui_lab_result.py`（新增 chart_data metrics 链路测试）、
  `tests/test_gui_workbench.py`（扩展现金用例锁 SUMMARY_METRIC_FIELDS）、
  `tests/test_saas_static_kline_tv.py`（`_node` 改临时文件，修 ARG_MAX）、
  `.tmp/perf-browser/verify.py`（三路径断言）、CR 新建。
- 结论：存量 job 58/66/74/78 的平均持股周期只能显示「—」（无数据源可重算），
  新回测自动有值。tooltip 已写明成因。
- **注意 `node -e` 的单参数上限**：任何把整个模板嵌进 `-e` 的测试，模板涨到 ~120KB
  就会炸；一律写临时文件跑。已在本文件 `_node()` 修掉，其他文件的 `_node` 若也要嵌
  整模板需同样处理。
- 全量 `3033 passed, 24 skipped`。未 commit/push。

## 2026-10-29 压力测试轴标签修复交接

- 改 `src/quant_research_engine/gui/templates/lab_result.html`（8081）与
  `src/quant_research_engine/gui/saas/templates/job.html`（SaaS）两处 `renderRiskStress`：
  xAxis 加 `axisLabel:{interval:0, hideOverlap:false}` + 标签取 `description.split('：')[0]`；
  tooltip 改自定义 formatter 输出完整描述 + n_days + 两 series 百分比。
- 新增 `tests/test_gui_risk_report.py::TestStressAxisLabels` 3 例（RED 验证通过）。
- **教训（ECharts 通用坑）**：category 轴不配 `axisLabel.interval` 时默认 `'auto'`，
  标签测得重叠会隔一个藏一个——图表"少了数据"很可能只是轴标签被藏，先查 interval。
  本项目其它 category 轴图表（如归因 treemap 外的柱状图）若也有此风险应一并排查。
- 全量 `3036 passed, 24 skipped`。未 commit/push。

## 2026-10-29 regime 阈值 + DeepSeek UI/UX 派单交接

- 后端改 `risk/report.py`：regime 节加 `thresholds_annual`（年化波动率切点）。
  测试 56 passed；全量 3036 passed。
- DeepSeek 任务书：`change_requests/TASK-2026-10-29_deepseek_uiux.md`（三项 A/B/C）。
  Kimi 负责主线与 bug 检查，DeepSeek 专注 UI/UX；DeepSeek **不 commit/push**，完成后报 Kimi 复核。
- 未 commit/push。

## 2026-10-29 DeepSeek UI/UX 三项复核交接（子 agent 核验完成）

- A/C/B 三项实现主体已在 HEAD `bf71387`，本轮做独立核验 + 补缺口，不改实现方向。
- 补缺 1：`gui/templates/lab_result.html` 说明机制整块失效（`base.html` 不加载
  `lab-ui.js`，且 `volTxt` 是死变量、说明写成 `.opt` 灰字）→ 6 处补齐，浏览器 hover/focus
  tip-pop 均 `display:block`。
- 补缺 2：`saas/templates/job.html`、`symbol.html` 的基准按钮初态无 `aria-pressed`/`.active`
  （`syncButton` 在 `btns[code]` 注册前调用）→ 每页移 2 行，实测 `true/false` 且点击可反转。
- 全量 `3083 passed, 24 skipped, 0 failed`（153.72s）。`TestNoAdminLinks` 三条曾红，
  隔离 9 passed / 整文件 94 passed / 全量通过 ⇒ 顺序型 flake，与本轮改动无关。
- 未 commit/push、未部署 ECS（按派单约束）。
## 2026-10-29 DeepSeek UI 第 3 轮（全站字号 +2px / 间距扩大 / line-height 冻结）交接

- 任务书 `change_requests/TASK-2026-10-29_deepseek_ui_round3.md`；
  CR `change_requests/CR-2026-10-29_ui_round3_font_spacing.md`。
- 18 文件：`static/{lab-theme,card-class,night-mode}.css` + 11 个 SaaS 模板
  （`_records_body/_records_scripts/base/dashboard/help/job/new/profile/showcase/strategy/symbol`）
  + 4 个测试（`test_perf_metrics` / `test_saas_help_nav` / `test_saas_result_help` /
  `test_ui_dense_font_scale`，同步既有字号断言）。
- 字号：body 17→19、table 14→16、`.chart-title` 16.5→18.5、`.m-label` 14→16、
  `.m-value` 19/20→**21/22**、`.opt` 12.5→14.5，模板内联字号族全部 +2px。
- 间距：`.card` 26/28→30/32、`.chart-box` 22/24→26/28、`.metric-card` 16/18→20/22、
  `.metric-strip` gap/mb 14/22→18/28、`.tbl td` 10/12→14/14、`.page-head` 新增
  `margin-bottom:28px`。
- **line-height 一律保持原值**（值分布比对 `EQUIVALENT`，22 removed / 22 added 一致）。
- 本轮 4 项补修：① `base.html` 裸 `th,td{padding:8px}`→`13px 14px`；
  ② `job.html` brief-line margin 12/18→16/20（job 无 `.page-head` 包裹）；
  ③ `@media(max-width:400px)` 导航改单行横向滚动（修 375 视口 `doc=410` 横溢，
  6 项导航任何字号都放不下）；④ `verify.py` 四处断言口径修正（td 豁免
  muted/opt、删 pMB 断言、metric-strip 只取页级、404 白名单显式登记）。
- 验证：九页 × 1920/1440/375 × light/dark = **54 组合真实 Chromium 0 失败**
  （body 19 / table 16 / .chart-title 18.5 / .m-label 16 / .m-value 21 / 裁切 0 /
  横溢 0 / console.error+pageerror 0）；`node --check` 7 块 0 失败；
  全量 `uv run pytest tests/ -q` → **3205 passed, 34 skipped, 6 warnings in 164.09s**（exit 0）。
- 踩坑记录：验证服务必须带 `QRE_TEMPLATE_AUTORELOAD=1` 启动，否则
  `create_saas_app()` 只在进程启动时读模板、改完测到旧 HTML（本轮踩过一次，
  已按 PID 重启 8097 服务）。
- `12_UI_STYLE_GUIDE.md` **未改**：其记录的 body 17px / table 14px 等基线已过期，
  下一轮需同步。
- 提交状态：本 agent 未执行 commit/push/部署；但并行 TV R4 的收尾把本轮 18 文件
  一并带进了 `8789a15`（2026-10-29 13:04，含 `TV_ROUND4_*`、`AGENTS.md`、
  `deploy/saas/scan-macd-legacy-names.sh`、`tests/test_no_silent*`、`test_template_inline_js_syntax`），
  该提交已推送到 `origin/master`（本地与远端无差）。**ECS 未部署**。

## 2026-11-14 当前任务交接

1. 四缺陷修复已完成本地实现与小样本验证，详见 05/09/10 同日条目；不跑全量，等待部署验收与分批提交批准。
2. 抖音 100 股 5 年结果挂 uid=6：继续走浏览器提交生产 job + `assign_owner`，用户需先在 aguhuice.com 用 17157845743 短信登录，再恢复此步；不直接 INSERT 生产库。
3. Game T5 脱敏快照与 T2 Windows 六项测试入库为下一开发切片。
4. 清理仅限本轮死循环新增的临时垃圾和可再生缓存，保留 `.tmp/nl-batch-defects-verify/` 等被文档引用的证据。


## 2026-11-14 收尾状态

- NL 四缺陷与 Game T5/T2 均完成、测试通过并已部署 ECS；详见 05/09/10/46。
- 缓存清理完成，未发现可归属于死循环的新增业务垃圾；文档证据保留。
- 唯一仍阻塞的用户请求：抖音 100 股 5 年结果挂 uid=6，等用户在公网浏览器完成短信登录后恢复。
- 所有改动未 commit/push，后续按 NL、Game、其他历史任务分批提交，不能整体 add。


## 2026-11-14 抖音挂账号已完成

- 生产 job **358** 已 completed 并归 uid=6，用户可在公网回测记录查看。
- 过程中修复已有密码账号无法短信登录的问题，新增 `auth_mode=sms` 并部署；测试与结果详见 05/10。


## 2026-11-14 指标变体显示 bug 已修复

- 生产个股详情默认只显示策略主参数组；job 358 实测通过，其他参数仍可在指标设置里手动切换。
- 验证见 05/10 同日条目；未 commit/push，等用户验收。


## 2026-11-14 两项 UI 任务已部署

- 经典策略与个人中心表头排序已线上实测；经典表格另加内部滚动容器，修掉排序按钮引入的桌面横溢。
- unslop 已项目内安装并完成 quiet chrome；子代理平台鉴权失败，主 Agent 接管，证据与测试见 05/09/10。
- 未 commit/push，等用户验收后按本切片提交。


## 2026-11-14 分页与快照完成

- 经典列表 720px + 20 条/页已生产验收。
- 原始入口和输入已升级为任务级不可变快照，job 358 原始 NL 已恢复可见；后续新回测自动落快照。
- 未 commit/push；后台 unslop 子代理仍被平台鉴权阻塞。


## 2026-11-14 主 Agent unslop 第二轮完成

- login 营销 hero 已收敛为工作区，help 保持轻量；生产双视口通过。
- 当前未 commit/push；下一轮可连同经典分页、任务级输入快照一起提交。


## 2026-11-14 run_config 与聚类首切片完成

- run_config 已上生产；赢家 M10 适配器已用真实 100 股验证，支持每日增量。
- 下一步按既定顺序为 Game 真实快照复跑、SaaS 蓝图/鉴权部署与 average_price 输入补齐。


## 2026-11-14 Game 当前状态

- average_price 输入和审计已完成并部署。
- SaaS 蓝图阻塞于 Windows 最新代码未推送、ECS 无行情库；不以旧版或假数据冒充完成。


## 2026-11-14 快照裁定与 job 359 完成

- Windows 可复跑新快照；全集 typical/risk/liquidity 有值，EMA 暖机审计已修。
- job 359 全 A 全历史已完成，结果与 run_config 采样边界已核验。


## 2026-11-14 Game 暂时挂起

- 用户明确挂起《我不是股神》，当前阶段证据已同步 Windows；恢复时再完成最终复跑与 SaaS 蓝图。
- 主线候选：回测复现合同深化、持续策略更新与赢家聚类、ProfileShareJs 测试 harness、F-04 重任务串行护栏、EMA250 生成口径核查。
