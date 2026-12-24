# CR-2026-12-24 分钟级（1m）回测内测入公网、时间粒度显著区分与全站 unslop

> **【最高优先级覆盖说明 · 用户 2026-12-24 当日叫停真实分钟上线】**：用户明确“停停停停停，暂停分钟级别回测上公网的具体进程，当前我只是有这个意图……当前要你做的只是先做网站的 UI 和结构设计，让分钟回测和日线回测分开，让用户更易区分……当前分钟级别回测先留一个建设页面，而不真实上线”。
> 最终有效结果：① 本 CR 的分钟真实入队与 Worker 分钟分发**已全部关闭撤回**（`api_create_job` 对 `timeframe='1m'` 无条件直接返回 403 `minute_under_construction`（连误设 `QRE_MINUTE_BACKTEST_ENABLED=1` 也无效），`worker/runner.py` 分钟分支已移除并重启本机生产 Worker）；② 保留纯 UI 结构分离：新建策略页恢复纯日线（仅留指向专区链接），独立建设页 `GET /saas/minute`（`minute_roadmap.html`），「更多功能」下拉加「分钟回测（建设中）」；③ 全站与新页面 `saas-unslop.css` 与 unslop 改动**保留继续有效**。下文第 1~4 节中关于“分钟内测上线可提交”的内容仅作研发过程记录，**不再代表现网行为**；未经用户再次明确批准不得重新开放真实分钟提交。

## 用户指令
1. 下一阶段开始推进分钟级回测并并入公网；当前公网默认日线，未来加分钟与逐笔，UI 必须对日线/分钟/逐笔明显区分，且因计算量级不同区分要明显。
2. 对新页面做 UI 优化，并用 unslop 对所有页面去 AI 化。

## 1. 现状与绝不造假红线
- 本机 `public.stock_minute_1m` 为 Timescale hypertable（2009-01-05 → 最新实测 2026-12-08 15:00，分钟数据与日线独立更新，存在分钟库滞后于日线的情况）。
- 原引擎 `run_backtest` / `SingleSymbolVectorized` 的 `holding_days` 按 bar 序号相减，直接把分钟 bar 塞入会把「持仓 N 日」变成「持仓 N 根 bar」，且无法保证 A股 T+1 自然日锁仓。因此**新建独立的分钟信号与撮合内核**，绝不拿日线执行结果伪装成分钟结果。
- 实测还发现后复权尺度坑：累计复权因子会把茅台价格放大至上万元/股，导致 10 万元初始资金买不起一手 100 股（0 成交假象）。改为**前复权连续价（锚定窗口末根 bar 真实市价尺度）**记账，整手手数、最低佣金与印花税对应真实市价量级；并新增 `skipped_buys_cash` 指标显式展示因现金不足跳过的买入信号数，区分「没出信号」与「钱不够买一手」。

## 2. 分钟级参数、信号与撮合口径（一期内测显式固定）
- 时间粒度参数 `params.timeframe`：`1d`（默认，缺省即 1d，历史任务零影响）、`1m`（分钟内测）、`tick`（预留枚举，提交一律 400 `timeframe_not_open`）；其他如 `5m` 当前返回 400 `timeframe_invalid`，后续阶段再开。
- 分钟提交硬闸（在 `api_create_job` 共享入口实现，直接提交与冒烟审批全量 `api_smoke_review` 回调同一函数均强制生效；且在游客扣次与 9.9 单次权益逻辑之前拦截）：
  - 开关 `QRE_MINUTE_BACKTEST_ENABLED`（默认 `"1"`，可 env 紧急关闭返回 503）；仅登录用户（游客 403 `minute_login_required`）；每日上限 20 次（`minute` 配额池当日 count，超限 403 `quota_exceeded`）。
  - 标的：显式 `codes` 1~10 只，拒绝 `universe`/`all_market`/`whole_market`/`random_n`（403 `scope_limit`）；跨度 `end-start` 自然日 ≤60 天且日期合法；`mode` 强制 `batch`（显式非 batch 报 400）。
  - 信号表达式：提交时用纯 AST 规则模块 `strategies/minute_rules.py` 同步预检 `signal.entry/exit`；Worker 端二次校验（防绕过）。
- 表达式白名单（`minute_rules`）：只允许 `open/high/low/close/vol/amount` 6 个字段、数字/布尔常量、四则运算、比较与 and/or/not、`.shift(n>=0)`、`.diff(n>=1)`、`.rolling(n 1..2000).mean()/.std()`、`.ewm(span=n 1..2000).mean()`（内部固定 `adjust=False`）。拒绝负周期/非静态周期（防未来函数）、任意属性 getattr、`.bfill()`、裸函数与**日线预计算因子列名**（如 `ema_5/rsi_14`，防周期错位与未来函数）。示例 YAML 同时通过平台 `validate_strategy_yaml` 安全闸。
- 撮合（`portfolio/minute_engine.py`）：
  - 信号在 T 根 bar 收盘判定，T+1 根 bar 开盘价成交；买卖滑点买加卖减（费率来自页面 `profile_overrides`：佣金率默认 0.0003、最低佣金默认 5 元/笔、印花税默认 0.0005 仅卖出，整手 100 股向下取整且含佣金不超现金）。
  - A股 T+1：仅 `bar_day > entry_day` 才允许触发/执行卖出；止损/止盈/移动止损/退出信号/`max_holding_days` 均按此规则。
  - `max_holding_days` 按交易日序号差计算（满 N 个交易日后下一分钟 bar 开盘卖出，绝不是 N 根 bar）。
  - 净值与指标：期末未平仓持仓按最后收盘价计市值计入权益；总收益 = `Σ期末账户权益 / Σ初始现金 − 1`（与平台 batch 口径一致）；超额 = 总收益 − 同期上证指数日线首末收盘涨幅（复用 `fetch_sse_return` / `excess_return_vs_sse`）；最大回撤在完整未抽稀序列上计算；夏普按每日末根 bar 账户权益的日收益年化（√252，避免分钟不等间隔年化失真）。曲线超 2500 点等距抽稀并保留首尾；`trades.points` 的 `entry_date/exit_date` 用与 `dates` 一致的 `YYYY-MM-DD HH:MM` 字符串（保证区间掩码可命中）。

## 3. Worker、结果回传与隔离配额
- Worker `runner.execute_job` 在日线主体之前分支：`params.timeframe == '1m'` → 调 `worker/minute_runner.py`；本地 SQL 只读 `stock_minute_1m`，数据库 URL 只取 Worker 环境 `QRE_MARKET_DB_URL`（生产角色 `qre_worker_ro` 已通过 postgres 授予 `SELECT ON public.stock_minute_1m`，最小只读权限）。区间无分钟 bar 时查全表 `max(trade_time)` 返回含最新分钟数据时间的明确错误，提示分钟库与日线更新不同步；部分代码无数据时记入 `summary.missing_codes`。
- 回传纯 JSON（`files=[]`）：服务端 `api_result_meta` 既有逻辑对空文件清单直接置 `completed`，`summary`/`chart_data` 直接写 `results` JSONB，无需任何 schema 迁移或文件上传。`summary`/`chart_data.metrics` 带 `timeframe='1m'`，`data_until` 为真实最后分钟时间（`YYYY-MM-DD HH:MM`），一期不生成日 K 单股回放文件（`symbol_details.skipped='minute_phase1'`，`tag_analysis=None` 使板块热力自然隐藏，`tag-analysis` 404 被前端优雅处理）；`summary.symbol_stats` 提供按股汇总供 `/api/results/<id>/symbols` 在无 tag 时返回列表。
- 配额隔离：`quota_pool='minute'`、`weight_class='light'`（小数据量轻槽不抢全市场重槽）；`_quota_user_row` SQL 显式排除 `quota_pool='minute'`，故分钟任务**不占日线全量次数配额、不触发也不消耗 9.9 单次券**。

## 4. UI 显著区分（默认日线不变）
- `new.html`：三入口上方新增默认展开的「回测级别（数据频率）」大卡，三张卡顺序为「日线级别 · 1d（默认）」「分钟级 · 1 分钟 K线（内测）」「逐笔级别 · Tick（未开放，disabled）」。分钟选中态用 3px 深琥珀粗边框+暖色底+左侧 6px 色条强视觉警示，展开琥珀硬边界面板（量级对比、限制清单、字段限制、分钟数据截止提示），提供「填入分钟均线金叉/死叉模板」「填入分钟均线交叉模板（MA5/MA30）」（最终文案与 MA5/30 均线交叉语义一致）两个按钮（最终文案为均线金叉/死叉与 MA5/MA30 均线交叉，避免名不符实；`setYaml` 同步预览、自动填 3 只示例代码与策略名）。切分钟自动切标的为指定代码、锁定批量模式、区间超 60 天自动收窄至 30 天；`buildParams()` 写入 `timeframe` 并对分钟强制 batch/codes（`pipeFailAt(i, msg)` 签名与既有静态契约未动）。
- `job.html`：标题信息下方常驻大号级别徽标 `#tf-mode-badge`，挂在所有访客通用的 summary 轮询处更新：分钟为深紫实底白字加粗「分钟级回测 · 1m K线（按分钟 bar 撮合，非日线）」，日线为淡紫「日线回测（1d）」（无 timeframe 历史任务默认日线）。
- 记录列表 `/api/results` 增 `timeframe` 字段，`_records_scripts.html` 对分钟任务显示紫底白字「分钟级」标签；回测对比 `compare.py`/`job_compare.html` 展示各任务级别。

## 5. 全站与新页面 unslop（基于基线截图实证）
基线截图发现三大顽疾：① `<th>` 里排序按钮用了 `.seg-btn` 分段胶囊样式，表头渲染成一排小药丸；② 经典策略 `.row` 工具栏搜索/下拉/按钮散成 3 行全宽，指标链接折行断词，分页按钮大小不齐；③ `.chip-row .chip` 示例按钮为大灰椭圆胶囊。
- 新增 `static/saas-unslop.css`，作为**最后一个**样式表在 `base.html` 引入（位于 `card-class.css` 之后；**不触碰 `--card-radius` 24px 卡片合同、不改背景、不写字号基线与行高**）。规则：表头内 `.seg-btn` 恢复纯文字表头样式；表格分隔线统一 `var(--line)` 与 2px 表头底线、`.num` 右对齐等宽数字；硬编码 `#2563eb` 蓝链收回品牌紫；`.chip-row .chip` 与 `.entry-tag` 收敛为 6px 圆角；`.profile-pager` 控件统一高度与圆角；`.sc-toolbar` 桌面 4 列网格窄屏响应式折行；指标小链接 `white-space:nowrap` 防词中断字；`:focus-visible` 紫色焦点环与尊重 `prefers-reduced-motion` 的轻微按压反馈。
- `showcase.html` 工具栏行加 `sc-toolbar` class；`app.py` showcase 相关指标链接从 6 个收为前 4 个减少挤压（双向反查完整列表不受影响，指标详情页仍列全部关联经典策略）。

## 6. 验证与发布边界
- 核心纯测试 `test_minute_engine.py`（AST 防前视、示例 YAML 过安全闸、T+1 禁当日卖、持仓按交易日非 bar、最低佣金印花税、曲线对齐）；集成测试 `test_minute_saas_integration.py`（全部拒绝路径 0 落库、独立配额池与轻槽、日限触发、真实本机 `stock_minute_1m` Worker `execute_job` 端到端、`files=[]` meta 直落 `completed`、列表与 symbols 返回）。
- 浏览器验证脚本与截图落盘 `.tmp/boards-compare-ux/report5_minute_unslop.json` 与后续补充检查；按 R-DEPLOY-001 全量回归通过后备份部署 ECS 代码/模板/新 CSS，重启本机 `qre-saas-worker.service` 使 Worker 加载分钟分支（重启前确认无在飞任务），执行公网 `stock_minute_1m` 权限确认与受限分钟小样本真实 Worker 验证（不做全市场分钟回测、不消耗用户真实配额可用测试/管理员受控验证后清理或标记私有）。未经用户人工验收不 commit/push。
