# Implementation Brief

## 2026-12-24 风险风向标走势叠加上证指数对照图

用户要求把市场看板风险走势图与上证指数放在同一张图里体现风险对大盘的嗅探。在本地 `market_risk_overview` 增查 `reference.index_daily` 的 `000001.SH` 收盘，以 `trade_date` 字符串键与风险有效日期序列逐一对齐（缺失留 `None` 不错位），随 `compact_market_risk_overview` 的 `sse_close` 推入快照；公网 `market_boards.html` 风险图改为「双轴真实刻度（左风险紫线/右上证深墨线）」与「归一化对比（首值=100，tooltip 同显归一值与原值/收盘点位）」一键切换，保留 4 个风险指标切换并注明双轴非因果提示与滚轮缩放。按 R-DEPLOY-001 部署验证后待验收提交。

## 2026-12-24 分钟级（1m）回测内测入公网 + 全站/新页 unslop

> 合同：`change_requests/CR-2026-12-24_minute_backtest_phase1_and_global_unslop.md`。用户授权推进分钟回测上公网并要求与日线/未来逐笔显著区分、全站 unslop；绝不以日线结果冒充分钟结果，绝不因后复权价格尺度扭曲手数佣金。

1. 规则 `strategies/minute_rules.py`（纯 AST 白名单与常量：open/high/low/close/vol/amount、禁日线因子列与负周期、限 rolling/ewm/shift/diff）；撮合 `portfolio/minute_engine.py`（独立 batch 每股资金、T+1 bar 开盘成交、A股 T+1 按交易日锁仓、max_holding_days 按交易日序号差非 bar 数、最低佣金/印花税/滑点、夏普按日末权益年化、skipped_buys_cash 计数）。
2. Worker 适配 `worker/minute_runner.py`（本机只读 `stock_minute_1m`，前复权锚定窗口末根真实市价尺度、二次边界硬校验、无分钟数据报含全表最新分钟的错误、SSE 基准复用 `fetch_sse_return`）+ `runner.py` 早分支；`files=[]` 纯 JSON 回传由服务端既有 `result/meta` 直落 completed；postgres GRANT SELECT ON stock_minute_1m TO qre_worker_ro（已完成）。
3. `app.py`：`api_create_job` 对 `timeframe` 归一/白名单、`tick` 400 未开放、1m 登录/≤10 只/≤60 天/批量/表达式预检/日限 20 次独立闸；`weight_class='light'`、`quota_pool='minute'`，`_quota_user_row` 排除 minute 不占日线全量次数，不触发 single_full 抵扣；`/api/results` 加 `timeframe`，`/symbols` 回退读 `summary.symbol_stats`；`compare.py` 带 `timeframe`。
4. UI：`new.html` 顶部默认展开三级别卡（日线默认 / 分钟琥珀强警示卡+示例模板 / 逐笔禁用）与 `buildParams` 分钟参数对齐；`job.html` 全局徽标（summary 轮询更新，深紫白字 vs 淡紫）；记录列表「分钟级」标签；help 表内加口径行（不动 10 节契约）。
5. unslop：新 `static/saas-unslop.css` 在 `card-class.css` 后最后加载（不改 24px 卡片圆角/字号基线），修表头药丸按钮、showcase 工具栏散架行与分页参差、示例灰大胶囊、数字列对齐、蓝链接与断词；`showcase` 工具栏加 `sc-toolbar`，指标链接前 4 个。
6. 全量回归通过 + Chromium 分钟切换/真实分钟结果页/记录标签/unslop 截图验收 → 备份部署 ECS Web 相关文件与静态 CSS → 重启本机 `qre-saas-worker.service`（inflight=0 前提）→ 公网匿名接口拦截实测 + 插入受控轻量分钟测试 job 由真实生产 Worker 跑通回传后按精确 job_id 清理测试行 → 更新长期文档，未验收不 commit/push。


## 2026-12-24 RC 算力与付费规则专门说明页

> 合同：`change_requests/CR-2026-12-24_billing_rc_help_page.md`。纯只读说明页与链接入口，不改价格/配额/支付开关；数值与价格直接引用 `PRODUCTS`/`rc_pricing`/`ORDER_TTL_MINUTES`/`MAX_RANDOM_UNIVERSE`/`_get_policy` 防漂移。页面 `GET /saas/billing-help` SSR + JS RC 复算器，入口放会员中心、help 底部卡、更多功能下拉与 sitemap；测试 + 浏览器（含 Python/JS 试算对拍）后按 R-DEPLOY-001 部署 ECS，未验收不 commit/push。


## 2026-12-24 追加：指标浮窗速查与顶栏四按钮精简（合同 CR-2026-12-24 追加节）

1. `indicator_catalog.py` 加 `/api/saas/indicators/peek` JSON 接口；`indicator_library.html` 加 `.ind-peek-link`（左键拦截、修饰键放行）与 `.peek-mask[hidden]{display:none!important}` 浮窗（ESC/遮罩/按钮关闭、body 锁滚与焦点恢复、窗内继续切换）；`indicator_library.html` 与 `indicator_detail.html` 修复 ≤768px `.tbl{display:block}` 导致首列逐字竖排（高特异性 `display:table`）。
2. `base.html` 顶栏改 4 可见按钮 + `#profile-dropdown`/`#more-dropdown` 双菜单互斥 fixed 定位；登录/游客切换登录与退出入口；`help.html` 同步浮窗用法文案。
3. 测试 + 模板守卫 + Chromium 游客/bypass 登录态/375px 验证 → 备份部署 ECS 5 文件 → 公网核验 → 同步长期文档（不 commit/push，连同前批待用户统一验收）。

## 2026-12-24 板块下钻、使用说明同步与指标速查库（含经典策略双向关联）

> 合同：`change_requests/CR-2026-12-24_board_drilldown_and_indicator_library.md`。基线 `88e2e86` 已推送，unslop 模板改动在工作区已部署未提交；本批叠加开发，R-DEPLOY-001 先部署验收、未经用户确认不 commit/push。

1. `market_boards.py` 增 `market_board_items` 表自愈与纯组装函数、批量 push 路由 `/api/saas/internal/market-boards/items`（≤25 项/批，单调 trade_date upsert）、公开读 `/api/saas/boards/item` 与 SSR 独立详情页 `/saas/board-detail`（`board_detail.html`）；`cloud_schema.sql` 同步。
2. `scripts/push_market_boards.py` 加 `--with-items`：以 51 交易日 `stock_daily` 面板 + `compute_member_metrics` 算 105 行业与看板可见 concept 池（speed/accel/avoid 并集）成员明细，分批推送；更新 `deploy/scheduling/barometer-boards.conf` 命令加 `--with-items` 并重新安装本机 drop-in。
3. `market_boards.html` 三表加行点击事件委托与内联手风琴展开成员面板（过滤/复制代码/独立页链接），默认闭合不改变原表行数与列数。
4. 新模块 `gui/saas/indicator_catalog.py` 与模板 `indicator_library.html`（SSR 全量 907 行+搜索/分类/常用筛选/展开全部）与 `indicator_detail.html`（字段标注、口径参数、同名变体、引用示例、关联经典策略列表、消歧与 404 态）；`canonicals_for_yaml` 纯 token 精确匹配。
5. `app.py`：`_showcase_items` SQL 加 `s.yaml`、每项增量 `indicators`/`indicator_count` 并写 `app.extensions["showcase_strategy_canonicals"]` 完整映射；`seo_sitemap` 追加指标 canonical URL；挂载 `register_indicator_routes`；静态 `sitemap.xml` 加 `/saas/factors`。
6. `showcase.html` SSR 与 JS `renderShowcase` 同步在策略名单元格渲染前 6 个指标链接（阻止行点击冒泡）+ 页头加指标速查入口；`help.html` 新增 `#boards/#compare/#factors` 三节及左侧锚点，入口互链。
7. TDD 先 RED 后 GREEN → 守卫与相关旧测试 → 本地独立预览 Chromium 下钻/指标库/双向跳转 1440+375 截图看图 → 备份部署 ECS + 安装 drop-in + 首次 `--with-items` 推送 + 公网实测 → 更新长期文档，未验收不 commit/push。


## 2026-12-23 回测对比 Compare 与市场看板公网化

> 合同：`change_requests/CR-2026-12-23_compare_and_market_boards.md`。用户指令“先完善功能和UI设计，然后再上公网”；R-DEPLOY-001 先测试部署、未人工验收不 commit/push。

1. Barometer 修复：写入前 `assert_market_rows_complete` 拦截 NULL 截面行；单日模式 `--wait-minutes/--poll-seconds` 等 stock_daily+daily_basic 就绪；`market_risk_overview` 只读完整有效日并回传 `latest_overall_date`/`partial_latest_ignored`。备份后官方 `run_range` 重算 12-16~12-23。
2. `membership.py`/`app.py`/`cloud_schema.sql`/`console.html` 加 `max_compare_jobs`（guest/member=2，付费=4，admin=8，0=角色默认）同源权限。
3. 新模块 `gui/saas/compare.py`（纯函数曲线重叠归零/抽样/指标映射 + `register_compare_routes`），复用 `app.extensions["require_completed_result"]` 保证 IDOR/showcase 语义零分叉；模板 `job_compare.html`。
4. 新模块 `gui/saas/market_boards.py`（表自愈、push 鉴权+单调 upsert、公开读缓存、本地数据裁剪纯函数）+ 路由 `/saas/market-boards`、`/api/saas/market-boards/<board>`；模板 `market_boards.html`。
5. `scripts/push_market_boards.py` 复用 `load_worker_env`/`_http_json`；两个 systemd drop-in（`deploy/scheduling/barometer-boards.conf`、`cluster-boards-push.conf`）接 ExecStart/ExecStartPost。
6. 定向测试（先 RED）→ 模板 JS/灰字/静默守卫 → Chromium 浅色系 1280/375 与交互验收 → `deploy-ecs.sh` 备份部署 + postgres 预建/核验表权限（若需要）+ 首次快照推送 + 公网核验 → 更新 09/10/04/05/11/06/14 文档。全量回归在本机日更结束后跑或隔离 `QRE_SCHEDULING_LOCK_PATH` 跑。

## 2026-12-22 净值跟踪方案A与M0只读RC展示

> 合同：`change_requests/CR-2026-12-22_nav_tracking_slots_and_rc_m0.md`。用户批准方案A且价格不动；按R-DEPLOY-001先测试部署验收，未经人工验收不commit/push。

1. 先写滚动内核等价性测试（一次性连续推进 vs 多次持久化分段推进）与槽位/权限/绑定版本接口测试，验证旧实现失败再实现。
2. 扩展`showcase_roller`保留旧接口，补充`RolledDay`状态/成交events与从持久状态推进函数；Worker新增`nav_tracking`任务执行器、候选状态meta确认后原子提交机制；服务端专用回传写日表，不入results/回测历史。
3. 实现槽位policy（0/1/2/6/20）与9090同源编辑，创建/暂停/恢复/刷新/换绑接口（换绑自然月≤4次）、内部日更refresh-all与systemd触发脚本。
4. 新增`/saas/nav-tracking`页、策略详情跟踪卡、job开启入口、个人中心与会员页槽位展示；说明用tip-trigger、无新增灰字，公开与分享权限隔离。
5. 随后实现M0 ResourceTracker、心跳/meta/fail回传、服务端RC重算与本人结果页展示，不扣费；测试并发隔离、重复终态、崩溃与异常值。
6. 跑定向与全量回归，备份部署ECS schema/代码、重启本机worker/8081并安装panel后触发drop-in；以小样本真实基线做端到端跟踪，不跑全市场新回测（基线可用既有completed run产物）。

## 2026-12-22 管理测试磁盘隔离与100股固定池研究

1. `test_gui_admin.py`的`/api/admin/overview`路由原样调用`overview_backtests()`并真实执行`du -sb /home/van/qre-outputs`；原函数吞掉异常导致普通断言不失败。新增记录型测试先确认捕获du再断言为0（RED），再以autouse桩隔离路由扫描；直接测试`overview_backtests`原函数不替换。磁盘治理后全套**4147 passed、38 skipped、0 failed，486.08s**，相比磁盘污染轮1249.49s提升2.57倍。
2. 固定100股由`reference.stock_basic`中上市早于2023年、排除920代码、按`md5('qre-token-research-20261222:'||ts_code)`排序锁定，文件`.tmp/factor-campaign-100-20261222/codes.txt`。
3. 用`scripts/factor_campaign.py`测试两个通道B canonical：`alpha_125d_000300`与`small_cap_reversal_21d`；训练2024-11-01～2025-10-31，时间外2025-11-01～2026-10-30，默认IC/持仓/止损参数。selection先于回测，门禁失败即停止，不扩全量、不作为投资建议。

## 2026-12-22 分红源数据与股息率因子增量补齐

> 用户指示跳过未就绪的第二台 Worker 并继续其他主线。只处理分红/股息链路，不改QRE引擎、权限和行情；上游写库在本Brief获得明确授权，仅限既有官方入口。

1. 已只读确认 `dividend_yield_3y_avg` 实际已存在并约1510万非空、最新因子日2026-12-21，旧路线图的“因子未复现”已过时；真实缺口是 `fundamentals.dividend` 停在2026-10-23。
2. 先用000001.SZ/600519.SH只读API确认Tushare可返回新分红（600519除息日至12-18），再用quant_ts既有 `sync_core_layer.py --incremental --interface dividend` 全量逐股幂等补数；不写自定义表、不删除或UPDATE旧行。
3. 备份审计前后计数、最新日期与失败汇总；只有分红同步退出0且部分失败为空，才用 indicators 官方 `scripts/panel_factors_daily.py --only value_size` 对增量区间重算。
4. 用SQL检查最新日覆盖、抽样股票独立复算和日更衔接；记录第二台Worker暂缓决定。代码和文档变更不自动commit。

## 2026-12-22 回测记录超额收益排序真实列

> 设计：`docs/superpowers/specs/2026-12-22-results-excess-sort-index-design.md`。采用可空真实列、回传写入和受控回填，不改收益值或接口合同。

1. 先以失败测试锁定：`/api/results` 不再按 JSONB 表达式排序，结果回传同步写 `results.excess_return`，非法/缺失值为 NULL，NULL 次序与分页不变。
2. `cloud_schema.sql` 新增可空数值列和用户+超额+job 复合索引；`api_result_meta`与旧单包`api_report_result_legacy`均从同一chart metrics安全提取并写入，列表仅替换排序键。
3. 跑结果列表、上传、权限与 SaaS 定向回归；生产先备份和计数，再加列、同源回填、逐值审计、建索引，最后部署应用。
4. 对比生产同参数排序结果、执行计划和耗时，验证健康与权限；更新 04/05/09/10/11/14，人工验收后再申请提交。

## 2026-12-22 会话认证安全加固

> 设计：`docs/superpowers/specs/2026-12-22-session-auth-hardening-design.md`。采用新会话哈希+旧会话惰性迁移，不批量改生产库。

1. 先在认证测试中证明新会话明文入库、退出接口缺失、强制生产模式缺盐可启动；保留旧会话兼容用例。
2. 在`app.py`增加域分离会话哈希与统一建会话函数，登录/注册/OIDC只返回原始token、库中存哈希；`_current_user_id`先查哈希，旧明文命中后同事务迁移。
3. 新增幂等`POST /api/saas/auth/logout`，`base.html`退出先请求服务端再清本地token；`SAAS_REQUIRE_SECRET_KEY=1`同时要求`SAAS_AUTH_SALT`。
4. 跑认证、OIDC、权限、付费与浏览器回归，备份部署ECS和本机服务；验证生产健康及既有登录，不读取/输出任何真实token，提交另行批准。

## 2026-12-22 IC object dtype 最小修复

1. 用Decimal object列复现`daily_corr` Decimal/float及`np.sqrt`异常，新增真实IC回归测试并先确认RED。
2. 在`_build_ic_summary`入口转换factor/forward并dropna，保证raw/rank共用有效样本且只转换一次，避免n计数包含无效值，不改IC公式和其他引擎接口。
3. 跑评估相关回归，再重跑原始330股完整研究链验证不只是单测通过；按R-DEPLOY-001备份部署ECS并恢复本机worker/8081，提交等待用户批准。

## 2026-12-22 内测验收、生产巡检与研究时间外复核

1. 文档只更新当前提交基线与任务状态，历史流水保留；运行文件不纳入变更。
2. 生产只读检查公网健康、Agent API/支付开关、worker 配置、日更与副本同步水位、磁盘/备份/失败任务；不读取或输出密钥、DB URL 和用户隐私。
3. 复用现有隔离浏览器/测试框架验收注册登录、策略输入、冒烟确认、人工收款发权益、正式回测与结果下载；只使用隔离库和模拟履约，不真实支付、不污染生产。
4. 股票池与经典策略只读核对公开功能、最新水位、调度与权限，必要时用既有轻量任务验证，不新建全量回测。
5. 聚类沿用冻结标签与策略，将验证窗口延长至当前可得数据并报告闭合交易覆盖；Alpha191 复核训练/测试隔离与放行门禁。样本不足或不通过即停止，不扩大全量。
6. 所有结果写回 04/05/09/10/11；若需代码返修，先失败测试再最小实现，部署验收后等待用户另行批准提交。

执行结果：1–5已完成并留证；经典滚动恢复因系统交互鉴权阻塞，保留为下一运维项。聚类延长后仍仅3笔闭合交易，不策略化；Alpha191继续禁止自动全量。未发起真实支付、未改生产数据、未跑全市场全期回测。

## 2026-12-16 全量前冒烟用户确认

> 合同：`change_requests/CR-2026-12-16_smoke_user_confirmation.md`。选择服务端审核单，不做纯前端确认，不 commit/push。

1. **审核单与Schema**：新增`smoke_reviews.py`负责哈希、pending/approve/reject和权限；`cloud_schema.sql`幂等建表。`api_create_job`仅在`review_required=true`的登录smoke创建审核单。测试默认拒绝、直接full不变、游客不变。
2. **确认与清理**：`POST /api/saas/jobs/<id>/smoke-review`接受`approve/reject`；approve在嵌套请求上下文复用现有`api_create_job`，恢复审核单的YAML/params/输入快照，幂等键绑定smoke；重复批准返回同full。结果接收/上传完成仅在非审核smoke立即清理，审核决定后再清文件。
3. **页面**：冒烟完成后跳现有job结果页；`job.html`对pending显示“确认并全量/拒绝”，读取`smoke_review`状态，批准后跳full任务。`new.html`不再自动创建full，大范围耗时提示仍在最终确认链中。
4. **验证**：先RED后GREEN，覆盖他人404、重复批准、拒绝、配额失败、参数不可篡改、清理时机。新增隔离浏览器驱动完成确认/拒绝，不跑真实全市场；相关SaaS/Worker/模板回归后部署，支付保持关闭。

## 2026-12-16 P0 付费内测续：订单恢复与测试治理

1. 持久化`payment_code_url`，本人订单详情按需生成二维码；订单列表以`can_restore_single`驱动继续支付/退款/恢复操作。
2. 浏览器在创建订单后刷新，从订单记录恢复并支付；会员退款通过页面执行。登录失效统一中文提示。
3. 管线锁测试使用临时锁文件，Worker测试库强制断开清理；不改生产调度。扩展相关422 passed/14 skipped后部署，支付仍关闭。

## 2026-12-16 P0 付费内测购买与回测闭环

> 合同：`change_requests/CR-2026-12-16_paid_beta_purchase_flow.md`。用户已批准夜间自主实施；不 commit/push，不真实扣款。

1. **灰度与订单**：在 `payments.py` 增加 `payment_access(app,uid)` 与统一 403；`QRE_PAYMENT_ENABLED=1` 和 `QRE_PAYMENT_ALLOWED_USER_IDS` 同时满足才允许下单。先在 `tests/test_paid_beta_purchase_flow.py` 验证默认拒绝、白名单接受、他人订单 404，再改路由。9090 读取同一函数，显示开关和内测人数。
2. **购买 UI**：改 `membership.html`，用现有 `apiFetch` 调 `/api/saas/membership/products`、`POST /orders`、`GET /orders/<id>`；下单响应 `code_url` 经本地二维码依赖生成 PNG data URL，前端轮询并显示倒计时/状态，成功后链接 `/saas/new`。测试 DOM 状态、重复点击、过期和 401。
3. **真实退款适配**：`wechat_native.py` 增加 `create_refund()`/`query_refund()`，金额与商户由服务端订单决定；新增 `refunds` 表和退款路由，只有渠道成功才撤销权益。模拟退款沿用原接口，不冒充真实验收。
4. **单次权益恢复**：只有已核销且原 Job 为 failed/canceled/expired 才允许原子恢复，同事务校验 `consumed_job_id` 与订单归属，重复请求幂等；正常完成不可恢复。
5. **验收与部署**：先跑聚焦 RED→GREEN，再跑支付/会员/权限/模板/Worker 回归，最后模拟浏览器全链。部署保持支付关闭，无真实商户配置、真实资金、全量回测或 git 提交。

## 2026-12-10 回测引擎10倍性能优化（隔离分支）

1. 正常基线`ec1ce47`与回退流程写入52号专项；实验只在`perf/backtest-10x`，未验收前不部署生产，不以删功能/降样本/缩短区间换速度。
2. 先profile端到端并保存正常产物，依次优化daily_basic分块查询、研究面板复用、止损稀疏事件、MFE/MAE索引、IC/分位NumPy化和流式Excel。
3. 每步先对账订单/交易/权益/收益/评估/Excel格式；5股效率过10倍后才启动全市场全期MACD。最终10倍必须按同策略端到端墙上时间验收，局部加速不外推。
4. 验收严格固定CPU核心/线程、内存配额和并发数，不以扩容或增加并行换取倍率。第三轮全期失败后先profile单个250股全期块，按实测热点修复，不再盲跑全市场。
5. 已定位TimescaleDB按日期分chunk导致大IN查询重复全超表扫描；显式股票块改逐股复合索引读取，在本机既有8核上限内并行。先完成250股全期逐值对账，再决定是否需要优化组合计算/报告尾段；不以局部27.97倍读取加速替代端到端验收。

## 2026-12-09 注册canonical因子通用时间外研究

1. 保留Alpha191模板与CLI兼容，新增通用rank策略生成器：逻辑列名+注册canonical生成同一StrategySpec，不计算指标、不新增收益口径。
2. 新增通用固定池因子评估，复用现有EvaluationEngine和多周期rankIC汇总；研究驱动识别完整canonical并用注册表fail-closed校验，Alpha191旧路径与resume合同不变。
3. 提供`factor_campaign.py`统一入口，底层复用Alpha191研究驱动的筛选、锁定、续跑和报告，禁止复制第二套门禁。先以通道B两个canonical、5股训练/时间外小样本验证，不自动全量。

## 2026-12-09 Alpha191研究驱动阶段进度与安全续跑

1. 新增`--resume`：仅允许已有目录续跑；新研究仍要求全新目录。请求比较忽略created_at，但因子、固定池、两窗口、筛选和策略参数必须完全一致。
2. 首次锁定selection时写SHA256；续跑先校验请求与selection哈希，禁止重跑IC、重选候选或接受被修改的锁定文件。
3. 只有research manifest的backtest=ok且strategy_performance存在才跳过对应阶段；其余阶段续跑。输出评估、锁定、START/DONE/SKIP和汇总日志，仍不自动全量。

## 2026-12-09 因子通道B只读复核

1. 先核对21号台账与面板公式，避免把2026-10-19已完成事项误当新因子开发；不修改上游代码、不回填。
2. 只读检查8个注册项、最新行情/circ_mv覆盖、日更timer；用现有`panel_factors.verify`独立比较两股alpha125和小市值截面。
3. 区分长窗口自然NaN和小市值20%组设计覆盖，不把覆盖率下降当数据故障；后续策略研究必须走固定池训练/时间外门禁。

## 2026-12-09 Alpha191固定池训练/时间外研究驱动

1. 为`evaluate_alpha_factors`增加显式固定股票池，不再由研究驱动意外退化为全市场；输出1/3/5/10/20日rankIC均值供训练筛选。
2. 新`alpha191_campaign.py`只接受显式候选与codes-file、互不重叠的训练/测试窗口及全新输出目录；仅按训练期1/3/5日IC同号和5日强度锁定最多2组，在任何回测前写入request/training_ic/selection。
3. 锁定后复用统一Alpha191策略模板和既有research-run执行训练、时间外回测；标准化summary/report只给`review_only/rejected`，永久不自动放行全市场。无合格候选则不跑回测，失败单独记录。

## 2026-12-09 Alpha191第四批训练/时间外固定池验证

1. 固定seed191004的100股，不再用5股赢家放大。训练期2024-11-01～2025-10-31，对Alpha011/013/014/015/016/017/019/020仅跑IC初筛。
2. 沿用预设门槛：1/3/5日rankIC同号、绝对均值≥0.03、信号率5%～95%，按绝对均值最多锁2组；记录锁定结果后才运行测试期，禁止根据测试期重选。
3. 入选组用相同统一参数分别跑训练期和2025-11-01～2026-10-30时间外100股回测；仅100股，不跑全量，时间外不佳即停止。

## 2026-12-09 job374聚类冻结后时间外验证

1. 固定2026-11-16前得到的165只显著股及4簇/噪声标签，不重训、不调eps；使用原EMA5×200穿越、20日收盘退出策略，验证2026-11-17～2026-12-08。
2. 从165只之外以固定seed抽取165只对照股，合计330只小样本；按cluster/noise/control统计等权个股收益、基准收益、超额、中位数和正超额占比，不把显著股收益直接当可交易组合。
3. 短窗口只回答冻结标签是否延续，不做全市场、全期或新回测队列；若不延续则停止该簇规则策略化。

## 2026-12-09 Alpha191第三批IC优先筛选

1. 固定同一5股两年，对尚未测试的Alpha002/003/004/005/007/008/009/010先只跑eval-config，不直接完整回测。
2. 按1/3/5日rankIC方向一致性、IC强度与阈值信号密度最多选2组；再按统一模板高低秩运行5股两年回测，无合格项则整批停止。
3. 不以单一正IC或单批收益宣称有效，不跑100股或全量。

## 2026-12-09 Alpha191第二批候选小样本

1. 固定上一批5股与2024-11-01～2026-10-30，选择Alpha001低秩、006低秩、012高秩、018高秩，避免混入不同区间或股票样本。
2. 先只读预检因子非空与入场信号数，再复用统一rank模板：entry±0.2、exit±0.5、持有10日、止损8%、每股10万元；不跑100股或全量。
3. 记录收益、回撤、胜率、交易数、成本与失败单；单批小样本只用于淘汰/进入下一门，不宣称稳健超额或策略有效。

## 2026-12-09 保存股票池连续命中产品化

1. 复用现有`added/removed`快照，不重复做快照对比UI。新增纯函数按最新快照向前计算每只当前命中股票的`consecutive_snapshots`；单位明确为连续快照次数，不冒充自然日或交易日，旧定义hash不混入。
2. 保存池详情提供按连续次数排序的命中榜，历史页面展示代码、名称与连续次数；CSV同步导出连续命中列。无历史或空池返回空榜，股票移出后重进从1重新计数。
3. 历史计算仅在用户打开详情/导出时进行，最多沿用既有60条快照窗口，不新增表、调度、回测或因子计算。先纯函数和DOM失败测试，再部署公网验证权限与375px布局。

## 2026-12-09 ema_250_hfq_v2并存落地与滚动日志验收

1. 新增独立`ema_hfq_v2`因子类与close/250配置，输出`ema_250_hfq_v2`；旧`ema_250`配置、数据和历史消费者完全不变。先用合成序列验证公式、命名、注册与日更配置。
2. 生产仅新增列，从已审计的`ema250_repair_shadow_full_20261209`按`(ts_code,trade_date)`导入；导入前逐表核对影子行数、主键、非空数与审计状态，禁止重算全市场、UPDATE旧列或自动换名。先5股样本对账，再导入剩余范围并全量只读审计。
3. 新列接入因子注册表、NL目录、SaaS元数据和日更；游戏默认仍保留旧列，后续仅用显式灰度配置验证新列，不静默改变公网开局。
4. 滚动日志不再重复安装：先核实线上unit已有`PYTHONUNBUFFERED=1`，以systemd verify、现有成功日志和下一次timer状态完成验收，不手动触发全118。

## 2026-12-09 《我不是股神》入场页与本地战绩

1. 入场卡新增标题、资金/时长设置与不超过200字的规则简介；保持现有终端和交易API不变。
2. 终局在浏览器localStorage保存紧凑战绩，按game id去重、最多50局，不缓存完整K线；记录标的、区间、权益、收益率、回撤、磨损和交易次数。
3. 入场页展示历史战绩，游戏中提供“入场/战绩”返回入口；localStorage缺失/损坏/写满均不影响游戏。
4. 先静态合同测试，再跑游戏、模板JS与TV验收，真实浏览器验证桌面/移动，部署ECS后待验收提交。

## 2026-12-09 ema_250消费者兼容评估

1. 静态盘点直接引用与动态NL/股票池/游戏消费，复核QRE因子hfq→K线qfq锚点换算合同。
2. 只读比较生产/影子在最新日的close×adj_factor与EMA250上下穿状态，量化切换影响，不重跑回测。
3. 依据直接消费者与信号差异提出并存、灰度或切换建议；未评审前生产保持不变。

## 2026-12-09 ema_250全市场影子修复与STOCH K/D审计

1. ema_250沿用两股已验证公式，全市场只写独立shadow/audit表；记录每股票状态与失败，不改生产列、不自动换名。
2. 完成后核对股票数、非空覆盖、首末日及生产差异；只有审计通过才提出生产切换方案。
3. STOCH K/D先抽取最新日J/KD不一致股票，按raw close×adj_factor独立重算，区分历史基线污染与当前日更问题，不直接全量修复。

## 2026-12-09 stoch_j派生因子闭环

1. 新增独立`STOCHJFactor`，同参数调用官方stoch并仅输出`stoch_j=3K−2D`；配置仅增加9/3/3一组，沿用官方validate/plan/backfill与既有日更。
2. `run_factor_admin.py`的`--sample-codes`必须同时限制真实回填范围；先失败测试再修，防止样本命令意外全市场执行。
3. 单股全历史验证J与K/D逐值勾稽后，才可全量回填；保留意外部分写入审计，不DELETE掩盖。

## 2026-12-08 ema_250两股全历史基线修复验证

1. 固定000001.SZ与600519.SH，以`IND_PRICE_BASIS=raw`读取原始价×adj_factor，全历史重算EMA250；先只读对账，不直接UPDATE生产表。
2. 同时用pandas_ta与独立递推公式复核，统计全期、2026-10迁移窗口和最新日的误差；验证当前增量输入是否与新基线兼容。
3. 小样本通过后才设计影子表与审计表；未经验证不扩大股票范围、不全库重算。

## 2026-12-08 默认参数缺因子闭环

1. `params={}` 且 `period=null` 的内置指标按官方默认参数处理，YAML 写入 `params: [null]`；非空多参数字典沿用已有规范化路径。
2. 标准 MACD 即使空参数字典也规范 DIF/DEA 别名；已存在列仍直接验收，未知指标和异常任务不伪造成功。`stoch_j` 是 K/D 派生列，不走重复 stoch sample，保留人工。
3. 先红后绿验证状态机，真实队列仅启动官方 sample；sample 通过后才推进全量回填。oneshot 必须等待新启动的 daemon sample/backfill 到达阶段终点，避免 CLI 退出杀任务。

## 2026-12-08 多参数缺因子闭环

1. factor_admin支持嵌套params并保留periods兼容；worker对MACD参数顺序和dif/dea/signal/hist别名规范化。
2. 表名去schema后查询，已存在列直接验收；sample待确认前再次检查，禁止重复全量回填。
3. 用合成状态与真实队列验证，不执行不必要的全量回填。

## 2026-12-08 历史收益曲线全量治理

1. 用既有迁移脚本离线重建异常run，终点必须与strategy_total_return严格勾稽，备份后替换；不重跑交易。
2. 修复迁移脚本shared/shared_cash识别及NaN序列化；新增只读审计脚本检查指标、曲线、基准与超额。
3. 全量复核本地与生产，禁止仅修当前一条。

## 2026-12-08 缺因子申请自动闭环

1. 复用既有factor-admin sample链、人工确认入口、全量backfill和队列recheck，不生成/执行任意代码。
2. 单活跃请求，pending→sample_running→backfill_running→fulfilled/failed；多参数保留人工，且不阻塞后续合格申请。
3. 原子写队列、非阻塞进程锁、5分钟oneshot timer；先状态机测试再真实空转验收。

## 2026-12-08 分钟CSV增量入库环境修复

1. 8080与systemd统一使用quant_ts项目`.venv/bin/python3`，避免uv环境缺psycopg2。
2. 用1项命令合同测试固定解释器；8080手动执行34天增量，逐日rows_csv==rows_db后才允许删除CSV。
3. 验收最新水位与审计，不跑全量历史入库。

## 2026-12-08 经典策略ItemList结构化数据

1. showcase SSR输出ItemList，成员只来自verified公开条目，含序号、名称、Dataset链接和实际区间。
2. 与job Dataset共用白名单，不新增权限或数据源；模板以tojson防转义。
3. TDD解析成员及链接，部署后核对总数与首尾条目。

## 2026-12-08 公开回测Dataset结构化数据

1. 仅showcase公开结果输出`application/ld+json` Dataset，包含真实区间、免费访问、JSON/CSV下载和核心指标，不含用户/会话。
2. `_result_seo`同showcase改为summary实际起止日优先，params仅回退，消除CF-044～046 SEO区间漂移。
3. TDD校验JSON-LD解析、实际区间和私有页不输出；部署后解析399/279并核对私有370，权限不变。

## 2026-12-08 保存股票池日更自动刷新

1. 新增`refresh_saved_stock_pools.py`，复用worker token通道调用既有`refresh-all`，限制1～500并支持dry-run，不绕过配额/归属。
2. `panel-factors-daily.service`仅在完整因子管线成功后以`ExecStartPost`触发，失败日更不刷新；空池返回0。
3. 验证worker通道、limit、dry-run、systemd配置；真实接口验收无池时enqueued=0，不创建回测任务。

## 2026-12-08 本地视频制作数据包

1. `scripts/video_package.py`支持Run ID直接定位或公网Job ID解析本地Run；兼容嵌套/平铺产物。
2. 只复制策略指标、组合曲线、区间统计、逐股排名、策略YAML与指定个股的净值/订单/交易/摘要；默认选最佳/最差股票，也可显式指定。
3. 输出`video_package.json`与`FILES.csv`；排除request、日志、数据库连接和内部路径，非空目录拒绝覆盖。
4. 合成数据TDD后用Job400及300604/000933/002731真实验证，不重跑回测。

## 2026-12-08 经典策略持续净值滚动器修复

1. Run ID为基线主键；ECS提供YAML时忽略展示名逐字段校验策略内容，无YAML旧调用才回退名称校验。worker接口在summary缺Run ID时回退chart_data标量，不整列读图。
2. 兼容`artifacts/<run_id>/equity_curve.csv`嵌套产物与旧平铺目录。
3. 滚动聚合从废弃交集口径升级为预留初始资金账户：停牌账户沿用最近权益，未上市账户计初始现金，新账户同时进入前后期权益。
4. 单测后用真实CF-399单股只读滚动，再用5股完整引擎与增量逐日对账；不写showcase_daily、不跑全量。
5. 全市场滚动必须固定基线宇宙；冻结后新上市股票不得携带新增初始资金中途计入，避免组合权益跳变。用全市场只读冒烟核对起止权益复利连续性。

## 2026-12-08 CF实际结果区间修正

1. showcase列表优先读取`summary.date_start/date_end`，缺失时才回退任务请求`params.start/end`；请求全期但因子覆盖较短时不得冒充实际全期。
2. `CF_RESULT_INDEX.json`同步真实区间；用2026-11-14验收快照扫描118项，只有CF-044～046三项错配。
3. TDD覆盖请求区间与实际结果区间不同；部署后公网API核对279/280/281及正常项399，不重跑回测。

## 2026-11-25 MACD(3,10,16)因子新增

1. indicators配置close口径MACD新增`[3,10,16]`，严格validate、plan仅允许`macd/macds/macdh_3_10_16`三列；小样本必须同时传`--codes`限制写库。
2. 000001.SZ全历史与独立pandas_ta计算逐值比对，容差为numeric两位存储舍入；通过后8 worker全历史回填。
3. 日更复用同一config与既有timer，不新增调度。同步QRE注册表、NL目录和SaaS元数据；排除维修shadow/backup表，修复目录校验空引用。
4. 验收：5866/5866、失败0，最新日三列各5567非空，公网API三项可见；记录证据，未获批准不commit/push。

## 2026-11-25 基准补数与收益口径统一

1. 四大基准2009年日线通过既有Tushare幂等管线补入；以新浪日线（上证/沪深300/中证500）和中证指数官方历史（四指数）交叉校对。缺失基准不得用不同区间直接计算超额。
2. 策略级唯一展示口径为初始资金加权收益。batch把每只股票视为回测起点已预留initial_cash的独立账户：上市前以现金计入，在市期间用真实权益，最后净值日后结转最终权益；组合曲线=`Σ账户权益/Σinitial_cash−1`，日收益为组合权益环比，终点必须等于`Σfinal_equity/Σinitial_cash−1`。shared_cash同样修复cumulative_return逐日序列。上方指标、主曲线、区间卡、重播及超额均使用该曲线，不再展示交集累乘或原始注资收益为另一套结果。
3. 个股级继续使用`个股期末权益/期初权益−1`；指标、主曲线、区间卡与重播必须同源。基准取个股净值实际首末日，缺共同交易日则为null。
4. `策略收益 vs 指数`问号写明上述公式、空仓/新股账户处理及超额=`策略区间收益−同期上证指数区间收益`；同步24号口径合同与数据字典。
5. 先单元测试和job340离线小样本迁移，验证14.7074%在主指标/曲线/区间卡一致，再处理存量产物；不重跑回测。部署ECS和8081后人工验收，未批准不commit/push。

## 2026-11-24 公开结果页底部下载区

1. 将公开 SSR 摘要卡内的 JSON/CSV/返回经典策略链接移到结果页最底部，保持下载 URL、只读权限与 SEO 可读正文不变。
2. 下载区复用 `chart-box`、`chart-title`、`result-action-buttons` 与 `btn btn-ghost`，不新增配色、灰色小字备注或独立 CSS。
3. 先补 DOM 位置与按钮层级测试，再跑公开结果/权限/模板 JS 回归；备份后部署 ECS 与 8081，等待人工验收，不自行提交。
4. 2026-11-25 人工验收否决顶部重复摘要卡：删除`#public-result-summary`，将SSR四项指标直接放入正式结果原有的`#metric-strip`，策略名复用`#brief-text`；不新增第二套卡片，SEO正文与下载功能保留。

## 2026-11-23 回测结果Google收录改造（已部署，索引队列中）

1. 实测公开job 399和个股页均200，但初始HTML只有“加载中”，收益与策略数据依赖`/api/results/*`；robots又`Disallow:/api/`，Google无法经JS取得内容。showcase同样客户端加载126项，sitemap仅6个通用URL且不含showcase/job。
2. 仅对active+verified showcase白名单做服务端渲染：列表真实策略链接、job唯一title/description、策略名、区间、收益/超额/回撤/胜率等正文；爬虫与普通用户看到同一内容，不做cloaking。私有/分享任务不进入sitemap，保持原401权限。
3. sitemap按白名单动态生成showcase及job URL与真实lastmod；页面提供公开JSON/CSV下载供不支持JS的agent读取，不能只放开全部API或暴露私有任务。
4. Google Search Console提交sitemap、URL检查“已呈现HTML”并申请收录；以curl初始HTML直接含结果为验收，不以HTTP 200冒充可收录。结构化数据可后续补Dataset。

## 2026-11-23 8081历史记录刷新超时

1. 已复现`/api/lab/runs`45秒无响应，页面与静态接口正常。逐run计时发现332条中最近7条`_excess_return_of`因SSE值为null重复调用`build_lab_chart_data`，单条2.5–9.8秒，合计超过前端30秒超时；全量扫描另有5条旧run同类，共12条。
2. 保持既有回补口径；数值型快路径不变。首次成功回补后原子写回同一`strategy_performance.json`的`excess_return_vs_benchmark`，后续刷新直接读数值，不再重复加载全量曲线和指数。
3. 先补“首次回补持久化、第二次禁止重算”失败测试，再跑lab结果/模板回归；对现有12条只执行一次性回补并备份原JSON，重启8081验证API耗时与浏览器刷新，不重跑回测、不改行情或因子。
4. 完成：相关217 passed/14 skipped；一次性回补43.726s，第二次构建1.502s，HTTP 200/1.558s/328条，浏览器刷新328行。备份`.tmp/lab-runs-null-excess-backup-20261123/`，ECS回滚`/tmp/qre-deploy-20261123T145443Z.bak`。

## 2026-11-22 公网旧个股详情批量修复

1. 用户反馈公网仍无买卖点/高度未增强。双域名模板、CSS及ECS哈希均已同步；复现job399/000021.SZ为旧gzip `orders/equity=null`，收益卡display:none，因此并非CSS未部署。上轮只验300033.SZ，范围不足。
2. 审计398–404已上传`_symbol_details`共1147份，除300033.SZ外1146份需重建；公网经典只读不能由访客点击“刷新详情”，需服务端补生成。
3. 先小样本job399/000021.SZ按需任务406：7.124s完成，271订单/4307净值，公网收益949px、买/卖各36聚合点。再对剩余1145只建低优先级`symbol_detail`轻量任务，后台监控终态并全量审计gzip；不重跑回测、不改行情/因子。
4. 完成复核：1144/1145完成，唯一002208.SZ回传超时由1552补传；最终1147/1147非空，公网002208.SZ与job404/000020.SZ买卖点及自适应高度通过。

## 2026-11-22 策略与个股收益曲线单屏展示

1. 公网与8081现行路由共用`saas/templates/job.html`和`symbol.html`；只调整策略收益图`#chart-main`与个股收益图`#chart-equity`，不改K线、重播、风险、数据或权限。
2. 在共享`lab-theme.css`增加收益图视口类：桌面`clamp(480px, 100dvh - 300px, 1200px)`，给标题、基准栏、缩放条和区间卡预留约300px；窄屏使用`clamp(360px, 100dvh - 340px, 900px)`。首轮200px预留经真实浏览器发现不足，已按整卡实测修正。
3. 先加模板/CSS失败测试再实现；跑模板JS语法、SaaS/lab页面、重播与静默失败回归，真实浏览器检查桌面和375px，随后按R-DEPLOY-001备份并部署本机与ECS，等待人工验收后再提交。

## 2026-11-22 个股详情订单与净值缺失回归

1. 已复现 job399/300033.SZ：K线正常、静态高度749px，但详情`orders/equity=null`导致买卖点和420px收益曲线不渲染；主策略图480px、K线无副图620px/桌面≥60vh代码仍在，不是尺寸回退。
2. 根因是run/output_dir隔离后真实文件位于`<output_dir>/<run_id>/<symbol>/`，而`_symbol_output_dir`仍只查`<output_dir>/<symbol>/`；manifest已有正确路径。以manifest中任一个股文件解析父目录，保留旧平铺目录回退。
3. TDD先红后绿，跑lab详情、worker详情、SaaS个股及模板/静默失败回归；不重跑回测、不改行情或因子数据。
4. 部署本机worker/8081后，为job398–404现有头部个股重建详情并回传，公网核验圆环买卖点、收益曲线与重播尺寸；提交仍需用户批准。

## 2026-11-21 顶栏增加《我不是股神》入口

1. 复用全站base导航，新增`/game`精确链接，不改游戏/权限/路由；375px沿用主导航内部横滚。
2. 先失败测试后实现，跑SaaS页面/模板/Quiet Chrome回归，公网点击和375px验收后部署，未获批准不commit/push。

## 2026-11-21 七组MACD参数全期全量回测

1. 非标准6/13/5、15/35/10、24/52/18做真实金叉；上述三组加标准12/26/9做真实死叉，共7组。穿越须比较T与T-1，不用持续大于/小于替代。
2. 默认20日持仓、T+1开盘、batch每只股票10万元、max_positions=0、默认费率/无滑点，全市场2009-01-05至2026-11-20。
3. 先7组小样本（random_n=3，2024起）全部completed，再串行全量；幂等键固定，失败保留证据不盲目重试。
4. 驱动与证据仅放`.tmp/macd-param-grid-20261121/`，不改引擎；完成后记录job、交易数、收益、超额和耗时。

## 2026-11-21 保存股票池、CSV、回测范围与持续快照

1. 新增私有 `saved_stock_pools`：按登录用户 + 名称唯一保存，definition 必须是可重算的原始归一化 condition 或完整 strategy_yaml，另存 definition_hash；禁止只存名单。保存池本身不建回测历史、不占回测次数/SU，只复用轻量 `stock_pool` 队列。
2. 新增 `saved_stock_pool_snapshots`：每次真实计算落 `trade_date/total/matched/stocks/indicators/added/removed`；`(pool_id,trade_date,definition_hash)` 唯一并 upsert，同日重算幂等，不产生重复快照。只有 worker 回传的真实 summary 可写快照。
3. API：保存池 CRUD（列表/详情/删除）、手动刷新、CSV 导出、日更后内部触发。所有读改按 user_id 归属，他人资源一律 404；刷新只建 `stock_pool` 私有 light 任务。CSV 含代码/名称/收盘价/实际指标列，并防护公式注入。
4. 回测接入：保存池页面提供“用于回测”跳转 `/saas/new?pool=<id>`，new.html 取最新真实快照的代码回填“指定股票代码”；提交仍走现有 `/api/jobs`，没有绕开 codes 规范化、股票数上限、全量权限或会员闸。
5. 持续更新：手动刷新接口 + worker token 保护的全量触发接口；不新建平行调度，不伪称已自动日更。日更管线需在数据更新后显式调用该接口，边界写入 09/11。
6. UI 遵守 Quiet Chrome，不新增灰色小字备注，解释用 `tip-trigger`/`data-tip`；375px 无页面横溢，动态文本全部转义。TDD 先红后绿，只跑单元/集成与轻量 SELECT，不运行真实回测。

## 2026-11-21 股票池结果指标与页面体验

1. 保持三入口、最新交易日截面与只读预计算字段语义；结果新增 `indicators` 元数据及每只股票对应值，沿用注册表中文名，不重新计算指标。
2. 向导结果保留 left/right 兼容字段并返回实际左右字段值；NL/YAML 对表达式实际引用的行情/因子返回最新有效值，不再以空左右值代替。
3. 页面复用回测三入口卡与 Quiet Chrome；向导改对齐表单，结果区增加条件概览、股票搜索、动态指标表头、空态和可读状态，不改任务权限或配额。
4. 先补后端指标合同、动态表格及可访问性失败测试；再跑股票池/SaaS/模板 JS/静默失败回归，真实浏览器验证桌面与375px，备份后部署 ECS，不运行回测。

## 2026-11-20 股票池三入口

1. 页面改为NL/向导/YAML三tab；NL复用现有编译器，最终统一StrategySpec entry语义。
2. worker新增YAML最新截面路径：安全闸→引用字段面板→逐股表达式求值→最新日命中；简单向导保留单SQL。
3. API按模式校验condition或YAML，结果不伪造左右值；不占回测历史/次数。
4. TDD覆盖YAML对账、shift/AND、安全拒绝和页面；部署实测向导+YAML，不跑回测。

## 2026-11-20 最新截面股票池

1. 新纯服务模块校验单条件并只读最新行情/因子截面，严格标识符与操作符白名单，空值不命中。
2. 新增轻量stock_pool队列类型，worker绕过回测YAML直接查询并回传名单；不占回测次数/SU/回测历史。
3. SaaS新增登录提交接口与异步页面，复用因子目录、任务归属和轮询；首版单条件、因子对因子/数值。
4. TDD真实库对账+API/worker/UI回归，部署ECS与本机worker；只跑SELECT验收，不跑回测。

## 2026-11-20 冒烟历史隐藏与安全清理

1. 本地列表排除precheck/purpose=smoke；云端结果列表本已只含full，任务列表同步排除。
2. 新增受限清理助手，仅终态冒烟可删受管run/output；保留策略、sidecar和云端摘要。worker仅在上报终态后清理，unknown保留。
3. 云端meta无文件、files完成、failed/canceled后删除对应job上传目录；本地sidecar收尾后清理并去掉失效详情链接。
4. 临时目录TDD，部署ECS app与本机worker/lab，不触发真实回测。

## 2026-11-20 8081列表SSE空值回补

1. 保持既有`strategy_performance.json`直读快路径；仅新SSE键存在但null时复用`build_lab_chart_data`。
2. 旧产物/旧口径不回退，不改历史文件；测试锁定列表与详情数值一致，重启8081核对job379–382对应run。

## 2026-11-19 全量回测与日更互斥

1. 新增标准库`fcntl`文件锁：heavy回测共享、行情/因子日更排他，覆盖认领到回传完整生命周期。
2. heavy槽遇日更只等待、不claim；日更遇在途全量阻塞等待。轻量槽、内存预算与回测语义不变。
3. 日更中心手动quant-ts/indicators/panel-factors复用排他锁；四个systemd自动服务以drop-in的`flock`包装原命令。
4. 先红后绿验证双向互斥与恢复，部署后用锁探针验证，不跑真实回测/日更。

## 2026-11-19 单次回测独立权益

1. 复用 `membership_entitlements` 按订单发放单次权益，补充核销时间与任务关联；单次履约不修改用户 tier/会员期限。
2. 提交正式任务时先走原范围与周期额度，只有将被拒绝且存在有效单次权益时才在同事务行锁核销；记录来源订单并标记 `quota_pool=single`。
3. 单次任务排除会员周期计数与 SU 影子账本；退款区分未使用/已核销，不影响原会员档。
4. 会员中心和9090读取同一权益表展示剩余/已核销数量。TDD 覆盖支付、范围、幂等、次数、SU、退款和展示，不运行真实回测。

## 2026-11-18 Alpha191 策略模板化

1. 新增纯函数生成标准 StrategySpec 字典：alpha 编号、high/low 方向、entry/exit 阈值、持仓与止损均为显式参数。
2. 高秩默认 `entry > -0.2 / exit < -0.5`，低秩使用 `entry < 0.2 / exit > 0.5`；参数和阈值关系 fail fast。
3. CLI 用 `yaml.safe_dump` 输出，写文件不覆盖；不改引擎、不跑回测。
4. TDD 校验与 pv06a 核心字段一致、StrategySpec/YAML Guard 可消费、非法输入拒绝。

## 2026-11-17 上证指数唯一超额口径（取代11-16持有曲线方案）

1. 在 portfolio/benchmark.py 提供上证指数区间收益与超额纯函数/只读取数，报告写盘时统一注入 `benchmark_code/name/return` 与 `excess_return_vs_benchmark`；移除持有收益、持有超额和持有IR的新计算及产物列。
2. lab_result 以净值实际日期对应上证指数曲线为唯一来源，统一chart metrics与列表；worker在持久化产物后取数，summary同步新字段，不再调用任何持有基准补齐。
3. strategy_create、refresh_registry、strategy_fit及API/MCP切换新字段；缺指数一律null，不回退持有收益。
4. 删除策略/个股/重播持有曲线、卡片和旧文案；风险调整α/β/IR在个股页也改以上证指数为基准，区间超额固定上证指数。
5. 先TDD，再跑相关与全量测试、TV全套、真实浏览器；备份并迁移生产全部可迁移results（含118经典与近期EMA），交易/总收益不变，缺指数留空。按长期规则部署ECS，未获批准不commit/push。

## 2026-11-16 策略与个股买入持有对比曲线

- 个股页已有真实K线持有曲线；策略页新增相同宇宙的等权持有时间序列，静态图与重播共用 QREEquityChart，不以汇总标量伪造水平线。
- 新回测可由逐股 buy_hold_equity 构造并缓存；历史迁移以当前行情在PG聚合，确保与首收盘汇总口径同源。空个股文件跳过，最多500点且保留末点。
- 验收含共享图表测试、真实策略/个股浏览器曲线和118经典生产回填；不跑回测。

## 2026-11-16 六项非支付产品功能包

1. 经典策略页增加搜索、收益筛选、最多4项对比；复用 showcase API，不新增结果来源。
2. NL质量页复用 nl_compile_events，展示成功率、缓存、失败分类和每日趋势；9090管理员可见。
3. 持续测试复用 showcase_daily 的 tracking_since/tracking_days/data_until，在经典页显式展示日更状态。
4. 股票适用分析复用 job tag-analysis，增加最小样本过滤与样本数/收益对比，不新跑聚类或回测。
5. 结果页补 JSON/CSV 导出，复用 summary/chart-data 与现有只读分享，权限不变。
6. 免费用户运营复用既有额度/历史/反馈，增加会员预览与上线通知登记；不接支付。

每项先测试后实现、真实浏览器验收、部署ECS；不修改交易计算、不跑全量回测。所有任务同步14号权威Todo与当前状态。

## 2026-11-16 NL 持仓期限与卖出价格确定性修复

- 明确“N日/交易日后卖出”直接规范化 holding.max_holding_days=N；明确“收盘价卖出”写 execution.exit_price=close，不依赖模型自觉遵守。
- StrategySpec 增加 execution.entry_price/exit_price，GUI/CLI 请求读取；显式回测参数优先，安全白名单允许 execution 两键。
- 先失败测试，再跑NL/CLI/安全回归；真实模型只编译不运行回测。支付与真实收费不推进。

## 2026-11-16 Native 下单失败补偿与回调防重放

- 渠道下单异常时本地订单同事务语义关闭并记录 `channel_order_failed`，返回502可读错误，不遗留可支付孤儿单。
- 回调时间戳与服务器相差超过300秒拒绝；记录渠道 event id，重复通知仍由事务幂等履约，不重复发权益。
- 只使用模拟异常与合成签名；不配置商户资料、不调用真实渠道、不发起资金操作。

## 2026-11-16 支付证书轮换与主动对账

- NativeConfig 可选 `QRE_WECHAT_PLATFORM_PUBLIC_KEY_NEXT_PATH`；回调当前证书验签失败时尝试下一证书，双证书均失败仍拒绝。旧配置保持兼容。
- 管理员可触发最近100笔非退款订单主动查单：校验商户/金额，SUCCESS 复用幂等履约；错误与金额/商户不符进入 `payment_reconciliation_issues`，9090展示开放异常数。
- 不自动退款、不下载真实账单、不放宽验签，不在无商户资料时调用渠道。先合成证书与临时库测试，生产不主动触发对账。

## 2026-11-16 会员订单异常恢复

- membership_orders 增加 expires_at/closed_at；创建后30分钟未支付可过期。本人可主动关闭 pending，重复关闭幂等；paid 可重试履约，pending/expired/closed 不可伪装已支付。
- 到期处理写 payment_events 且不重发权益；履约重试复用 fulfill_order 同事务与唯一权益。续费仍从当前到期日与当前时间较晚者顺延。
- 9090 同源增加待支付/过期/关闭计数；不改套餐价格、权限或配额，不接真实交易。先失败测试，再真实临时库验证，无回测。

## 2026-11-16 买入持有首收盘口径与经典结果迁移

- 按用户批准，单股/批量/增量/shared 统一为区间内首个有效复权收盘→最后有效复权收盘；不含交易成本，股票宇宙与策略解耦。
- 经典策略不重跑交易；从现有 summary 的股票集合与结果实际日期读取首末价，重算 buy_hold/excess 及中位数。先3个 dry-run/apply 小样本，再覆盖118个。
- 本地写入逐文件备份+原子替换；生产 results 先备份再事务更新。CF-005 索引误链 job233 改指真实全期 job232；CF-044～046 结果实际从2025-06-26开始，按实际区间重算并单列，不冒充全期。
- 静态 HTML/XLSX 属于历史报告快照，本轮只更新 Web/结构化 JSON/CSV/Markdown；不重跑回测，不改行情。

## 2026-11-16 NL 千帆主模型与 OpenCode Go 备用

- 替换旧失效凭证；千帆 Token Plan 使用 OpenAI 兼容 `/v2/tokenplan/personal`，模型 `deepseek-v4.1-flash-1017`；OpenCode Go 使用官方 `/inference/go/openai/v1`，模型 `deepseek-v4.1-flash`。
- `QRE_NL_LLM_*` 为主模型，新增 `QRE_NL_LLM_BACKUP_*`；只在主模型调用异常时切换，语义修复仍走原回喂链。请求增加真实客户端 UA 与稳定会话头。
- 密钥只写本地/生产受限 env，不进文档或仓库。分别真实编译并人为断开主地址验证备用；相关测试308项。无回测。
- 实测两个供应商都曾把明确“5个交易日后卖出”写成 `max_holding_days: 0`；这是下一项独立语义缺陷，本轮不把连通性等同于策略语义正确。

## 2026-11-16 8081 NL 错配与买入持有基准修复

- NL 入口：点击运行即自动编译当前描述，编译结果才进入校验、冒烟和正式回测；编译失败立即停止。`/api/run` 同步拒绝缺失编译确认的 NL 请求，并在 run 记录保存入口、原文和最终 YAML 绑定信息；YAML/向导旧调用保持兼容。
- 买入持有：同一股票集合与回测区间只由行情决定，固定使用首根开盘到末根收盘，不跟随策略成交价参数；因子不再通过 inner join 删除行情行，缺因子仅产生缺值信号，不截断买入持有区间。
- 验证：先写并运行失败测试，再做最小实现；运行 GUI/装配/单股/增量相关测试、模板 JS 与静默失败守卫。只使用合成数据或小样本，不重跑全量，不修改既有结果。
- 发布后由用户人工验收，未获批准不 commit/push；会员与付费继续暂停。

## 2026-11-16 MCP CLI 短信登录

- `qre-mcp-login` 复用短信登录和 token API，自动建 30 天 token；先发短信再输入，密码/验证码不落盘。
- 本机凭证 0600 原子保存，MCP/导出自动读取，logout 远端吊销+删除。无后端权限/schema变更。
- 模拟上游验证完整链；真实短信需用户本人操作，不自动触发。网页说明同步。

## 2026-11-16 MCP 独立使用说明页

- 公开 `/saas/mcp-guide`，复用既有帮助页布局；覆盖创建 token、客户端、异步流程、九工具、本地导出和权限。
- 入口放个人中心 MCP 页与下拉，不占顶部主导航。验收含模板/页面/JS守卫、公网桌面与375px，无回测。

## 2026-11-16 MCP 本地紧凑结果包

- 新增 `qre-mcp-export`，默认核心文件而非全量逐股产物；SHA-256、partial 清理、原子落盘、不覆盖。
- 结果读取改为账号级，支持同账号换 token/电脑后导出旧任务；9090 显示同源可见范围，他人仍 404。
- 网页/云端 TTL 不变，本地导出不是删除授权。真实 job360 导出后复制本机复核，不跑新回测。

## 2026-11-16 MCP 用户自助接入

- 根因纠正：页面会话是 Authorization Bearer，手工 fetch 不带头才 401；认证实现不改。
- 个人中心新增 MCP 接入：创建/单次明文/复制/清除/列表/吊销，复用 tokens API；9090 已有同源真实计数。
- 验收：模板、Agent API、权限与静默失败测试；真实登录浏览器创建后吊销，不记录明文，不跑回测。

## 2026-11-16 MCP M2：首次异步小样本回测

- 用户明确批准用当前 Kimi Code 做首次 MCP 回测。新增 create research run、单个 screen 提交、状态轮询、聚合四工具；既有校验/结果工具复用。
- 提交固定 `stage=screen/grid={}`，强制幂等键；上游令牌 scope、日/在飞/夜间/研究预算不变。不开放 confirm 或全市场。
- 首测用 2–5 只、近 6 个月，先 validate 再提交；用真实 SDK 驱动公网 `/mcp`，不直接绕过 MCP 调 API。
- 若缺有效 Agent token，只记录阻塞，不读取/打印生产凭证或自建后门。

## 2026-11-16 付费 Remote MCP：M1 公网只读接入

- M0 已提交 `a8fedfb`；M1 将 HTTP 改为每请求使用客户端自己的 Bearer token，服务端无共享 token。
- 新增独立 ECS 8093 服务与 nginx `/mcp`，仅五个只读工具；1MiB 请求体、60rpm、每 IP 5 连接，不暴露其他内部端口。
- 验证：本地公网模式 token 缺失/透传测试、真实 HTTP 客户端、ECS systemd/nginx、公网无凭证拒绝与通用客户端 initialize/list/call。无真实回测。
- 千问平台接入和结算不作为代码完成条件；不能实测时明确记录。

## 2026-11-16 付费 Remote MCP：M0 只读适配层

- 路线与边界：`47_PAID_MCP_ROADMAP_2026-11-16.md`；复用 `/api/agent/v1/*` 的鉴权、配额和结果权限，MCP 不直连数据库、不调用模型、不做投资建议。
- 新增官方 MCP SDK 依赖及独立 `mcp_server` 包；以环境变量注入基址和用户 token。
- 本轮五工具：capabilities、strategy schema、validate（不执行）、result、chart-data；支持 stdio/HTTP，但 HTTP 默认回环，不公网开放。
- 验证：上游全部 mock；真实 SDK 协议 initialize/list/call；错误不泄露 token；不建真实回测、不跑全量。
- 后续 M1 才做 ECS 公网服务/OAuth/平台验收，M2 开放异步提交，M3 接套餐与计费。

## 2026-11-15 本地视频结果直读与公网页面复现

- 目标：视频 agent 在 WSL 直接发现 run、读取结果/个股详情并获得本地页面 URL，不经 ECS、公网账号或人工复制。
- 复用 `8081 /api/lab/runs` 与现有 chart/tag/risk/symbol detail 构建器；增加机器可读链接目录和 run overview，不复制公网数据库。
- 本地页面逐步与 SaaS 共用呈现合同；本地不含登录、会员、分享等公网功能。
- 验收：临时 run API 契约 + 既有全量产物真实读取；页面与公网关键模块一致；不跑新回测。完成后才推进 output_dir、EMA、安全与 NL 清理 1–4。

## 2026-11-15 《我不是股神》按需直读与公网上线

- 采纳 Windows 建议：开局只读抽中的单股及所需因子，不向 ECS 导出全市场快照，不让 ECS 直连行情库。
- 拓扑：浏览器 HTTPS → ECS nginx `/game` → ECS 回环 8092 → WSL 主动 SSH 反向隧道 → WSL 回环 8092 → 本地只读 PG。ECS 不落行情明细，家庭宽带无入站端口。
- 集成 Windows 至 `28034a3` 的 S4/终局总结/换股入口及缓存污染修复；修正 on-demand 终局揭示不复用快照 3650 天偏移。
- WSL 新增单 worker/多线程内部游戏服务、受限反向隧道与 nginx `/game` 转发；owner cookie 在公网启用 Secure。
- 验证：游戏与前端守卫全绿；真实 DB 开局/揭盲/终局 reveal 小样本；nginx -t；公网匿名开局、私有会话、静态资源与主要 SaaS 页面回归。不跑全量回测。


## Task ID: QRE-NL-BATCH-DEFECTS-20261114

- 日期：2026-11-14
- 状态：实施中
- 意图：修复抖音 MACD/KDJ/BOLL 冒烟回测暴露的四个缺陷——
  ① NL「MACD红柱缩短」出场缺 `macdh>0` 前置（绿柱变长也会触发）；
  ② NL「BOLL破上轨/脱离上轨」被拆出 `close<bb_upper` 恒真支路（开仓即平）；
  ③ CLI run_manifest 把 YAML 的 `experiment.market_profile`（ashare_daily_default）覆盖为 "built-in"；
  ④ `universe.exclude_st:true` 在 batch 路径未生效（BatchBacktestRequest 无此字段，cli 从未过滤；full 结果仍含 4 支 ST：002726.SZ/002977.SZ/300352.SZ/002207.SZ）。
- 实施边界：
  - `gui/nl_semantics.py` 新增 `indicator_semantic_issues(mapping, description)`（与 cross 闸同款 issue dict），`nl_compiler._validate_and_correct` 并列接入，复用回喂+硬闸（新 code `semantic_indicator_invalid`，与 `semantic_cross_missing` 区分）；`SEMANTIC_DICTIONARY` 补 MACD 柱（红柱=macdh>0、绿柱转红柱=macdh 上穿 0、红柱缩短=canonical）与 BOLL（上轨=bbu_20_2_0_2_0、破上轨/脱离上轨）条目。
  - `strategy/spec.py` 加 `market_profile` 字段（experiment.get，默认 None）；`apps/cli.py` single/batch/shared 三路径 profile 取 CLI flag > YAML，manifest 三处如实记录；名字→路径解析按 config/loader.py 实际情况最小改动。
  - `apps/cli.py` batch 在 pool 过滤后统一按 metadata `is_st` 布尔列过滤（与 preflight 同款）；顺手核对 compiler.py / agent_api.py 的 exclude_st 默认值；若本地库 4 支 ST 漏标则加 name 含 ST 兜底并同步 preflight。
  - 不重跑已完成的 100 股任务；不跑全量；equity 首日 9100000 vs 10000000 观察项不在本任务范围；KDJ>50入/<70出 是用户原文矛盾，不擅改。
- Validation：新增 `tests/test_nl_indicator_semantics.py`（stub LLM，RED→GREEN）；小样本（十来支、含 4 支 ST）本地 backtest 验证 manifest 记录与 ST 过滤；`uv run pytest` 相关测试全绿；写 10 并同步 05/09/04/11。

## Task ID: QRE-ECS-MEMORY-GUARDRAILS-003

- 日期：2026-11-13
- 状态：已实施并验证（2026-11-13 22:47；F-25 swap 与服务器升配暂缓）

### 意图

`/api/results` 的内存治本已部署，本轮补两条系统护栏：把 `qre-saas` 从
`MemoryMax=1GiB` 收紧到 `MemoryMax=800M` + `MemoryHigh=650M`，避免单个服务先把
1.6GB 整机拖入 global OOM；停用已确认无容器负载的 docker/containerd 及 tuned/multipathd，
释放约 180MB 常驻内存。fail2ban 保留，swap 不新增。

### 边界与回退

- 只改 ECS systemd 配置与服务启停，不改仓库代码、数据库 schema、回测任务或 nginx。
- 使用 `/etc/systemd/system/qre-saas.service.d/memory.conf` drop-in，不直接覆盖发行 unit；
  回退为删除该文件后 `daemon-reload` + `restart`。
- 停用前复核 docker 无运行容器；只 stop/disable，不删除二进制、镜像、容器或数据。
  回退为对原服务逐一 `enable --now`。
- 若收紧后出现新的 cgroup OOM，先恢复 1GiB，不借扩容或 swap 掩盖接口问题。

### Validation

- 实施前：`MemoryMax=1073741824`、`MemoryHigh=infinity`、MemoryCurrent=159326208；
  docker/containerd/tuned/multipathd 均 active+enabled，docker 无运行容器；fail2ban 保留。
- drop-in 生效：`MemoryMax=838860800`、`MemoryHigh=681574400`；六个目标 unit 均
  inactive+disabled，fail2ban 仍 active+enabled，未删除任何容器或数据。
- 整机 `free -m`：used **770→658MB**，available **842→954MB**（服务刚停用后瞬时曾为
  625/987MB）；Swap 仍为 0，符合用户「暂不扩容」要求。
- `qre-saas` active/running、NRestarts=0、MemoryCurrent=124538880（约 118.8MiB）；
  `/saas/`、`/saas/login`、`/saas/showcase` 均 200，匿名 `/api/results` 401。
- 22:47 以来 kernel 无 OOM/killed process；服务日志唯一 ERROR 为既有
  `/var/www/.gunicorn` 权限噪声，无 traceback。生产登录态页面仍待用户浏览器复核。

## Task ID: QRE-SAAS-RESULTS-PAGINATION-002

- 日期：2026-11-13
- 状态：已实现 + 已部署 ECS（2026-11-13 20:44）+ 105 passed，未 commit

### 意图

用户否决「只取 metrics 子路径」这层治标修复：读自己的回测记录不该把服务器打崩，
用户量增长后并发打开经典策略只会崩得更快，ECS 并不承担计算任务。
OOM-001 把单行 1.1 MB 压到 440 B 是对的，但 `api_results_list` 仍**全量取行**
再在 Python 侧排序 / 计数 / 切片 —— 单请求内存仍随「该用户名下记录总数」线性增长
（uid=6 已 130 条，且无上限）。

本轮把分页真正下推 Postgres：`ORDER BY` / `LIMIT` / `OFFSET` / `COUNT` 全在 SQL 侧完成，
**单请求内存上界只与 `page_size` 成正比（≤100 行 × 约 440 B metrics），与记录总数无关**。
顺带把 `api_strategy_detail` 的整列 `r.chart_data`
（已有 LIMIT 100，但 100 × 最坏 1.1 MB ≈ 110 MB/请求）改为同样只取 `-> 'metrics'`。

### 边界

- 不改 schema、不改回测引擎、不改结果写入侧；不新增路由、不动 decorator 叠加块（A-12 前科）。
- 响应 JSON 字段与语义逐字不变，前端零改动（唯一列表消费方 `templates/_records_scripts.html:177`）。
- `sort` / `order` 只允许白名单常量拼进 SQL；`uid` / `limit` / `offset` 一律绑定参数。
- **保留既有 NULL 排序语义**（反直觉但是现存契约）：旧 Python
  `sort(key=(is None, value), reverse=)` 等价于 desc → NULLS FIRST、asc → NULLS LAST。
  SQL 用显式 `NULLS FIRST/LAST` 对齐，不「顺手修正」；语义是否合理可另议。
- 排序追加 `j.id` 次级 tiebreaker：旧实现靠 Python 稳定排序 + SQL 任意序兜底，
  下推后必须确定性排序，否则翻页会重复 / 漏行。
- `total` 用独立 `COUNT(*)`，且**保留 `JOIN strategies s`**（主查询是 INNER JOIN），
  语义与现状逐字等价；`results.job_id` 有唯一约束（生产 `results_job_id_key` 实测），
  LEFT JOIN 一对一不放大计数。`excess_return` 生产实测 255/258 非空、0 行非数字，
  `::double precision` 安全，仍按防御性 `NULLIF(...,'')` 包一层。
- `page_size` 上限 100 保留；`showcase` 标记只查当页 job_id（空页跳过查询）。

### 下一条目（明确不在本轮范围）

- `_result_cols(engine)`（app.py:3986）仍整列取 `r.chart_data` / `r.artifacts`。
  被 `_load_job_for_user` / `_load_job_for_guest` / `_load_job_public` 共用，
  三者都 `.mappings().first()` → 单行，1.1 MB/请求是浪费但非 OOM 主因；
  且 chart-data 接口必须整列，其余 tag-analysis / cumret / benchmarks 只取子键。
  方向：加 `light_keys` 参数或另开 `_result_cols_light`，需逐接口核对，单独开条目。
- 待查：`_ensure_result_contract_column(engine)` / `_ensure_signal_tables(engine)`
  每请求都调，是否有重复 DDL / 目录扫描开销。本轮不深挖。
- `sort=excess_return` 的 ORDER BY jsonb `->` 需对全部 130 行 detoast，实测约 800ms；
  worker 内存已有界，但 DB CPU/IO 仍随记录总数线性增长。未来把 `excess_return`
  落成真实列/生成列并建索引，本轮不做。

### Validation

- `uv run pytest tests/test_gui_saas.py tests/test_no_silent_failure_patterns.py -q`
  → **105 passed in 13.50s**。新增 `test_list_pagination_multi_page_and_nulls`：
  验证 total=3、每页 1 条、三页 job_id 不重叠且完整，desc 首条 `excess_return=None`，
  asc 前两条非 None；源码断言覆盖 SQL 子路径、LIMIT/OFFSET、COUNT 与 detail LIMIT 100。
- 生产 psql 小样本（uid=6 / kind='full'）：created_at DESC/ASC 各 20 行，
  **11.462ms / 0.941ms**；excess_return DESC NULLS FIRST 20 行 **824.084ms**，
  首行 id=298 为空，随后 282=0.6302、303=0.5954、329=0.4973；
  ASC NULLS LAST 20 行 **774.917ms**，页内无 NULL，cast 未报错。
- COUNT **130**（6.941ms）；连续两页 `p1_n=20, p2_n=20, overlap=0`（3.430ms）。
- 当页 metrics **8716 B**，当页 params+summary+metrics **30 kB**；旧路径整列全量 **135 MB**，
  单请求传输量约 **4600 倍**下降。
- 部署：备份 `app.py.bak-2026-11-13-2044`；覆盖前生产 md5 `f729a368…`，
  覆盖后本地=生产 md5 `86e9ab488751d8a7d2a82406c561fddc`，5429 行 / 278545 字节。
  `qre-saas` active、`NRestarts=0`、`MemoryCurrent=146452480`（约 139.7 MiB）；
  `/saas/` 200（0.097s），匿名 `/api/results` 401；`journalctl -k` 无新 OOM。
  日志唯一 ERROR 为既有 `/var/www/.gunicorn` 权限噪声，无 traceback。
- **生产登录态 `/api/results` 未实测，待用户浏览器以 `17157845743` 复核。**

## Task ID: QRE-SAAS-RESULTS-LIST-OOM-001

- 日期：2026-11-13
- 状态：第一轮已实现并部署 ECS；分页治本由 OOM-002 承接，未 commit

### 意图

`GET /api/results` 列表接口目前把 `results.chart_data` 整列读进内存，只为取其中的
`metrics` 子对象。生产 uid=6（`17157845743`）名下 130 条 `kind='full'` 结果，
`chart_data` 合计 135 MB、单行最大 1191 kB；psycopg 解析 JSON 会再膨胀 3–5 倍，
worker 直接被吃到 955 MB 并触发 OOM（11/13 19:44:23，nginx 报
`upstream prematurely closed connection`，用户侧表现为「加载失败，请稍后重试」）。

改为在 SQL 里只取子路径 `(r.chart_data -> 'metrics') AS chart_metrics`，
实测每行 432–440 bytes，对最大行约 2700 倍压缩。列表接口不再触碰逐日权益曲线。

### 边界

- 不改数据库 schema、不改回测引擎、不改结果写入侧。
- 不改响应 JSON 的字段与语义（仍返回 `excess_return` 等既有字段），前端零改动。
- 不动详情接口 `/api/results/<id>/chart-data`（详情页确实需要整条曲线）。
- 本次不引入 SQL 分页：`sort=excess_return` 在 Python 侧全量排序、`total = len(items)`
  需全量计数，分页改造已由 `QRE-SAAS-RESULTS-PAGINATION-002` 完成。`page_size` 上限 100 保留。
- 不新增路由、不动 decorator 叠加块（A-12 前科）。

### Validation

- 新增源码级回归 `tests/test_gui_saas.py::test_results_list_does_not_load_full_chart_data`：
  断言 handler 内出现 `chart_data -> 'metrics'`，且不出现 `r.chart_data,` 与 `row["chart_data"]`。
- `uv run pytest tests/test_gui_saas.py tests/test_no_silent_failure_patterns.py -q`
  → **103 passed in 13.00s**（含 A-12 showcase 同族回归）。
- 部署后 `systemctl show qre-saas -p MemoryCurrent` 实测 **145MiB → 约 122MiB**；
  `sudo -n journalctl -k --since "-15min" | grep -i -E "oom|killed process"` 无输出，无新 OOM。
- （待办）用户浏览器以管理员账号再点一次「回测记录」，确认列表正常渲染。

## 2026-11-03 缠论结构策略 A 股日线首版

- 立项合同：`change_requests/CR-2026-11-03_chanlun_structure_backtest.md`。
- 公网同步：生产 `app.py/lab_result.py/cloud_schema.sql` 已与本地逐字节一致；生产 results 新列与 CF-001~005 summary/result_contract/result_files 已只读对账，无需覆盖本地代码。
- 实现拆分：①独立 ChanLun 配置与结构分析器（有效K→分型→笔→线段→中枢→背驰→B1/B2/B3）；②逐 bar 因果信号适配；③StrategySpec/runner 只走显式 `strategy_type=chanlun_structure`；④动态止损/2R止盈扩展现有单标的与 batch 路径，输出形状不变。
- 因果红线：分型/笔按确认日可见，不回填至极值日；MACD/ATR 使用输入列；默认 T+1 open；首版只做多、不滚仓、不做 tick/周五语义。
- 验证：核心合成 fixtures + 确认滞后/无未来函数 + 配置校验 + 既有向量/模拟器回归；真实只跑小样本，CF 重负载期间不跑全量 pytest 或全市场。
- 完成定义：统一 YAML 可提交，现有报告合同与 summary 键不变，结构诊断可追溯，定向测试通过并记录实际验证范围；不宣称原 EA 5000 根数量或收益已复现。

## Task ID

CF-005/job232 全市场全期内存失败最小修复（2026-11-03，用户显式指派；未 commit/未部署）

## 背景与证据

`bo04a_darvas_box_breakout` 全市场全期作业子进程 RSS 10189MB，超过 `slots.py` 早停线 9830MB（12GB×80%）且持续上升，`error_class=engine_error`。两次现场 `/tmp/qre-worker-job232-iv32sqlg`（第 2 次）与 `gccnfedo`（第 1 次）各 1.3G。artifacts 含 5201 个逐股目录 + 9 个文件，缺 `full_market_equity_curve.csv`、`drawdown_curve.csv`、`trades_ledger.csv`、`round_trips.csv`、`symbol_performance.csv`、`strategy_performance.json`、`backtest_report.xlsx/html`。第 2 次写出时序：`summary.csv` 04:57:11 → window M/Q/Y 04:57:35–51 → `rolling_summary_20.csv` 04:58:02 → `symbol_month_returns.csv` 04:58:09 → 两张 png 05:28:33 → `progress.json` 05:29:50 后被杀；失败点在全市场汇总写出（ledger / round-trips / equity-curve / excel）。

## 根因

1. `io.py::write_batch_result` 把 5201 条逐股曲线物化成 dict 常驻，22.1M 行 ≈2.8GB。
2. `analytics.py::_collect_window_return_rows` 每次全量 concat 再 groupby；M/Q/Y + `symbol_month_returns` 共四次，每次一份 22M 行拷贝。
3. `full_market_report.py::build_full_market_equity_curve` 全量 concat（22M×6）→ 排序 → 再复制 cur/prev/merge，多份 22M 行拷贝，最终只输出 ~4247 行。
4. `write_full_market_excel` 用 openpyxl 普通模式 `ws.append` + 逐 cell `number_format`：TradesLedger ~140 万×20 + RoundTrips ~140 万×22 ≈ 5500 万 cell 对象，无界增长，是 RSS 10.19GB 直接来源。
5. `build_trades_ledger` / `build_round_trips` 逐股 `to_dict("records")` 累积全局 list 再建 DataFrame；round_trips 在 records 循环内 `getattr(single_result, "equity_curve")`，磁盘代理每次重读 CSV。

## 实施方案（最小修复，口径不变）

- `io.py`：新增 `_LazyEquityCurves(Mapping)`，`write_batch_result` 以读时映射替代 dict。
- `analytics.py`：`_collect_window_return_rows` 逐股 `to_period` + groupby(sort=False) 生成小帧后 concat；类型注解改 `Mapping`。
- `full_market_report.py`：新增 `_REPORT_CHUNK_SYMBOLS = 250`（只影响内存，不影响口径/行序）；equity curve batch 分支改两趟分块——第一趟收集全局交易日，第二趟每 250 只 concat 并累加 totals / position_count / 交集日收益分子分母；ledger 与 round-trips 每 250 只 flush 成帧再 concat；round-trips 的 equity curve 读取提到 records 循环外；Excel 改 `Workbook(write_only=True)` + `WriteOnlyCell`，数字格式仍逐列应用，图片仍 `add_image`。
- 不动：统计口径（按日求和、`position_count=(position_quantity>0).groupby(trade_date).sum()`、交集日收益、逐日累计收益）、列/文件名/目录结构、`streaming_batch.py` 的 250 分块、内存上限、`stock_daily`。

## 验证

- 定向 9 文件 **206 passed**；新增：analytics lazy Mapping + NaT 行与 risk 模块 oracle 等价 1 例；equity curve 分块与旧整份实现逐值一致 3 例；row-table 分块与不分组一致 2 例。
- 全量 `uv run pytest -q` **3595 passed, 33 skipped, 20 warnings in 203s**（零失败；warnings 为既有 arch/scipy/fork 告警）；`scripts/check-progress-docs.sh` 通过。
- 合成 400 股×480 日（本地合成，非真实回测）：Excel 96k 行 peak 869.4MB → 223.6MB；equity curve tracemalloc peak 在 100/200/400 股下旧 12.9/25.4/50.4MB、新 15.9/31.5/39.3MB（chunk=50 时 ≈10–12MB 恒定）；window 旧含 dict 物化 12.6/50.1MB → 新 1.2/3.7MB。
- 未验证：真实 100 股两年样本、全量回测、生产部署；主 Agent 须先跑小样本再恢复 CF-005。

## CF 本人账号归属（2026-11-02）

目标：全部 CF job/result/strategy 归 user 6，运行中任务也可在本人账号查看；迁移后恢复不得重复建单。实现：预检+备份事务、持久 CF→job 映射、只读 SQL 终态轮询。验收：227/228 owner=6，重复 229 canceled，恢复仍 job228，定向 28 passed。

## Task ID

项目瘦身与模块边界整理（2026-11-02，用户明确授权）

## 实施方案

- 仅删除可再生缓存：`.pytest_cache`、`__pycache__`、`.pyc` 与 IDE 缓存；不删除虚拟环境、浏览器运行时、测试数据、回测产物或 TV 验收证据。
- 将已收官的 TradingView 往返文档移入 `docs/agent/archive/tradingview/`，保留全文与 Git 历史，不做有损合并。
- 将短视频演示手册移至 `docs/auxiliary/video/`，与经典策略执行合同分开。
- 精简根 `AGENTS.md` 的过期必读清单，新增统一文档索引，明确引擎、UI、辅助资产边界。
- 正在运行的 CF 队列及其脚本、状态文件、产物不移动；运行时代码目录不重构。

## 验证

确认缓存路径均被 Git 忽略；118 项视频 CSV 完整；所有移动的 Markdown 仍可定位；CF 后台进程与结果文件保持正常；最后检查 `git status` 和文档门禁。

## Task ID

CF-001/job227 网关 HTML 瞬断修复：driver 命令级瞬断重试 + 可恢复轮询
（2026-11-03，step5review）

## Created By

step5review 实施子代理（用户既定授权；主 Agent 处理 max_positions=0 默认参数改动，
fullscale.py 的 `max_positions: 0` 改动未触碰）

## 根因

CF-001/job227 全量驱动等待约 2.6 小时后失败，非策略失败：`driver.py::Browser.evaluate`
收到 WebBridge **命令级** `extension_error`——`evaluate: SyntaxError: Unexpected
token '<', "<html>... is not valid JSON`。链路：页面 `apiFetch` 收到网关/代理返回的
**HTML 错误页**（非 JSON），JS `await r.json()` 抛 SyntaxError，WebBridge 把它包装成
`ok=false` 命令级错误上抛；driver 对命令级错误一律立即 `RuntimeError(payload)`，
一次瞬断即杀死整个 CF（已跑 2.6 小时的队列作废）。同类瞬态还包括 Failed to fetch /
网关状态串，以及 daemon/代理层直接返回 HTML body（driver 侧 `json.load` 抛
JSONDecodeError）。

## 实现

- `scripts/classic_catalog/driver.py`：
  - 新增 `_TRANSIENT_COMMAND_PATTERNS` + `_is_transient_command_error()`：命令级
    错误按 message 特征分瞬断（HTML/JSON.parse、Failed to fetch、NetworkError、
    Load failed、Bad Gateway、Service Unavailable、Gateway Timeout、timeout 等）
    与确定性（JS 逻辑异常、业务拒绝）两类。
  - `Browser.evaluate` 重试循环扩展到**两层瞬断**：①传输层（连接/超时/502/503/504/
    非 JSON body 的 JSONDecodeError）；②命令层瞬断。上限、退避（0.5s 倍增+抖动）
    与既有传输层重试一致（5 次 / 总睡眠 ≤~7.5s）；确定性命令错误与 4xx 不重试；
    重试耗尽抛含次数的明确 RuntimeError。
  - `Browser.wait()` 增加 `sleep` 注入参数（默认 `time.sleep`，向后兼容），轮询本身
    因 evaluate 内建重试而**可恢复**——等待期瞬断不再杀死等待。
  - 幂等不变：重试重发同一 evaluate 请求体（idempotency_key 不变），提交重试不重复
    建单（既有测试锁定）。
- 只改 classic_catalog 驱动/测试；fullscale.py、worker、生产业务代码零改动。

## 验证

```bash
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest \
  tests/test_classic_catalog_driver.py tests/test_classic_catalog_inventory.py \
  tests/test_classic_catalog_report.py -q -p no:randomly
# 28 passed（新增 10 例：HTML/JSON SyntaxError×恢复/耗尽、Failed to fetch、
# 网关状态串、非瞬断命令错误不重试×2、daemon 层 HTML body 恢复/耗尽、
# wait 轮询瞬断恢复、wait 超时仍抛）
```

只读核查 job227：首次 `queued`（progress 0）→ 复查已转 `running`（worker 已认领，
无需重建）。未新建任何 job。

## Task ID

CF-001 启动失败修复：WebBridge 会话重建 + driver Browser.evaluate 瞬断重试
（2026-11-03，step5review）

## Created By

step5review 实施子代理（用户自动修复授权；主 Agent 会启动 CF-001）

## 根因

CF-001 在任何公网 job 创建前失败：`scripts/classic_catalog/driver.py` 的
`Browser.evaluate` 首调即 `HTTP Error 502 Bad Gateway`。属浏览器驱动/会话基础
设施问题，不是策略回测失败。核查：WebBridge daemon 正常（`/command` 200），但
`classic-catalog-smoke` 会话 **tab 列表为空**（会话标签已丢失），evaluate 无
目标可执行 → 502。次要缺陷：driver 的 evaluate 是单发 urlopen，任何传输层
瞬断（502/503/连接重置/超时）都会直接终止整个 CF。

## 实现

- 会话重建（一次性运维动作，非代码）：同 session `classic-catalog-smoke`
  导航 `https://aguhuice.com/saas/new`（newTab），核验 `apiFetch` 可用、
  `/api/saas/me` 200（专用测试账号 classic-final-…@example.invalid，member，
  未读取任何用户凭证）、wizard 预览 `strategyYaml` 就绪。driver 的 Browser
  端到端复跑通过。
- `scripts/classic_catalog/driver.py`：`Browser.evaluate` 增加**有限重试**——
  仅传输层错误（URLError/连接重置/超时/OSError）与 HTTP 502/503/504；
  最多 5 次，退避 0.5s 倍增 + ≤0.25s 抖动（总睡眠 ≤ ~7.5s）；命令级错误
  （payload ok=false）与 4xx 不重试（确定性失败）。`Browser` 新增
  `max_attempts`/`sleep` 注入参数（测试用）。**幂等保护**：重试重发的是同一
  evaluate 请求体（含 `idempotency_key: classic-20261103-<id>-v4` 不变），
  服务端按 (user_id, idempotency_key) 去重返回同一 job——提交重试不会重复建单；
  测试断言重试前后请求体逐字节一致。
- 只改 classic_catalog 驱动/测试；worker 与生产业务代码零改动。

## 验证

```bash
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest \
  tests/test_classic_catalog_driver.py tests/test_classic_catalog_inventory.py \
  tests/test_classic_catalog_report.py -q -p no:randomly
# 18 passed（新增 10 例：502/503/连接重置/超时瞬断恢复、超上限明确失败、
# 命令级错误与 4xx 不重试、退避有界、提交重试幂等键不变）
```

端到端（只读，不建单）：driver Browser 对重建会话 evaluate `/api/saas/me`
→ 200；tab 在 /saas/new 且 strategyYaml 就绪。

## Task ID

P0-10 安全调度实施：峰值预算记账 + heavy 限流 + RSS 早停 + 子进程 12GB 对齐
（2026-11-03，step5review；依据 `35_CAPACITY_MODEL_2026-11-03.md`）

## Created By

step5review 实施子代理（用户授权自动修复；主 Agent 验收后统一部署并重启 worker，再启动 CF）

## 目标与边界

为 CF-001~118 全期全量队列提供不越 R-MEM-001 红线的运行环境：
1) 峰值预算纯函数（35 号包络模型：未知全市场规划值 ≈17.5GB；低/中/高换手分档）；
2) 未知全市场 heavy 每 worker 同时最多 1 个；轻任务隔离不变；认领前在途预算记账；
3) RSS 早停：超 12GB 子进程预算 80% 且持续上升 → 主动终止 + 可读资源配额错误；
4) 子进程默认 `QRE_WORKER_CHILD_MEM_GB` 14→12（R-MEM-001 规则 2）；超限允许可读
   失败，禁止提高上限绕过（尾段分块修复留 CF 后续）；
5) 不改 cgroup（生产 `qre-saas-worker.service` system 级 MemoryMax=18G 已实测生效）；
6) P0-9 分片上传/清理/progress=100/reaper 行为不回退。
边界：不重构 Web/API（零端点变更）；不跑真实压力测试（RSS 看门狗用合成轨迹）；
不部署/重启/commit。

## 实现

- 新模块 `worker/capacity.py`（纯函数零 IO）：
  - `estimate_peak_budget(trades)`：实测包络（item2 6.30/item1 6.38/item3 13.97 GB）
    × 1.25 余量；trades=None（未知策略）→ 最坏包络 ≈17.5GB；>50 万笔按 17,745 B/笔
    外推（标注未验证，仅方向性）；1 位小数与 35 §2.3 预算表逐字一致。
  - `peak_tier` / `job_tier` / `job_admission`：worker 侧任务分级（与服务端
    `classify_job_weight` 同口径镜像：smoke/≤5 显式标的 → light 1.5GB；板块/全市场/
    多标的 → heavy 13.97GB **实测包络**——准入不重复计余量，余量由 RSS 早停 +
    RLIMIT_AS + cgroup 三层提供）。
  - `BudgetLedger`：线程安全在途记账（try_reserve 原子预留 → claim → commit 按真实
    档位定账 → release），含 1e-9 浮点容差。
  - `rss_watchdog_verdict` / `early_abort_threshold_mb`：末值严格超阈值 + 尾部窗口
    无回落 + 至少一段严格上升 → 终止；平台/单次尖峰不误杀。
- `worker/slots.py`：`DEFAULT_CHILD_MEM_LIMIT_GB` 14→12（R-MEM-001 规则 2）；
  新增 `_child_rss_mb`（/proc/<pid>/status VmRSS）；`execute_job_subprocess` 新增
  `rss_fn/rss_limit_mb/rss_poll_seconds`（测试注入点 + 默认 30s 采样），看门狗命中 →
  terminate + 可读「资源配额（早停）」RuntimeError。
- `worker/daemon.py`：`WorkerDaemon(worker_budget_gb=…)`（默认 15.5GB = 23.5GiB −
  PG 5.4 − 系统 ~2.5，env 可覆盖）+ `BudgetLedger`；`_slot_loop` 认领前按槽位类型
  最坏假设预算原子预留（重槽 13.97/轻槽 1.5），claim 后按任务真实档位定账，
  claim 异常/空轮询/任务结束释放占位；`_slot_set` 执行期间带 budget_gb/tier
  （additive，空闲不写键）；status 上报 limits 增 `worker_budget_gb`。

## 验证

```bash
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest tests/test_worker_capacity.py \
  tests/test_worker_slot_budget.py tests/test_worker_slots.py -q -p no:randomly
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest -q -p no:randomly   # 全量
bash scripts/check-progress-docs.sh
bash scripts/git-finalize-check.sh
```

## 与 35 号模型的关系/偏差

- 35 §6 待裁决 1（R-MEM-001 12GB vs 实测 13.97GB）：本实施按「允许可读失败」落地
  （裁决选项 a 的工程侧）——未知全市场全期任务超过 12GB 时落 MemoryError/早停错误，
  **不再静默 OOM 或提高上限**；是否给实测族例外仍留用户裁决。
- 35 §2.4「一个未知全市场 + 一个轻任务」的操作点由记账复现（13.97+1.5=15.47 ≤ 15.5）。

## Task ID

经典策略冒烟 wizard 失败自动修复：向导生成 YAML 补 holding 节（2026-11-03，step5review）

## Created By

step5review 实施子代理（用户 2026-11-03 明确授权，无需逐项询问；主 Agent 验收后统一部署 ECS）

## 根因

118 策略 100 股×两年公网冒烟：104 completed / 14 failed，失败全部是 wizard 入口可表达
策略，错误统一 `RuntimeError: 回测失败：holding section is required`。
`new.html` 的 `refreshWizard()` 生成 experiment/data/universe/signal/evaluation 五节，
**没有 holding**；`strategies/spec.py::_mapping` 要求 holding 节必须存在（引擎硬约束），
统一 params 的 `max_holding_days=20` 只覆盖运行期、不弥补 YAML 结构缺失。
服务端同源生成器 `gui/factor_wizard.build_strategy_yaml` 一直带 holding——
只有浏览器 JS 生成器漏了。

## 目标与边界

- 最小修复：`refreshWizard()` 生成的 YAML 自带合法 holding 节，天数取回测参数区
  `#p-holding` **同一权威源**（不发明第二套参数源）；留空 = 不限（0），与
  `buildParams` 既有口径一致；默认 20 与 UI 输入框/服务端生成器默认值一致。
- 不改 NL/YAML 入口、不改引擎、不改 wizard_state 还原语义、不改服务端生成器。
- 不跑真实全量回测；不自行部署/commit/push；不动 P0-9 业务代码与 classic_catalog 脚本。

## 实现

- `src/quant_research_engine/gui/saas/templates/new.html::refreshWizard()`：signal 与
  evaluation 之间插入 `holding:` + `max_holding_days: <#p-holding 或 0>`。
  提交路径 `applyName()` 的注入守卫（无 max_holding_days 才注入）天然幂等，不重复注入。
- 测试 `tests/test_saas_wizard_yaml_holding.py`（6 例，node vm 跑**真实模板抽取的
  生成器函数**）：默认 20 且过 `security.yaml_guard.validate_strategy_yaml`；清空=0
  且过闸；常量右值条件共存过闸；applyName 不重复注入；UI 默认值==服务端
  `build_strategy_yaml` holding_days 默认值（单源锁）；服务端生成器回归。
- `tests/test_saas_factor_picker.py` DOM 底座补注册 `#p-holding`（真实页面固有元素，
  此前 harness 遗漏导致 refreshWizard 读空值）。

## 验证

```bash
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest tests/test_saas_wizard_yaml_holding.py \
  tests/test_saas_factor_picker.py tests/test_template_inline_js_syntax.py \
  tests/test_gui_factor_wizard.py tests/test_gui_saas_pages.py tests/test_gui_lab.py -q -p no:randomly
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest -q -p no:randomly   # 全量
bash scripts/check-progress-docs.sh
bash scripts/git-finalize-check.sh
```

## 已知遗留（同族潜在问题，未在本修复扩大范围）

`gui/templates/lab.html`（8081 本地控制台）的 `buildYamlPreview()` 同样不生 holding，
但其提交路径（`applyName` 同款注入，param-holding 默认 20）会补上，仅「清空持仓」
时潜在复现；公网链路不受影响。建议主 Agent 裁决是否同批修 lab.html。

## Task ID

P0-5 经典策略公网三入口与统一冒烟（2026-11-03，Kimi）

## 实施计划

完整计划、统一参数和 S0–S4 验收门见
`docs/agent/34_CLASSIC_CATALOG_PUBLIC_SMOKE_2026-11-03.md`。
当前只实施 S0 策略/因子盘点与 S1 可复跑测试基建；先三入口各 1 个、5 股短区间微样本，
全绿后才扩至当前 118 个策略的固定 100 股两年冒烟。全期全量未授权，不自动补因子或修改行情库。
代码/脚本变更须补测试、更新 04/05/09/10，主 Agent 验证后按需部署；不自行 commit/push。

## 历史任务（保留）

## Task ID

CR-2026-11-03 NL 语义优化与转义项目（S1 穿越语义 / S2 因子存在性预检 / S3 语义字典与规范化输出 / S4 真实冒烟与回归）

## Created By

step5review（agent-209）实施（2026-11-03，用户最高优先，主 Agent 验收后部署提交）

## 目标与边界

1. 中文「上穿/下穿/金叉/死叉」必须编译成带 `.shift(1)` 的穿越事件，
   不再被降级成当日状态（旧口径产物：item1 76,511 笔 / item3 504,183 笔错误交易）。
2. 「大于/小于/高于/低于」等持续状态语义不得被误加 `.shift(1)`。
3. 因子表/列写错要在提交前（validate + NL 编译后处理）就被拦下并给出候选。
4. 同一中文描述重复编译产出一致的 canonical YAML；缓存版本随语义口径 bump。
5. **不改引擎、不改 wizard/YAML 入口行为**；禁止编造因子名；只做小样本验证。

## 实现

- 新模块 `gui/nl_semantics.py`（纯函数）：穿越词表、`cross_semantic_issues()`
  编译后语义校验、`cross_fix_prompt()` 修复回路、`format_semantic_error()`、
  `SEMANTIC_DICTIONARY` canonical 中文术语表、`canonical_yaml_text()` 确定性
  YAML 规范化。
- `gui/nl_compiler.py`：`_DSL_DOC` 重写（删除「上穿请改写为当周期比较」旧约束，
  改为穿越事件必须 `.shift(1)` + canonical 模式 + MACD 金叉=DIF 上穿 DEA）；
  few-shot 增示例 3（SMA5×SMA200）与示例 4（MACD 金叉死叉）；编译后语义硬闸
  （回喂修复 → 仍不合法返回 `semantic_cross_missing`）；输出 canonical 化。
- `gui/saas/nl_compile_support.py`：`NL_COMPILER_CACHE_VERSION` → `2026-11-03.1`。
- `gui/engine.py::validate_yaml(yaml_text, column_lookup=None)`：可选因子存在性
  校验（不传 = 既有行为，wizard 路径零变化）；`gui/factor_correction.py` 新增
  `factor_existence_issues()` / `format_factor_existence_error()`（复用别名与
  注册表纠错层给候选）；`gui/strategy_lab_routes.py::/api/validate` 与
  `gui/saas/agent_api.py::/validate` 接入（DB 优先、目录快照兜底）。
- `gui/saas/ops_support.py` + `console.html`：新增 `semantic_cross_missing`
  失败分类标签。

## 验证

```bash
uv run pytest tests/test_nl_semantics.py tests/test_nl_semantics_golden.py -q -p no:randomly
uv run pytest tests/test_gui_nl_compiler.py tests/test_nl_factor_pipeline.py \
  tests/test_gui_factor_correction.py tests/test_gui_app.py tests/test_gui_engine.py \
  tests/test_saas_agent_api.py tests/test_saas_nl_compile_cache.py \
  tests/test_nl_input_guard.py tests/test_saas_public_beta_ops.py -q -p no:randomly
uv run pytest -q -p no:randomly          # 全量
.venv/bin/python .tmp/nl_smoke_real.py   # 三条真实 DeepSeek 编译（证据 .tmp/nl-semantics-smoke-2026-11-03.log）
```

golden dataset：`tests/fixtures/nl_semantics/golden_cases.yaml`（9 例中文描述 →
期望 YAML 结构，含/不含 `.shift(1)`、因子列名、是否穿越事件）。

## Task ID

Builder 通道 crosses_above/crosses_below 真实穿越语义修复（2026-11-03，step5review 实施子代理）

## Created By

step5review 实施子代理（用户 2026-11-03 明确布置；主 Agent 验收后统一部署与提交）

## 目标与边界

1. 高层 Builder / entry YAML 的 `crosses_above`/`crosses_below` 必须编译成带
   `.shift(1)` 的真实穿越事件，不再降级成当日 `>`/`<` 并只发 warning。
2. 复用 `gui/nl_semantics.py` 的 `CROSS_CANONICAL` 权威口径（Builder 与 NL
   单一口径来源），不另造一套写法。
3. 「大于/小于」等持续状态语义不得被误加 `.shift(1)`。
4. 公开 YAML/Builder API 形状不变；不做扩大重构；只做单元/合成小样本验证，
   不跑全量回测、不碰数据库、不部署、不 commit/push。

## 实现

- `gui/nl_semantics.py` 新增 `render_cross_expression(direction, left, right)`：
  按 `CROSS_CANONICAL` 模板渲染具体表达式；常量操作数（数字字面量）没有
  「上一周期」，该侧退化不加 `.shift(1)`（与快速向导 JS 口径一致）。
- `strategies/compiler.py::_compile_expression`：删除 crosses_* 的降级 +
  warning 分支，改发 `render_cross_expression("above"|"below", left, right)`；
  普通 `</>/<=/>=/==/!=` 比较路径零变化（仍为当日状态）。
- 影响面：`gui/engine.py` 的 `/api/builder/compile`、`/api/builder/validate`
  与 `apps/cli.py`、`strategies/smoke_runner.py` 共用同一编译函数，自动生效。

## 验证

```bash
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest tests/test_compiler.py \
  tests/test_nl_semantics.py -q -p no:randomly     # RED→GREEN 回归
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest -q -p no:randomly   # 全量
bash scripts/check-progress-docs.sh
bash scripts/git-finalize-check.sh
```

回归覆盖：crosses_above/below 表达式逐字断言（与 CROSS_CANONICAL 代入一致）、
常量右值退化、普通 `>`/`<` 不加 shift、合成序列只在穿越点触发（持续状态不触发）、
产物通过 `security.yaml_guard` AST 白名单。既有
`test_compile_macd_crossover_warning`（编码旧降级行为）已改写为新语义断言。

## Task ID

P0-9 结果回传可靠性剩余五项修复（2026-11-03，step5review 后台实施子代理；
CR-2026-11-03_result_upload_413_and_uploading_terminal 剩余部分）

## Created By

step5review 实施子代理（用户批准按计划后台推进；主 Agent 验收后统一部署与提交）

## 目标与边界

CR-2026-11-03 剩余五项：①B 分片上传（根治 >1000 part / 大 manifest 413）；
②§8.5 20 MiB 超预算静默跳文件 → 显式 truncated/不完整标记；
③§8.7 `/tmp/qre-worker-job*` 安全清理；④§8.11 batch 全量 progress/progress_message
真实更新；⑤§8.15 reaper 不重排已有 results 的 uploading job。边界：不重写
worker/SaaS 架构，不改引擎；不跑全量/全期回测，不碰生产数据库，不清理压测遗留
归档，不自行部署/commit/push。

## 协议与兼容性设计（先定协议再写代码）

### B 分片上传（方案 B「分批多次 POST」，非新端点）

- **协议零变化**：仍走 `POST /api/worker/jobs/<id>/result/files`（multipart +
  `upload_token` query）。服务端现状即支持多次 POST——每批落盘后按
  `remaining = manifest 中未落盘文件` 返回，全部到齐才 completed（断点续传）。
- **worker 侧分批**：`client.upload_files` 按「≤100 文件或 ≤8 MiB」切片循环
  POST；任一批 4xx/传输失败抛 `CloudError(status)`，沿用既有
  `result_upload_http_<code>` / `result_upload_error` 分类落终态（A+C 已实现）。
- **幂等与重复提交**：同 token 重复 POST 同文件 → 覆盖写 + remaining 重算；
  批内顺序无关。上传期间心跳续租（见 §8.11），避免长回传被 30 分钟上传硬超时杀。
- **兼容性**：旧 worker 单包 POST 仍被服务端接受（parts ≤ 5000 时 200）；
  新 worker 对旧服务端也兼容（旧服务端同样按 remaining 结算，协议自 M3 起如此）。

### §8.5 截断显式标记（新增字段， additive）

- worker `collect_result_files` 拆出 `collect_result_files_with_meta()`：返回
  `(files, meta)`，meta = `{truncated, max_total_bytes, included_count,
  included_bytes, skipped_count, skipped_bytes, total_local_bytes, skipped_files
  (≤50 名字)}`；`collect_result_files()` 原签名保留（返回 list）。
- payload 新增两个键（旧 worker 不带 → 服务端存 NULL，前端不显示，兼容）：
  `result_files`（上式 meta）与 `symbol_details`（此前被 report_result 丢弃，
  本次一并转发；压测记录的 `result.symbol_details 为 null` 即此根因）。
- 服务端 `api_result_meta` 落库到**新 JSONB 列** `results.result_files`
  （schema `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`，运行期懒补列
  `_ensure_result_files_column`，与 result_contract 同模式；ALTER 失败降级不写）。
  `/api/results/<id>/summary` 增量返回 `result_files`（null=老结果/无列）。
  既有字段（summary/chart_data/artifacts/data_until/result_contract）形状不变。

### §8.7 /tmp 安全清理

- daemon 为每个 job 自建沙箱目录 `tempfile.mkdtemp(prefix=qre-worker-job<id>-)`
  并作为 `work_base` 向下传（runner 既有参数）；子进程模式经
  `execute_job_subprocess(work_base=...)` 透传。**归属判定**：路径必须在
  系统临时目录下、名字前缀必须精确匹配本 job（`qre-worker-job<id>-`）、
  且由本进程 mkdtemp 产生（不经用户输入拼路径）。
- **唯一删除前提 = completed 且云端完整副本已确认**（主 Agent Required Fix
  2026-11-03 修正，旧稿「安全终态即删」已废止）：`_report_results` 返回
  `(终态, cloud_complete)`，仅当上传开关开、全部批次 `completed`、
  `result_files` 未截断且无缺失文件时才确认。上传失败（failed，本地是唯一
  完整副本）、上传开关关闭（blob 从未上云，meta-only completed）、20 MiB
  预算截断（云端只持有部分产物）、取消/过期/回队/终态未知——**一律保留**。
  压测遗留目录同理不在清理范围（只删本进程自建且归属匹配的）。
- 产物持久化不受影响：`_persist_artifacts` 已把 artifacts 拷到 RUNS_DIR。

### §8.11 progress 真实更新

- runner 起守护线程写 `<work_base>/progress.json`：批量流式回测按
  「逐股产物目录数 / 预期股票数」给真实百分比（5% 起步、90% 封顶留出回传段），
  共享资金等无逐股中间产物的模式只更新 phase 文案、不虚构百分比。
- daemon 心跳循环读 progress.json，随心跳上报 `progress/message`；
  **单调守卫**：本进程记录已发最大值，不回退。执行完 → 95「产物回传中」；
  分片上传期间每批心跳（95→99 ramp + 批次文案，兼续租）。
- **终态进度由服务端落定（Required Fix 2，2026-11-03 job 212 生产实测）**：
  daemon 原「上传完成后 heartbeat(100)」必被拒——heartbeat 的 WHERE 只放行
  leased/running/uploading，job 已 completed，终态进度永远停在 99。现改为
  服务端在三条 completed 路径（`api_result_files` 全部落盘、`api_result_meta`
  meta-only、旧单包 `/result`）置 completed 的**同一事务**里写
  `progress=100 / progress_message='结果已回传'`；daemon 删除该事后心跳。
  未完成态不虚构百分比（partial upload 保持心跳原值）。旧 worker（无上传
  心跳）同样受益，终态 100 不依赖 worker 行为。
- 前端契约不变（17 协议 §8：不虚构百分比；此处百分比来自真实产物计数，
  终态 100 是「completed」这一确定事实的反映）。

### §8.15 reaper 防重算

- `_reap_expired` 新增一条：`status='uploading'` 且租约过期且 **results 行已存在**
  → 直接 `failed`（`error_class=result_upload_error`，可读 message「回传中断、
  结果不完整」），**不回队**（回队=42 分钟整单重算）。无 results 行的 uploading
  维持原语义（attempts<max 回队）。documented in 17 协议 §4.2。

## 实现（文件级）

- `worker/client.py`：`upload_files` 分片循环（新增 `_upload_batch` 私有方法，
  保留 `upload_fn` 测试注入点）；`report_result` 转发 `symbol_details` /
  `result_files`。- `worker/runner.py`：`collect_result_files_with_meta`；`execute_job` 支持
  progress 守护线程 + payload 增补 `result_files`/`symbol_details`。
- `worker/slots.py`：`execute_job_subprocess(work_base=...)` 透传。
- `worker/daemon.py`：`_run_job` 自建 work_base 并透传、心跳带 progress（单调）、
  上传期间分批心跳；`_report_results` 返回 `(终态, cloud_complete)`；
  `_cleanup_work_base` **只在 completed 且云端完整副本确认 + 归属匹配时清理**
  （Required Fix：failed/上传关闭/截断等一律保留本地）。
- `gui/saas/app.py`：`_reap_expired` 防重算；`api_result_meta` 落
  `result_files` 列（懒补列）；`/api/results/<id>/summary` 增量返回。
- `deploy/saas/cloud_schema.sql`：`results.result_files JSONB`（IF NOT EXISTS）。
- `docs/agent/17_JOB_PROTOCOL.md`：§3.3（分片上传 + meta 新字段）、§4.2（reaper
  防重算）、§3.4（result_upload_error 亦由 reaper 落）。

## 验证

```bash
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest tests/test_result_upload_error_classes.py \
  tests/test_worker.py tests/test_worker_slots.py tests/test_gui_saas.py -q -p no:randomly
SAAS_UPLOAD_DIR=.tmp/test-uploads-isolated uv run pytest -q -p no:randomly   # 全量
bash scripts/check-progress-docs.sh
bash scripts/git-finalize-check.sh
```

重点覆盖（TDD 先 RED）：>1000 小文件分片（1024 个 1B 文件 → 多批 200 + 最终
completed）；chunk 边界（恰好 100/101 文件、字节阈值）；重试与重复提交（同批
两次 POST 不破坏 remaining 结算）；sha256 不符 400 与清单外文件 400；manifest
有文件但本地缺失 → result_upload_error；20 MiB 截断 meta（含 skipped 计数与
truncated=true）；清理只在 completed+云端完整副本确认 + 目录归属匹配
（上传失败/上传关闭/截断/failed/canceled/expired/queued/unknown 不删；
改名/越界不删）；
progress 单调（合成 progress.json + 假 client 捕获心跳序列；worker 上传段
95→99，终态 100 由服务端 completed 事务落定——Required Fix 2，
tests/test_result_upload_terminal_progress.py 真实临时 PG 库）；
reaper 对 uploading+results 置 failed 不回队（真实临时 PG 库）。

## 历史任务（保留）

## Task ID

P2-15 波动率时序曲线：后端可选序列数据（默认关）

## Created By

KIMI_CODE（2026-11-01）

## 目标与边界

1. 让 `risk_report.json` 能可选输出 EWMA/GARCH 年化波动时序序列，供前端画曲线与阈值参考线。
2. 默认关闭，现有产物体积与行为零变化；开启时抽稀到 `volatility_series_max_points`（默认 500），末值必含。
3. 不改前端曲线、不改 worker 默认配置、不跑回测。

## 实现

- `risk/volatility.py` 新增 `garch_volatility_series()`。
- `risk/report.py` 新增 `_build_volatility_series_section()` 与 `meta.sections.volatility_series` 开关回显。
- `gui/lab_result.py::build_lab_risk_view()` 透出 `volatility.series`。

## 验证

```bash
uv run pytest tests/test_risk_report.py tests/test_risk_volatility.py tests/test_vol_regime.py tests/test_gui_risk_report.py -q
```

## 历史任务（保留）

## Task ID

QRE-SAAS-SHOWCASE-REPOPULATE（P0-5：经典策略页重新填充，第一阶段=策略定义 + 小样本验证）

## Created By

KIMI_CODE（2026-11-01；单 agent 自主推进 P0）

## 目标与边界

1. 在 `stock_daily` 源数据只读与宇宙闸（P0-4）已落地的前提下，为公网「经典策略」页建立**可复现的策略真相源**，替换已删除的 58/66/74 全期任务留下的空白。
2. 本轮只做：经典策略 YAML 化 + 注册表/信号字段合同测试 + 5 只股票 × 近两年小样本回测验证。**不跑全量全期、不写 ECS DB、不挂 showcase、不 commit/push**。
3. 全量全期重跑必须等本阶段小样本与全量测试通过后，向用户报告耗时/产物/风险预算并获批准。

## 已落地内容

- 新增 `strategies/classic/` 三个策略：
  - `classic_ema_5_200_golden_cross.yaml`
  - `classic_macd_12_26_9_golden_cross.yaml`
  - `classic_macd_12_26_9_reverse.yaml`
- 因子口径：EMA 使用 `factors.stock_daily_overlap_typical_price.ema_5/ema_200`（库内 `ema_200` 只有 typical_price 口径，避免混用）；MACD 使用 `factors.stock_daily_momentum_close.macd_12_26_9/macds_12_26_9`。
- 统一执行语义：T 日收盘信号 → T+1 开盘成交；`max_holding_days: 0`=不限；风控字段显式 null。
- 新增 `tests/test_classic_strategies.py`：YAML 解析、信号字段声明、因子注册表命中、持仓/成交语义合同。

## 小样本验证（真实库，未跑全量）

命令形态：`qre backtest-batch <strategy> --start 2024-01-02 --end 2026-10-21 --codes 000001.SZ 600519.SH 000002.SZ 300750.SZ 601318.SH --initial-cash 100000 --output-dir .tmp/classic-small/<name>`。

| 策略 | 交易股票数 | 总交易 | 平均收益 | 平均超额 | 总成本 | 失败单 |
|---|---:|---:|---:|---:|---:|---:|
| EMA5/200 金叉死叉 | 2/5 | 13 | 0.133679 | 0.007338 | 1294.35 | 24 |
| MACD 金叉死叉 | 3/5 | 53 | 0.157509 | 0.031169 | 6944.78 | 68 |
| MACD 反向择时 | 3/5 | 52 | -0.033002 | -0.159342 | 5056.23 | 70 |

失败单已抽查：EMA 样本中 `000001.SZ` 的 8 笔失败单全部为 `insufficient_cash`（高价股 100 手门槛超过 10 万初始资金），非引擎阻塞，属预期。

## 验证

```bash
uv run pytest tests/test_classic_strategies.py -q
uv run pytest -q -p no:randomly
bash scripts/check-progress-docs.sh
```

## 下一步（未做，等用户批准全量预算）

1. **日更滚动器已解耦（2026-11-01）**：`scripts/showcase_roller.py` 删除 `JOB_RUN_MAP={58,66,74}` 硬编码，改由 ECS `/api/worker/showcase/jobs` 下发 `summary.run_id`（`app.py` 查询新增 `r.summary ->> 'run_id' AS run_id`）定位本地基线 run；缺 `run_id` 或 `experiment.name` 不匹配直接报错。测试：`tests/test_showcase_roller.py::TestResolveRunDir` 3 例 + `tests/test_gui_saas.py` 透出 `run_id` 回归。
2. 全量全期重跑三策略（建议先 1 只策略 + 全市场 + 近两年做效率基准，再决定 2010 起全期），保留本地基线 run 目录供滚动器使用。
3. 生成干净 job 后，用管理员后台把 job 挂入 `showcase`，并回归「后台增删 + 日更」与首页空列表修复。

## 历史任务（保留）

## Task ID

QRE-UNIVERSE-NEEQ-LEGACY（P0-4：股票池规则落地）

## Created By

KIMI_CODE（2026-10-29；单 agent 自主推进 P0）

## 目标与边界

1. 在 `stock_daily` 源数据只读纪律下，用宇宙侧规则防止 `920%.BJ` 的 2021-11-15 前三板残留数据再次污染全期回测。
2. 只过滤**自动解析**的全市场宇宙；用户显式 `codes` 不过滤。
3. 判定用**实际加载起点**（含 warm-up 外延），不用回测起点；覆盖 batch / shared / incremental / GUI / CLI / 游戏候选池。
4. 不改源数据、不改引擎收益计算、不跑全量回测；先小范围与静态锁验证，再提交。

## 验证

```bash
uv run pytest tests/test_universe_rules.py tests/test_data_assembler.py tests/test_gui_workbench.py -q
bash scripts/check-progress-docs.sh
uv run pytest -q -p no:randomly
```

## 历史任务（保留）

## Task ID

QRE-TV-KLINE-DRAWING-SLICE1（K 线画线工具子集首片）

## Created By

KIMI_CODE 统筹（2026-10-27）；Step 5 实施，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_kline_drawing_tools_slice1.md`。

## 目标与边界

1. 只在个股静态 K 线加最小画线能力：趋势线、水平线、清除；不做 Fibonacci/射线/矩形/持久化。
2. 画线不得进入重播，不得泄露未来数据，不得改变因子/Night Mode/重播现有行为。
3. 只改 `symbol.html` 及必要测试；不改 replay/job/游戏/worker/引擎/schema。
4. TDD 先 RED 后 GREEN；测试通过后由主 Agent 部署 ECS；未 commit/push。

## 验证

```bash
uv run pytest tests/test_saas_static_kline_tv.py tests/test_saas_replay_tv.py tests/test_saas_replay_boundaries.py tests/test_gui_saas_pages.py -q
uv run pytest tests/ -q
```

## 画线首片结果（2026-10-27，已部署待用户验收）

- `symbol.html` 左侧工具栏新增趋势线、水平线、清除画线；仅作用于静态 K 线，重播接管时禁用并取消未落点。
- 画线坐标由 `klinePixelToPoint()` 从真实 K 线日期/价格转换，越界或缺失降级不造点；画线 apply 使用 `replaceMerge`，不动 K 线/量/因子数据。
- 测试：相关 131 passed；全量 `2961 passed, 24 skipped, 1 failed`，失败为已知 `test_gui_risk_report` timing flake，单文件复跑 24 passed。
- 生产：ECS 同步 `symbol.html`，job58/920832 200，页面含趋势/水平线入口。未 commit/push。
- 遗留：画线不持久化，刷新丢失；未跑浏览器实机。

## Task ID

QRE-SAAS-SYMBOL-DETAIL-REFRESH（历史旧个股详情按需刷新）

## Created By

KIMI_CODE 统筹（2026-10-27）；Step 5 实施，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_symbol_detail_refresh.md`。

## 目标与边界

1. 给个股详情加 `factor_basis` 标记；旧产物前端显示“刷新详情”，调用 `generate?refresh=1` 重算并重载。
2. 不改 worker/引擎/schema/游戏/因子注册表；不批量刷新，不跑回测。
3. 只改 `lab_result.py`、`saas/app.py`、`symbol.html` 及必要测试；不新增灰字备注。
4. TDD 先 RED 后 GREEN；测试通过后由主 Agent 部署 ECS；未 commit/push。

## 验证

```bash
uv run pytest tests/test_gui_lab_result.py tests/test_gui_saas.py tests/test_saas_symbol_ux.py tests/test_gui_saas_pages.py -q
uv run pytest tests/ -q
```

## Task ID

QRE-TV-REPLAY-CLEANUP（重播遗留清理：tooltip 口径、高度与 375 信息区）

## Created By

KIMI_CODE 统筹（2026-10-27）；Step 5 实施，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_replay_tooltip_cleanup.md`。

## 目标与边界

1. 修重播 tooltip 统一加 `%` 导致的价格/成交量/因子单位错误；candlestick 数组值不得出现 `NaN%`。
2. `job.html` 收益曲线重播保持原百分比口径，不回归。
3. 静态 K 线与重播高度公式统一；375 信息区不截断且不横向溢出。
4. 只改 `replay.js`、`symbol.html` 及必要测试；不改 job/游戏/worker/引擎/schema/因子注册表。
5. TDD 先 RED 后 GREEN；测试通过后由主 Agent 部署 ECS；用户验收前不 commit/push。

## 验证

```bash
uv run pytest tests/test_saas_replay_tv.py tests/test_saas_replay_boundaries.py tests/test_saas_static_kline_tv.py tests/test_gui_saas_pages.py -q
uv run pytest tests/ -q
```

## 重播遗留清理结果（2026-10-27，已部署待用户验收）

- `replay.js` 新增 `formatTooltipValue()` 与 `klineHeightForPanes()`；K 线重播传 `tooltipPercent:false`，价格/成交量/因子不再统一加 `%`；candlestick 数组值显示 OHLC，不再 `NaN%`。
- `symbol.html` 静态与重播共用高度 helper；成交量 series 级 tooltip 显示万手；640 断点信息区换行不截断。
- 测试：相关 120 passed；全量 `2946 passed, 24 skipped, 4 warnings`。
- 生产：ECS 同步 `replay.js` + `symbol.html`，qre-saas active；job58/920832 页面 200，replay.js 含 `formatTooltipValue`。未 commit/push。
- 遗留：`#kreplay-note` 旧 `.opt` 灰字备注仍未清理；建议后续切片处理。

## Task ID

QRE-TV-KLINE-REPLAY-LAYOUT（K 线重播 TV 化首片）

## Created By

KIMI_CODE 统筹（2026-10-27）；DeepSeek 实施，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_kline_replay_tv_layout.md`。

## 目标与边界

1. 只把个股 K 线重播界面对齐静态 TV 化：右侧标尺、底部时间轴、x 联动、顶部 OHLC/因子信息区；不新造第二套 K 线模块。
2. 不改防未来数据规则、`frameMetrics` 全量口径、Night Mode、因子 display 合同。
3. 只改 `symbol.html` 与必要 `replay.js` 最小增量；不改 job/lab/游戏/worker/引擎/schema。
4. TDD 先 RED 后 GREEN；测试通过后由主 Agent 部署 ECS；用户验收前不 commit/push。

## 验证

```bash
uv run pytest tests/test_saas_replay_boundaries.py tests/test_saas_static_kline_tv.py tests/test_saas_chart_a_fix.py tests/test_gui_saas_pages.py -q
uv run pytest tests/ -q
```

## 重播 TV 化首片结果（2026-10-27，已部署待用户验收）

- `mountKlineReplay()` 复用静态 TV 布局：右侧标尺、底部时间轴、x 轴全联动；顶部 `#kline-ohlc` 随当前帧更新。
- `replay.js` 仅新增可选透传：`yAxes[].position/formatter`、`opts.axisPointer`、`opts.axisLabelIndex`；`job.html` 默认路径输出不变。
- 测试：新增 `tests/test_saas_replay_tv.py` 6 例；相关 141 passed；全量 `2936 passed, 24 skipped, 4 warnings`。
- 浏览器：`.tmp/replay-tv/` 33/33，1280/375 主 Agent 已目视确认。
- 生产：ECS 同步 `symbol.html` + `replay.js`，qre-saas active；job58 个股页 200，replay.js 含 `opts.axisPointer`。未 commit/push。
- 遗留：重播 tooltip 仍统一加 `%`；重播容器高度未与静态 460px 归一。

## Task ID

QRE-TV-STATIC-KLINE-LAYOUT（静态 K 线 ECharts 深度 TV 化首片）

## Created By

KIMI_CODE 统筹（2026-10-27）；DeepSeek 实施，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_static_kline_tv_layout.md`。

## 目标与边界

1. 只把 `symbol.html` 静态 K 线提升到 TradingView 式工作区：右侧价格标尺、十字光标 OHLC/图例、缩放/平移/重置、左侧紧凑工具栏；因子 display 合同和 Night Mode 不变。
2. 不做画线工具、重播 TV 化、多股对比、实时流；不引入 Lightweight Charts 或任何新依赖。
3. 当前工作区有未提交的 A 路遗留修补，必须在其基础上继续，不得 revert/format/混入无关改动。
4. TDD 先 RED 后 GREEN；测试通过后由主 Agent 部署 ECS；用户验收前不 commit/push。

## 验证

```bash
uv run pytest tests/test_saas_chart_a_fix.py tests/test_saas_replay_boundaries.py tests/test_gui_saas_pages.py tests/test_saas_night_mode.py -q
uv run pytest tests/ -q
```

## 静态 K 线 TV 化首片结果（2026-10-27，已部署待用户验收）

- `symbol.html` 静态 K 线改为 TV 式工作区：左侧紧凑工具栏、顶部 OHLC/量/因子信息区、右侧价格标尺、底部时间轴、x 轴全联动。
- 工具栏：放大/缩小/重置/成交量/因子面板，内联 SVG + aria + data-tip，44px，375px 不破版。
- 因子 display 合同不变：EMA/BOLL overlay 主图，MACD 同副图，chip 状态继续生效；Night Mode 与红涨绿跌不变。
- 测试：新增 `tests/test_saas_static_kline_tv.py` 10 例；相关 159 passed；全量 `2927 passed, 24 skipped, 4 warnings`。
- 浏览器证据：`.tmp/static-kline-tv/1280.png`、`375.png`；主 Agent 已目视确认桌面/移动布局，零 JS error、无横向溢出。
- 生产：ECS 同步 `symbol.html`，qre-saas active；job58 个股页 200 且包含 `kline-tools`。未 commit/push。

## Task ID

QRE-TV-CHART-A-FIX（A 路图表修复：ResizeObserver + 重播视口裁剪）

## Created By

KIMI_CODE 统筹（2026-10-27）；DeepSeek 实施，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_a_chart_resize_replay_perf.md`。

## 目标与边界

1. 只修 A 路两个痛点：`symbol.html` 补 `ResizeObserver`；`replay.js` 重播改可见窗口裁剪，降低 4000 点全期重放帧耗时。
2. 不改变数据合同、因子 display 合同、Night Mode、重播 core 口径与末帧指标一致性；不引入 Lightweight Charts 或任何新依赖。
3. 只改 `symbol.html`、`replay.js` 及必要测试；不动 job/lab/游戏/worker/引擎/schema。
4. TDD 先 RED 后 GREEN；测试通过后按 R-DEPLOY-001 部署 ECS；用户验收前不 commit/push。

## 验证

```bash
uv run pytest tests/test_saas_replay_boundaries.py tests/test_gui_saas_pages.py tests/test_saas_night_mode.py -q
uv run pytest tests/ -q
```

## A 路修复结果（2026-10-27，已部署待用户验收）

- `symbol.html`：新增单例 `ResizeObserver`，回调经 `echarts.getInstanceByDom(el)` 取当前实例；无 `ResizeObserver` 时回退 `window.resize`；移除对已 dispose 实例的旧 resize 绑定。
- `replay.js`：新增 `QREReplay.core.visibleWindow()`，重播默认只渲染最近 240 点；首帧/后退/seek 重建；事件标记过滤可见窗口；`frameMetrics` 仍全量口径。
- 测试：新增 `tests/test_saas_chart_a_fix.py` 5 例；相关 127 passed；全量 `2914 passed, 24 skipped`，另有 1 个 PostgreSQL teardown 环境性 error，单独复跑 `test_saas_result_contract.py` 21 passed。
- 性能：4000 点重播同步每帧 39.1ms → 9.5ms，rAF 45.8ms → 16.8ms。
- 发布：ECS 仅同步 `symbol.html` + `replay.js`，qre-saas active；`/saas/jobs/58`、`/static/replay.js` 200，生产 replay.js 含 `visibleWindow`。未 commit/push。
- 遗留：`job.html` 对已 dispose `mainChart` 的 resize 警告按范围未修；重播曲线左端不再固定 0 的口径变化需用户确认。

## Task ID

QRE-TV-CHART-CORE-SPIKE（TradingView 化第一阶段：共享图表内核选型）

## Created By

KIMI_CODE 统筹（2026-10-27）；DeepSeek 实施 Spike，Kimi 复核。CR：`docs/agent/change_requests/CR-2026-10-27_tv_chart_core_spike.md`。

## 目标与边界

1. 只做选型 Spike：比较“增强 ECharts / Lightweight Charts / 自研 Canvas”三条路线，输出推荐路线、迁移路径、风险与回滚策略。
2. 必须基于当前真实代码与长期文档评估，覆盖 K 线交互、因子显示合同、重播防未来数据、Night Mode、移动 375、性能与可维护性。
3. 不修改生产代码/模板/测试/schema/worker/引擎/游戏；不新增生产依赖；不抓取 TradingView 资产；不 hook pine-facade；不接入实时流。
4. 不跑回测、不部署 ECS、不 commit/push。共享进度文档由主 Agent 统一回写。

## 验证

```bash
node --check <spike js>           # 如产生隔离原型
uv run pytest tests/ -q           # 仅确认 Spike 未碰生产代码；如无生产改动可记录基线
```

## Spike 结论（2026-10-27，待用户决定下一阶段）

- 推荐：**A 增强 ECharts 为第一阶段主力**；**B Lightweight Charts 仅做 `symbol.html` K 线区受控试点**；**C 自研内核不进第一阶段**。
- 关键证据：全站 K 线只有 2 处，B 的收益集中在重播；同 4000 点合成数据下，A rAF 40–41ms/帧（约 24fps），B 17.5–17.9ms/帧（贴 vsync）。A 现有痛点为缺 ResizeObserver、重播每帧全量 `replaceMerge`。
- B 硬阻塞：Lightweight Charts 5.2.1 的 attribution 要求未决，且与当前 UI“不引入外部品牌/第四色相”纪律冲突；产品/法务未结论前不上生产。
- 详细评分、迁移路径、风险与回滚见 `docs/agent/change_requests/CR-2026-10-27_tv_chart_core_spike.md`。

## Task ID

QRE-SAAS-FRM-HISTOGRAM-CUMRET（经典策略 FRM 日收益分布无数据修复）

## Created By

KIMI_CODE（2026-10-27；用户要求检查经典策略 FRM 结构并修复日收益分析无数据）

## 目标与边界

1. 只修 SaaS `/api/results/<job_id>/risk-analysis` 的“日收益分布/直方图”数据缺失，不改 FRM 指标计算、风险报告、收益曲线口径或页面结构。
2. 直方图数据源必须与 risk_report 的日收益口径一致：使用 `result_chart_data.cumret` 差分还原日收益；禁止使用 `total_equity.pct_change`（会引入新股注资跳变），禁止把 per-symbol `equity_curve.csv` 误当组合级曲线。
3. 无 risk_report、无 cumret、cumret 过短或 mean/std 缺失时，`histogram` 保持 `None`，前端继续显示“暂无分布数据”，不造数据。
4. 不跑回测、不改数据库/worker/引擎/游戏；按 R-DEPLOY-001 先部署 ECS 并验证，再等待用户验收；未 commit/push。

## 验证

```bash
uv run pytest tests/test_gui_lab_result.py tests/test_gui_saas.py tests/test_saas_access_hardening.py -q
uv run pytest tests/ -q
./deploy/saas/deploy-ecs.sh src/quant_research_engine/gui/lab_result.py src/quant_research_engine/gui/saas/app.py
# 生产只读验证：/api/results/58|66/risk-analysis 的 histogram 40 箱、点数 = n_obs
```

## Task ID

QRE-WEEK-TESTDEBT-ML-SENSITIVITY（工程收口 + M10.4 参数敏感性工具化）

## Created By

KIMI_CODE 统筹（2026-10-27）；DeepSeek 实施，Kimi 复核。用户 2026-10-27 选择本周主线：工程收口 + ML 工具化。

## 目标与边界

1. **工程收口**：修掉全仓唯一红灯 `tests/test_showcase_roller.py::TestParams::test_build_roll_params_holding_override`。根因是该测试硬编码读取已按用户批准删除的外部产物 `/home/van/qre-outputs/gui-console/runs/20261011T135434249768/strategy.yaml`。必须改为自包含 YAML/夹具，禁止恢复已删除数据，禁止放宽原断言语义。
2. **M10.4 参数敏感性工具化**：在现有只读 ML 报告基础上增加确定性 sensitivity 能力，回答默认 `eps=1.0` 的“无成簇”是否对参数敏感。默认行为与既有产物合同不变；不新增公网 UI、不新增主环境依赖、不重算统计、不跑任何回测。
3. **游戏边界**：不碰 `src/quant_research_engine/game/`、游戏测试、`docs/agent/22_TRADING_GAME.md` 与游戏 CR；这些保持本地未提交，等用户试玩反馈。
4. **流程边界**：DeepSeek 不改共享进度文档（04/05/09/10/11/14 等），由主 Agent 统一回写；不部署 ECS、不 commit/push；不得修复无关架构或恢复旧数据。

## 实施要求

### A. 测试债务修复

- 用 `tmp_path` 或模块内最小 YAML 复现 job#58 的 holding 语义：YAML `holding.max_holding_days=20`；`params.max_holding_days=None` → 20；显式 `0` → 0；`mode=shared` 仍按现有逻辑报错。
- 顺带搜索非 slow 测试中其它硬编码 `qre-outputs/gui-console/runs/...` 路径；凡因本轮清理失效的，改为自包含或明确 skip，不静默删除覆盖。
- 验证：`uv run pytest tests/test_showcase_roller.py -q` 与全量 `uv run pytest tests/ -q` 必须记录真实结果。

### B. M10.4 sensitivity

- CLI 增加可选的参数网格（建议 `--eps-grid`，默认关闭；默认输出与当前完全一致），对同一 fit 产物逐组合运行并输出 sensitivity 摘要：策略状态计数、成簇策略数、noise 股票数、参数组合。
- 输出物必须确定、可审计；不得覆盖默认 `ml_cluster_*` 主产物。manifest 或 sensitivity 文件需记录参数、随机种子、输入目录和 scikit-learn 版本。
- 测试覆盖：默认不开启时行为不变；网格输出确定；空/不足样本安全；主环境无 sklearn 降级不变。
- 真实数据只读验证使用既有 `outputs/strategy_fit/f365c8a07b33`；证据可放 `.tmp/`，不跑回测。

## 验证命令（最低要求）

```bash
uv run pytest tests/test_showcase_roller.py -q
uv run pytest tests/ -q
PYTHONPATH=.venv-ml/lib/python3.13/site-packages uv run pytest tests/test_strategy_fit_ml.py tests/test_strategy_fit.py tests/test_portfolio_report_manifest.py -q
.venv-ml/bin/python scripts/strategy_fit_ml_report.py --fit-dir outputs/strategy_fit/f365c8a07b33 --eps-grid 1.0,1.5,2.0
```

## 完成定义

- 全仓测试不再存在本轮已知外部产物失败；如有其它失败必须如实报告，不得伪报全绿。
- M10.4 默认合同不变，sensitivity 输出可复现；真实 fit 的默认/敏感性差异被明确记录。
- 共享文档由主 Agent 在复核后统一更新。

## Task ID

QRE-PARALLEL-GAME-TERMINAL-AND-M10-4（DeepSeek 游戏修复 + Step 5 ML 聚类首片）

## Created By

KIMI_CODE 统筹（2026-10-27）

## 目标与边界

1. DeepSeek 按 `change_requests/CR-2026-10-27_game_terminal_repair.md` 在当前游戏版本上先复现并修复 OHLC 与 EMA/BOLL 口径错位，再完成紧凑交易终端布局和真实浏览器验收；仅 WSL，不改主线。
2. Step 5 按 `change_requests/CR-2026-10-27_m10_4_ml_cluster.md` 实现 M10.4 首个分析切片：复用 M10.1、保留 90/99/99.9 层级、输出聚类/noise 与可解释摘要；只读已有产物，禁止新全量回测。
3. 两项均不 commit/push；共享长期文档由主 Agent 回收后统一更新。游戏不部署 ECS；M10.4 本片为本地分析能力，不新增公网 UI。

## 历史任务：QRE-DATA-CLEANUP-EXECUTION

四库与指定旧产物已删除，`qre-outputs` 27G→536M，磁盘可用 386G→418G。备份与清单在 `/home/van/quant-workspace/backups/local-cleanup-20261027/`；akshare 仅保留结构+行数，本体不可恢复。三份 CSV（20261019/20/21）与入库格式匹配，均为 pending，timer enabled/active，下一触发 2026-10-27 17:20 CST。8080/8092 HTTP 200；8081 staging 引用已删除的 aguhuice_local，重用前需重建/换库。未 commit/push。

### 历史盘点（2026-10-27 早些时候，只读）

## 盘点结果（2026-10-27，只读；未删除任何文件/表/库）

**三项高风险（需用户决定，均未动手）**：
1. **`public.stock_daily_qfq_legacy` 已不存在**（全 schema 搜 `%legacy%`/`%qfq%` 为 0 条），本地亦无 `tushare_data` dump ⇒ 2026-10-12 方案A（qfq→原始价+adj_factor）的**回滚能力已永久失去**。新口径自 10-12 起生产生效且因子已全历史重算，但该选项不再存在。
2. **分钟线压缩缺口 140GB**：922 chunk 中 708 已压缩仅 396MB，214 未压缩 140GB；其中 **213 个 `range_end` 早于 T-7 仍未压缩**（2022-09-01 → 2026-10-08），违反 20 §3.4 规则。`minute_compress.log` 声称 10-11 已压缩 707 个，但未压缩 chunk 内部 ID 更高，说明是那次之后新建、再未压缩。重跑 `compress_minute_chunks.sh`（幂等，已有一次成功记录）预计回收 ~139GB。
3. **分钟线数据落后日线 10 天**：`stock_minute_1m` 最新 2026-10-16 vs `stock_daily` 2026-10-26。分钟线只入用户拷入 `mindata` 的 CSV，10-16 后无新文件；`minute-csv-ingest.timer` 每天「扫描到 CSV 0 个」。需确认是暂停还是漏拷。

**「已入库」≠「可安全删除」的核查结论**：`/home/van/mindata` **已是空的**（0 文件，24KB，仅剩两个空目录 inode）。日志证明只有 5 个 CSV（20261012–1016）走过「先校验 rows_csv==rows_db 再删除」；`import_minute_csv.py` 无任何删除代码，4308 个历史 CSV 属**无日志的脚本外删除**（`mindata/` mtime 2026-10-11 23:19 晚于审计最后写入 20:10，顺序正确但无轨迹）。数据侧已验证完整：审计 4318 条全部 `rows_csv==rows_db`、审计日期与表日期双向差集 0、抽查 8 个日期（含磁盘打满失败的 2022-08-22/25/29）审计 `rows_db` 与实时行数 8/8 MATCH。**但源 CSV 不可恢复，今后发现缺口只能回原始数据商重新下载。**

**可删候选（待确认，未动）**：空壳库 `aguhuice_test`(7.5MB,0 表)、`quant_hub`(10MB,0 public 表)；陈旧 `aguhuice_local`(8.9MB,3 users/15 jobs,9-27→10-05)；`qre-outputs` 陈旧产物 `refresh/incremental` 17G(8-02)、`gui-console/runs` 5.4G(8-20)、`backtests` 4.3G(8-18)、`gui-run` 442M(9-13) 及约 20 个 7 月 `*_check` 目录。任务书提到的 `qre_saas`/`dbg` **均不存在**。

**需保留/勿动**：`refresh/registry.json`/`state.json`/`delta/`（KB 级活配置，被 `gui/refresh_registry.py` 引用，绝不能随 17G 一起删）；`saas_uploads`（今天仍在写）、`market_risk`(10-26)、`video_packages`(10-24)；`.tmp/ms-playwright` 681M + `.tmp/browser-venv` 142M（浏览器审计工具链）；两个上一任务 staging 库 `qre_factor_display`/`qre_readonly_share_browser`（各自任务验收后再删）。

**高风险单项**：`akshare_data` 5.8GB——`stock_ticks` 36,147,932 行、2026-04-07→04-24、10 分区；`AK_DB_URL` 仅在 `quant_ts/config.py` 定义、全仓无消费者，属 4 月 tick 实验遗留。

**验证 SQL/命令（只读，已实跑）**：
```sql
-- 审计一致性
select trade_date, rows_csv, rows_db from public.stock_minute_1m_audit where rows_csv is distinct from rows_db;  -- 0 行
-- 审计 vs 实际表双向差集
select trade_date from public.stock_minute_1m_audit except select distinct trade_date from public.stock_minute_1m;  -- 0 行
select distinct trade_date from public.stock_minute_1m except select trade_date from public.stock_minute_1m_audit;  -- 0 行
-- 单日实时行数比对
select count(*) from public.stock_minute_1m where trade_date='2022-08-25';  -- 1180224 = 审计 rows_db
-- 压缩缺口
select count(*), pg_size_pretty(sum(pg_relation_size(format('%I.%I',chunk_schema,chunk_name))::bigint))
from timescaledb_information.chunks
where hypertable_name='stock_minute_1m' and not is_compressed and range_end < (now()-interval '7 days');  -- 213 | 140 GB
-- 遗留表/库搜索
select table_schema||'.'||table_name from information_schema.tables where table_name ilike '%legacy%' or table_name ilike '%qfq%';  -- 0 行
```
磁盘：1007G 总 / 570G 已用 / 386G 可用（60%），无告急。

**未做**：未删除任何文件/表/数据库、未修改生产或 WSL 数据、未跑真实回测、未碰游戏；未 commit/push。清理动作全部等用户逐项确认后再立项。

## Task ID

QRE-ECS-SSH-HARDENING（root SSH 与部署发布纪律加固）

## Created By

KIMI_CODE 规划并实施完成（2026-10-27；已生效待人工验收）

## 目标与边界

1. 先审计并证明 `deploy` 用户密钥登录与 `sudo -n` 可用，再考虑禁用 root 直连；不得在未验证备用路径时锁死 SSH。保留 9090 管理台所需 TCP 转发，禁 root 密码登录、禁密码交互、仅密钥。
2. 使用独立 `sshd_config.d/99-qre-hardening.conf`，不改其他系统配置；变更前备份，`sshd -t` 通过后 reload，不强制断开当前会话。验证 deploy 新连接、sudo、qre-saas 状态与 9090 隧道，root 直连按预期拒绝。
3. 同步部署纪律：生产只接受密钥、禁止 root 直接操作业务文件、使用 deploy+sudo 与既有备份流程；记录回滚路径与云控制台救援方式，不跑真实回测，不推进游戏或其他任务。
4. 更新 04/05/08/09/10/11/14/16 与 deploy 运维配置/脚本；不 commit/push，待用户人工验收。不得修改 WSL 数据库、worker、因子或 UI。

## 实施结果（2026-10-27，已生效待人工验收，未 commit/push）

- **审计先行，且审计就抓出锁死风险**：`deploy` 在 `sudo` 组但密码锁定（`L`），`/etc/sudoers.d/deploy` 仅放通 `systemctl`/`docker`——`sudo -n` 当时**不可用**。若直接禁 root，将无法安装文件、无法 PG 备份恢复、无法动证书/防火墙。已补 `/etc/sudoers.d/90-qre-deploy`（`deploy ALL=(ALL:ALL) NOPASSWD: ALL`，0440）并修掉 `sudoers.d/deploy` 的 0644 权限隐患，`visudo -c` 全绿后才动 sshd。
- **deploy 路径五项实证**（改 SSH 前）：密钥登录 uid=1000；`sudo -n` → uid=0；业务文件可读；`/tmp → sudo install → sudo rm` 部署链干跑成功；deploy 自建隧道 9091 应用层 200 且 `/api/saas/factors` 902/902 带 zh。
- **sshd**：新增 `99-qre-hardening.conf`（`PermitRootLogin no`/`PasswordAuthentication no`/`KbdInteractiveAuthentication no`/`PubkeyAuthentication yes`/`AllowTcpForwarding yes`）；因 sshd **同关键字取先出现者**且 drop-in 按字典序展开，`99-aguhuice-hardening.conf`（排在前）的 `PermitRootLogin prohibit-password` 必须改为 `no`，否则新文件被完全遮蔽（已实测证明：只留新文件时 `no` 生效，并存时回退 `without-password`）。该文件另两行原样未动。`sshd -t` 通过 → `systemctl reload ssh`（不断会话）。生效值 `sshd -T` 复核如上。
- **验证**：root 新连接 `Permission denied (publickey)`；既有 root 隧道 reload 后仍 200；deploy 新连接/`sudo -n`/`qre-saas active`/`nginx`/`ssh` 全过；deploy 隧道 9092 与 `admin-tunnel.sh`（deploy@）起的 9090 均 `/saas/new` 200、`/saas/console` 200；`fail2ban-client status sshd` 经 `sudo -n` 正常。陈旧 root 隧道已换成 deploy 所有，现网无 root 会话。
- **脚本**：新增 `deploy/saas/deploy-ecs.sh`（deploy+sudo 唯一部署入口，`--dry-run`，自带 `/tmp` 回滚副本，只重启 qre-saas）；`admin-tunnel.sh`/`pull-ecs-backup.sh` 默认 `deploy@`；`scripts/sync_saas_metadata.py` 用法注释同步。**该脚本已真实端到端跑通**（用与生产 SHA256 相同的 metadata.json，四步全过、生产字节未变），并修掉两个真 bug（scp 不自建远程嵌套目录；内联 `bash -c` 二次转义 → 改远程脚本文件）。
- **测试**：无 `src/` 改动、无测试引用这三个脚本；**全量 2890 passed + 6 skipped**（基线一致，零回归）；`bash -n` 三个脚本全过。
- **备份/回滚/救援**：`/tmp/qre-ssh-hardening-pre-20261027/`；回滚两步（删 99-qre-hardening.conf + 改回 prohibit-password → reload ssh；删 90-qre-deploy）均不断业务；阿里云控制台 VNC 救援路径写入 `16_ECS_DEPLOYMENT.md` §6。
- **未 commit/push、未跑真实回测、未碰 WSL 数据库/worker/因子/UI/游戏。** 建议提交 `chore(ecs): 禁 root 直连并落地 deploy+sudo 部署纪律`。

## Task ID

QRE-FACTOR-ZH-COVERAGE（剩余 341 列中文显示名维护）

## Created By

KIMI_CODE 规划并实施完成（2026-10-27；已部署待人工验收）

## 目标与边界

1. 在 `QRE-FACTOR-DISPLAY-CONTRACT` 基础上维护剩余 341 列中文显示名，覆盖 Alpha191 191、Alpha101 31、quality/growth `_rank` 族与少量财务报告期/现金流字段。canonical、display 图表合同、别名解析、common/core 不变。
2. 中文名必须来自实际公式/官方定义或明确字段语义，不能凭列名猜译、不能伪造；无法确认的条目保留 `zh=null` 并在覆盖报告列出。优先保证常用与可解释条目的准确性，不为追求 100% 而乱译。
3. `scripts/gen_factor_registry.py` 的 FAMILY_RULES/MANUAL_ENTRIES 可复现输出；重新生成 registry 与 deploy/saas/metadata.json，校验所有 canonical、别名和 display 合法。不得修改数据库、worker 或游戏文件。
4. 运行注册表/呈现/相关与全量测试，检查自选因子目录中文展示和搜索；按 R-DEPLOY-001 备份后直接部署 ECS 待验收，未 commit/push。保护 replay/Night Mode 在途改动，不跑真实回测。

## 实施结果（2026-10-27，已部署待人工验收，未 commit/push）

- **覆盖 341/341，遗留 0 列**：`ALPHA191_ZH` 191 + `ALPHA101_ZH` 31 + `FINANCIAL_ZH` 119（quality 87 / growth 16 / `_pit_financial_panel` 14 / candle 1 / value 1）。中文名覆盖 554 → **895/895（100%）**，metadata 902/902 项带 zh。无一条需要保留 null，因此覆盖报告中「未维护条目」为空。
- **命名溯源**：alpha191 逐条对照 `indicators_tushare/alpha191/formulas.py` docstring（含 DolphinDB 口径与 errata 注释）；alpha101 逐条对照官方 486 文档表达式表（`change_requests/factor_specs_p4p5p7.md` §三）；quality/growth 逐条对照 `panel_factors/quality.py::compute_all` / `panel_factors/growth.py` results 与 `change_requests/factor_specs_p1p3.md` §三/§四表达式表；`_pit_financial_panel` 按 `panel_factors/pit_panel.py` FAMILIES 与 Tushare 标准字段语义。
- **三处需要口径注记的命名**（已在 04/21 号文档写明，避免后续误读）：`gpm_q` 实现与 `gpm_ttm` 同为 TTM 口径 → 「毛利率(TTM口径)」；`ar_ap_to_revenue` 含 contract_liab 兜底并扣预付款项 → 「预收预付净额/营业收入(TTM)」；`npm_tsh` 按官方语义（非笔误文本）→ 「归母净利润/平均总股本」。`_rank` 列统一「·排名」后缀。
- **实现**：`scripts/gen_factor_registry.py` 新增三个模块级字典 + `_coverage_zh(table, column)`，在 `build_registry()` 的 `if manual.get("zh")` 后以 `elif not entry["zh"]` 挂载；只补空不改名，不改 FAMILY_RULES/MANUAL_ENTRIES/别名/common/core/display。
- **零漂移**：重新生成前后逐字段比对，除 zh 外 0 差异；341 条 null→中文名，0 条覆盖既有条目。与生产旧版比对同样只有 341 处 zh 差异。
- **验证**：注册表/呈现/相关 10 文件 321 passed；全量 **2890 passed + 6 skipped**（基线一致）。两处测试随覆盖状态更新（契约未放宽）：`test_no_fabricated_zh` 改为「不得空串/不得英文列名冒充 + 覆盖须 100%」；`test_build_factor_groups_zh_falls_back_to_none_for_unregistered` 改用未注册列验回退并补 `alpha001` 中文名断言。
- **真实浏览器**：本地 staging 8099 与生产（SSH 隧道 9090）各跑一遍——902/902 带 zh、三栏弹窗 Alpha191 因子列全中文、中文搜索命中（毛利率 13 / 十字星 1 / 五年盈利价格比 2 / 产权比率年度变化 2）、英文列名搜索仍可用、空态正常、零 JS error。证据 `.tmp/factor-zh-coverage/`。
- **发布（R-DEPLOY-001）**：备份 `/tmp/qre-factor-zh-pre-20261027/` → scp `configs/factor_registry.json` + `deploy/saas/metadata.json` → 仅重启 qre-saas（MainPID 491196），worker inactive 未触碰；两文件生产 SHA256 与本地相等。未跑真实回测、未 commit/push。建议提交 `feat(factors): 维护剩余 341 列中文显示名`。

## Task ID

QRE-FACTOR-DISPLAY-CONTRACT（因子别名与呈现属性统一协议）

## Created By

KIMI_CODE 规划，Step 5 实施（2026-10-27；用户明确要求删除全量策略库批次任务，游戏明日再做）

## 目标与边界

1. **把呈现属性变成因子数据成员**：在现有 `configs/factor_registry.json` 与 `gui/factor_registry.py` 的单一语义来源上，为每个 canonical 固化 `chart_type=overlay|pane`、`panel_id`、`role`、`series_type=line|bar`、`axis`、`precision`、`color`、`price_basis`、`render_order` 与中文/英文显示名、别名。canonical 仍是数据库/YAML/回测唯一标识。
2. **禁止页面各自猜指标**：SaaS 因子弹窗、job/symbol 静态图、replay、NL 元数据全部读取同一 display 合同。`factor-layout.js` 只消费属性；启发式只能作为旧数据回退，不得覆盖显式注册属性。不得通过前端改列名解决展示问题。
3. **默认约束**：overlap 表与 EMA/BOLL/轨道系必须 overlay K 线；MACD/PPO/PVO 同参数 DIF+DEA+HIST 同副图；KDJ/STOCH 等家族同副图；RSI、风险、流动性、Alpha 默认独立副图。`panel_id` 含价格口径，避免同列不同口径互相覆盖。
4. **注册表生成与校验**：`scripts/gen_factor_registry.py` 生成完整 display 属性，所有真实列都有安全默认值；特殊族进入显式规则。校验 canonical/role/panel_id/series_type 合法、无冲突、无失效引用、所有列覆盖，不能伪造中文翻译。现有别名解析、common/core 和 341 列后续维护不受影响。
5. **验证**：EMA 永不落入独立 DIV，MACD 同面板、不同口径不串键；Node 布局回归 + 注册表全套 + 相关/全量测试 + 真实 Chromium 验证静态与重播。按 R-DEPLOY-001 备份后直接部署 ECS，仅重启 qre-saas；用户验收后才 commit/push。不跑真实回测，不推进游戏或其他任务。
6. **保护在途改动**：保留 Step 5 replay 与 DeepSeek Night Mode 的产品改动，不覆盖、不格式化、不提交它们；`game/` 和 `docs/agent/22_TRADING_GAME.md` 一律不碰。

## 实施结果（2026-10-27，Step 5 实现，Kimi 复核与部署收尾，待人工验收）

- **注册表**：`configs/factor_registry.json` 为每个 canonical 增加完整 display；`gui/factor_registry.py` 加载并校验合法枚举、panel_id 冲突、失效引用与全列覆盖；`gen_factor_registry.py` 可重现同一输出。
- **消费端**：`factor-layout.js` 优先显式 display，旧数据才启发式；`factor_wizard.py` 与 `deploy/saas/metadata.json` 携带合同；`lab_result._panel_display` 给 symbol 面板挂载；job/symbol/replay 与 Night Mode 保留既有语义。
- **验证**：专项与注册表 59 passed；全量 2890 passed + 6 skipped。真实 Chromium 以生产目录驱动 replay，EMA 主图、MACD 同副图、夜间切换、375 无横溢，证据 `.tmp/factor-display-contract/`。
- **发布**：Step 5 两次 2 小时超时后由 Kimi 完成验证部署；ECS 备份 `/tmp/qre-factor-display-pre-20261027/`，仅同步运行文件并重启 qre-saas；未跑真实回测、未 commit/push。建议提交 `feat(factors): 统一因子呈现属性与图表合同`。

## Task ID

QRE-SAAS-NIGHT-MODE（保留原色板，仅新增夜间模式）

## Created By

KIMI_CODE 规划，DeepSeek 实施（2026-10-27；用户否决全部浅色重装修候选，Kimi 复核）

## 目标与边界

1. **只新增夜间模式**：不得修改字体、字号、排版、间距、布局、组件形状、动效、文案或数据。唯一新增交互是主题切换按钮；盈亏继续红涨绿跌。
2. **浅色保持原样**：禁止全站色板重装修，现有浅色 token 与视觉完全保留；三个候选版全部作废，不进入生产。
3. **夜间定稿**：bg `#17153B`，card `#2E236C`，line `#433D8B`，text `#F1EDF8`，muted `#C8ACD6`，accent `#7E60BF`，accent-deep `#C8ACD6`，accent-soft `#2E236C`。正文/按钮/焦点态须满足对比度，红绿只提亮不改色相。
4. **主题机制**：首帧防 FOUC，localStorage 持久化，未选择时跟随 prefers-color-scheme；切换按钮有文字和 aria；meta theme-color 同步；375 不横溢。禁止把浅色卡片/按钮残留成“白色岛屿”。
5. **图表同色**：ECharts 背景、坐标轴、文字、tooltip、品牌紫系列随主题更新，保留红绿与数据。切换只改颜色，不重算数据/布局。覆盖 new/job/symbol/showcase/help/login/profile/feedback/factor-request/strategy/console/login_callback 等 SaaS 页面；8080/8081 非本任务页面不改。
6. **保护在途工作**：保留 Step 5 replay 全部未提交改动与 Kimi 游戏文件，不覆盖、不格式化、不提交它们。按 R-DEPLOY-001 先备份再部署 ECS，仅重启 qre-saas；用户验收后才 commit/push。不跑真实回测，不推进游戏、性能或其他挂起项。
7. **验证**：静态 token/无旧主紫残留检查、主题单测、相关与全量测试；真实 Chromium 验证浅/夜切换、reload 持久、系统偏好、375、主要页面和 9090。更新 04/05/08/09/10/11/12/14/16 与实施证据。

## 实施结果（2026-10-27，已部署待人工验收，未 commit/push）

- **交付**：7 个产品文件——新增 `src/quant_research_engine/gui/static/night-mode.css`、`night-mode.js`；`gui/static/replay.js` 加 `QRETheme.themeChart`；`gui/saas/templates/base.html`、`login_callback.html`、`job.html`、`symbol.html` 挂载点与标记。浅色 token、字体、排版、间距、布局、动效、文案、数据零改动；8080/8081 未改。
- **夜间色板（8 token）**：bg `#17153B`、card `#2E236C`、line `#433D8B`、text `#F1EDF8`、muted `#C8ACD6`、accent `#7E60BF`、accent-deep `#C8ACD6`、accent-soft `#2E236C`；红绿只提亮不改色相。`#guest-note` 告警色（`#B4761F`/`#3D3118`）刻意保留。
- **机制落地**：首帧内联防 FOUC；`<html data-theme>` 三态 + `localStorage('qre-theme')`；未选择跟随 `prefers-color-scheme`；meta theme-color 同步；按钮带文字与 aria；ECharts 全要素随主题改且不重算数据/布局。
- **边界 6 遵守情况**：Step 5 replay 未提交改动与 Kimi 游戏文件未覆盖、未格式化、未提交（`git diff HEAD` 中 base/job/symbol/replay.js 的夜间模式外改动均为此前在途内容）。
- **验证**：专项 24 passed；相关 6 文件 148 passed；全量 **2871 passed + 6 skipped**；浏览器审计 **138 ok / 0 FAILURES**；ECS 应用层 7 条 URL 全 200、7 文件 SHA256 与本地相等；**仅重启 qre-saas**（MainPID 487122），worker 未触碰。证据 `.tmp/night-mode/`、ECS 备份 `/tmp/qre-night-mode-pre-20261027/`。
- **未做**：未 commit/push、未跑真实回测；公网域名因 DNS/代理不可达，验证等价于应用层（`Host: www.aghuice.com` → `127.0.0.1:8090`）。

## Task ID

QRE-SAAS-REPLAY-BOUNDARIES（P2：重播边界核验与补强）

## Created By

KIMI_CODE 规划，Step 5 实施（2026-10-26；用户批准继续主线，挂起任务放最后，游戏等待用户后续意见）

## 目标与边界

1. **先核对现状，不重复造轮子**：`replay.js` 已有同日同类 >5 聚合展开；symbol 重播已优先 orders、round trips 兜底，并与静态图共用多因子布局。逐条用测试证明这些路径后，只修真实缺口，不把 backlog 当成未实现清单。
2. **同日聚合**：覆盖同日 >5 入场/出场混合、展开/收起、seek 回退与重播、重复初始化；事件数与标的口径一致，不出现重复行、未来事件或失效按钮。若有多笔同标的同日事件，聚合计数须明确按事件还是去重标的，保持与可见文案一致。
3. **orders 事件源**：symbol 验证 orders 真实价量优先、空 orders 才 round trips 兜底、缺失字段不造值；job 检查现有数据是否已含 orders，若无则仅利用现有 round trips 的 entry/exit_price/quantity 补足事件信息，不新增大 payload、不改 worker/引擎/schema。
4. **多因子副图**：验证 0/1/多因子、均线 overlay、MACD 同面板、chip 状态、动态 grid/height、重播接管与退出后静态重建一致；不得引入第二套 K 线模块。修复仅限已复现问题。
5. **验证与发布**：先补 Node/纯逻辑和模板回归，再跑相关套件与全量测试；真实 Chromium 验证上述边界、末帧=静态报告、1280/375 无 JS error/横溢。按 R-DEPLOY-001 备份后直接部署 ECS，仅同步实际改动文件并重启 qre-saas；用户验收后才 commit/push。不跑真实回测，不做性能/压测/移动端专项，不推进挂起项或游戏。

## 实施结果（2026-10-27，已部署待人工验收，未 commit/push）

- **改动文件**：`src/quant_research_engine/gui/static/replay.js`、`src/quant_research_engine/gui/saas/templates/symbol.html`、`src/quant_research_engine/gui/saas/templates/job.html`、`src/quant_research_engine/gui/lab_result.py`、`tests/test_saas_replay_boundaries.py`（新，7 例）。未改 schema/worker/引擎/API/配额。
- **现状核验（先证明再修）**：展开/收起、seek 回退（无未来事件/重复行）、重播重置、destroy→attach 重入、markPoints 无未来事件、symbol orders 优先 + round trips 兜底、多因子 overlay/MACD 同面板/chip 三态/动态 grid·height/接管退出——均已实现且完整，补回归锁定（factor-layout 用例首跑即绿、零改动）。
- **真实缺口 1（聚合计数口径）**：`popEvents` 头部按事件数计「只」——symbol 页 6 笔同日买单显示「当日入场 6 只」（实为 1 只 6 笔）。修复：新增 `aggHead` 按 `ev.sym` 去重计「只」，事件数 > 标的数时披露「（M 笔）」，明细列全部事件；`evChipText` 统一 chip 文案（qty/price 缺省不拼装）。
- **真实缺口 2（job 事件价量）**：chart_data round trips 点无价量，而 round_trips.csv 本就写入 quantity/entry_price/exit_price。修复：`_trade_points` 有列时补足（缺列不加键、不造值，仅对新 run 生效、不回填）；job.html 事件带 sym + 价量；symbol.html 事件改 sym/symbol/qty/price 字段（orders 优先、空 orders 才兜底）。旧产物自然降级为纯标的 chip。
- **测试**：TDD RED=5 failed → GREEN=7 passed（replay.js/factor-layout.js 真实文件 vm 加载 + 两个模板函数抽取 + _trade_points 三态）；相关 6 文件 188 passed；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2863 passed + 6 skipped**（零回归）。证据 `.tmp/replay-boundaries/{red,green,full-tests}-evidence.txt`。
- **真实 Chromium**（临时库 + 8099 staging + seed/worker 协议模拟，未跑回测）：10/10 零 JS error 零横溢（1280 与 375）——job 聚合头「当日入场 5 只（6 笔）」+ 展开 6 笔价量明细 + 收起 + seek 回退 + 退出重建；symbol「当日入场 1 只（6 笔）」+ EMA5 overlay/MACD 面板 + 末帧已实现盈亏 478.00 与静态强一致 + 退出重建。证据 `.tmp/replay-boundaries/`（browser-evidence.json + 8 截图）。
- **ECS 发布**：四文件与 HEAD 基线 SHA256 一致 → 备份 `/tmp/qre-replay-boundaries-pre-20261026/` → scp 四文件 → 仅重启 qre-saas（active；worker 在家未动）；无 schema 变更。公网（匿名 job58）：replay.js 新口径标记在位、进入/快进/末帧/退出全程零 JS error，旧数据降级纯标的 chip 不造值；9090 隧道 job58 200。证据 `production-verification.txt`。
- **遗留**：价量补足仅对新 run 生效（历史 job chip 为纯标的，符合不重放/不回填原则）；同标的同日多笔在 ≤5 时仍逐笔展示（chip 含量价可区分）；事件流无虚拟滚动（长任务事件量大时 DOM 行数多，属既有性能取舍，本轮不做性能专项）。

## Task ID

QRE-SAAS-NL-A1（自然语言输入前置校验与 DeepSeek 裁判评估）

## Created By

KIMI_CODE 规划，Step 5 实施（2026-10-26；用户批准继续主线，小游戏暂停；用户随后明确不配置 Jev，改用现有 DeepSeek）

## 目标与边界

1. **规则层先于缓存、限流和 LLM**：在 `POST /api/saas/nl/compile` 空输入检查后执行纯函数校验；拒绝乱码/纯数字/过短或明显缺少入场、出场语义的输入，返回具体缺失项与合法示例。规则必须覆盖中英文常见交易词与 MACD 金叉/死叉等既有经典输入，不得把指标别名误判成乱码。
2. **三级决策**：`pass` 进入既有 A2/A3；`reject` 返回 422 且不可强制绕过；`review` 返回 422、`code=nl_input_review` 与缺失/风险项，用户确认后以 JSON 布尔 `force=true` 重发，只有 review 可绕过。拒绝与确认均不得创建 job。
3. **DeepSeek 替代 Jev，复用现有 `QRE_NL_LLM_*`**：删除 Jev/TypeSafe 适配、配置与评估资产，不新增任何密钥或 SDK。使用 `gui.nl_compiler.call_llm` 注入独立裁判 system prompt，要求严格 JSON 三分类 strategy/not_strategy/unclear；容错解析失败、超时与 HTTP 错误时降级规则层，不伪装裁判成功，不记录策略文本或密钥。
4. **成本控制**：缓存命中直接返回，不调用裁判；缓存 miss 先在既有配额内计数，再调用 DeepSeek 裁判，通过后才调用编译，裁判拒绝也占一次配额，防止利用免费裁判刷 token。DB 故障回退路径同样先限流再裁判。force 只豁免 review，不绕过硬拒绝、缓存、配额或编译。
5. **隐私与 UI**：自然语言入口用既有 tip-trigger 说明文本会发送给 DeepSeek 用于校验与编译；不新增灰色小字。复用 new.html 的等待遮罩和模态，确认后原样重发；不改变编译 YAML、缓存 key、配额数值、worker、引擎和结果。
6. **小样本评估**：保留中文人工标注样本集，评估脚本改调现有 DeepSeek；自动测试全部 stub。真实评估只跑分层小样本（不超过 12 条），记录分类混淆、延迟和失败；不得伪造成本或准确率。规则全集可离线运行，DeepSeek 不跑全量 54 条。
7. **验证与发布**：TDD 先 RED 后 GREEN；覆盖 pass/reject/review/force、DeepSeek 故障矩阵、缓存命中零裁判、裁判占配额、A2/A3 不回归、两个 NL 页面入口。运行相关套件和全量测试；真实 Chromium 验证拒绝、确认继续、成功编译。按 R-DEPLOY-001 备份后直接部署 ECS；用户验收后才 commit/push。不跑真实回测，不推进游戏、移动端、压测或硬件。

## 实施结果（2026-10-26，用户验收通过，已部署并发布）

- **改动文件**：`src/quant_research_engine/gui/saas/nl_input_guard.py`（新）、`src/quant_research_engine/gui/saas/app.py`、`src/quant_research_engine/gui/saas/templates/new.html`、`src/quant_research_engine/gui/saas/templates/strategy.html`、`configs/nl_input_guard_samples.json`（新，54 条人工标注）、`scripts/nl_deepseek_eval.py`（新）、`tests/test_nl_input_guard.py`（新，67 例）；更新 3 处既有用例输入（`test_gui_saas_pages.py` NL 路由 3 例、`test_saas_nl_compile_cache.py` 13 处、`test_saas_public_beta_ops.py` 4 处——合成短描述按新行为改为经典合法描述）。未改 schema/引擎/worker/配额数值/YAML 编译/缓存 key。
- **规则层合同**（纯函数 `rule_check`，零 IO）：reject（422 `nl_input_rejected`，不可绕过）= strip 后 <6 字符 / 无中英文字符（纯数字符号）/ 纯数字 / 可识别字符占比 <60%（乱码）/ 无任何交易语义且 <16 字符；review（422 `nl_input_review`，可 force 绕过）= 缺少入场语义（missing=["entry"]）/ 缺少出场语义（missing=["exit"]）/ 无交易语义的长文本；pass=其余。词表覆盖中英文入场（买入/金叉/突破/buy/golden cross…）、出场（卖出/死叉/止损/sell/stop loss…）、指标（MACD/EMA/RSI/均线/布林/网格/股票…）。经典 MACD 金叉死叉、EMA 上穿买入下穿卖出、网格「买一格/卖一格」等均 pass（50 条人工标注样本 50/50 一致）。
- **DeepSeek 裁判合同**（第二道防线，非单点；用户 2026-10-26 明确不配置 Jev/TypeSafe，改用现有 `QRE_NL_LLM_*` 通道）：复用 `gui.nl_compiler.call_llm(description, config, system_prompt=REFEREE_SYSTEM_PROMPT, timeout=30)`，独立裁判 prompt 要求严格 JSON 三分类（strategy/not_strategy/unclear；无置信度输出、不伪造校准结论）；去 fenced block + 截取 JSON 对象容错解析；异常/结构错误 → `llm_error`/`bad_structure` 降级规则层。strategy → 维持规则层结论；not_strategy/unclear → 升级 review（不硬拒）。**不记录策略文本、不读取/打印密钥。**
- **端点编排**（`POST /api/saas/nl/compile`）：empty 检查后 → 规则层（`force=false` 走 evaluate_input；`force=true` 仍跑 rule_check 硬拒拦截——force 只豁免 review）→ 既有 prompt/缓存快路径/锁内复检 → 配额计数 → **DeepSeek 裁判（仅 cache miss + 配额计数后；管理员与会员同样经过裁判（无 admin 豁免）；force 已确认不再裁判）** → 通过才 compile_nl。裁判拒绝也占一次配额（防免费刷 token）；DB 故障回退路径同样先文件限流再裁判再编译（`_referee_gate` 小 helper 两条路径同源）。缓存命中零裁判；规则层不占配额、不写缓存。
- **前端**：new.html 新增 `#nl-review-modal`（缺失项 + 合法示例 + 返回修改/仍要编译），`doNlCompile(force)` 处理 `nl_input_review`（弹模态）与 `nl_input_rejected`（结果区展示原因+示例，无模态）；NL 入口 h3 增加隐私 tip-trigger（文本会发给已配置的校验/编译服务商）。strategy.html 重编译改 `sdRecompile(force)` + 行内确认区 `#sd-nl-review`。零新增灰色小字。
- **测试**（DeepSeek 方向重跑）：TDD RED=29 failed → GREEN；`tests/test_nl_input_guard.py` 67 passed（规则三态/领域语境/裁判 prompt 独立性与容错解析/故障降级/组合矩阵/reject 不可绕过/缓存命中零裁判/miss 裁判后才编译/裁判 review 占配额不编译/DB 回退路径同构/force 严格布尔/页面标记与无灰字）；`test_saas_nl_compile_cache.py` 与 `test_saas_public_beta_ops.py` 增加 autouse 裁判桩（不关心裁判的既有用例）；相关 6 文件 237 passed + 1 skipped；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2840 passed + 6 skipped**（基线 2833+6，+7 零回归）。证据 `.tmp/nl-input-guard/deepseek-{red,full-tests}.txt`。
- **评估**：`configs/nl_input_guard_samples.json` 54 条人工标注 + `scripts/nl_deepseek_eval.py`（替代并删除 nl_jev_eval.py）；规则层全集 **54/54 与标注一致**；**DeepSeek 裁判真实小样本已运行**（ECS 生产凭证、分层 ≤12 条：deepseek-flash、0 失败、延迟 533–1590ms；混淆矩阵 not_strategy 4/4、strategy 3/4（1 unclear→review 软行为）、boundary 2/4——boundary 在生产已被规则层拦截、裁判看不到）。证据 `.tmp/nl-input-guard/deepseek-eval.json`。
- **真实 Chromium**（临时库 + 8099 staging + stub LLM + worker 不启动，未跑回测）：5/5、零 JS error、零横向溢出——拒绝（原因+示例、无模态、YAML 不被改写）、review 模态→仍要编译→成功、直接成功、strategy 页重新编译 review→确认→已重新编译、375 不破版（含模态开启态）。证据 `.tmp/nl-input-guard/`（browser-evidence.json + 5 截图）。
- **ECS 发布**：按 R-DEPLOY-001 多级备份（最终 `/tmp/qre-nl-a1-deepseek-review1-pre-20261026/`）→ 同步 nl_input_guard.py、app.py、new.html、strategy.html → 仅重启 qre-saas（active；worker 在家未动）；无 schema 变更、未 apply。生产复用既有 DeepSeek 配置，未配置 Jev，未索取/输出任何密钥。
- **公网验证**（临时游客会话）：reject 422 `nl_input_rejected`（原因+4 示例）且 force 仍 422；review 422 `nl_input_review`（missing=["exit"]）；合法编译不回归——「MACD 金叉买入，死叉卖出」200 cache_hit=true（A2A3 缓存路径无损）、新合法描述 force 200 ok=true（真实 DeepSeek 编译一次）；jobs 表 10→10 未建任务；nl_compile_events 2→4（两条真实编译事件）；9090 隧道 `/saas/new` 与 `/saas/strategies/1` 200 且 A1 标记齐全；公网四页 200。
- **遗留**：裁判无置信度输出、不做阈值校准结论（unclear 走 review 软确认不阻挡）；裁判拦截量不计入 nl_compile_events（未来可加 guard 维度）；规则层为文本语义判断，不做语义可达性。

## 复核修正（2026-10-26，主 Agent 3 项 Required Fixes 已解决，重新部署待人工验收）

1. **领域语境门槛**：原规则只要同时含买/卖即 pass，非交易文本（买房/买菜/买机票）在无裁判的生产直接放行。新增 `DOMAIN_WORDS`（收盘价/开盘价/涨停/跌停/交易日/换手率/估值/基本面/涨跌幅/持仓/委托/行情…）与 `STRONG_TRADING_WORDS`（金叉/死叉/止损/做多/突破/止盈…），`_has_domain_context` = 领域词 ∪ 指标词 ∪ 强交易词；**有入出场词但无领域语境 → review（不得 pass）**。50 条合法样本零误杀（新增收盘价/连续涨跌/开盘价涨停/换手率/估值等 domain 用例）；`configs/nl_input_guard_samples.json` 增至 54 条（+4 对抗样本），规则层 54/54。
2. **UI**：strategy.html 重编译区增加与 new.html 同源的隐私/校验 tip-trigger；new.html review 模态补 `role="dialog"`/`aria-modal="true"`/`aria-labelledby`。
3. **force 严格布尔**：`data.get("force") is True`——字符串 "false"/"true" 均不视为确认（回归 `test_force_on_reject_still_blocked`）。
- TDD：RED=8 failed → GREEN；guard 60 passed；相关 6 文件 230 passed + 1 skipped；**全量 2833 passed + 6 skipped**（基线 2821+6 零回归）。Chromium 重跑 6/6（对抗样本 review 模态；`shot_stable` 几何稳定后截图，nl-review-modal-1280.png 不再截在透明过渡中）。ECS 备份 `/tmp/qre-nl-a1-review1-pre-20261026/` 后同步四文件仅重启 qre-saas；公网对抗文本 422 review、force 字符串 422、合法 MACD cache_hit=true 不回归。


## 复核修正（2026-10-26，主 Agent 2 个路径一致性 Required Fixes 已解决，重新部署待人工验收）

1. **删除 admin 裁判豁免**：原锁内路径 `if not is_admin and not force` 让管理员绕过 DeepSeek 裁判——未经用户要求的新权限差异、任务书未定义。修正：管理员仍**不限编译配额**，但与会员一样经过裁判（`if not force`）；同步删除注释、测试（`test_admin_skips_referee` → `test_admin_also_refereed`：admin 裁判拒绝 → 422 review、连续拒绝不限流、force 后可编译）与文档中的管理员特例。
2. **DB 回退路径 force 语义一致**：原 `except SQLAlchemyError` 回退路径无条件调用 `_referee_gate()`，导致 `force=true` 用户在 DB 故障时又被裁判拦回，与正常路径不一致。修正：仅 `not force` 时裁判；规则硬拒仍在最前不可绕过。回归：DB 故障 + force=true → 跳过裁判进入编译；DB 故障 + 裁判拒绝 → 422 不编译；DB 故障 + force + 乱码 → 422 reject。
- TDD：RED=2 failed → GREEN；guard 67 passed；相关 6 文件 237 passed + 1 skipped；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2840 passed + 6 skipped**（零回归）。真实 Chromium 复跑 7/7 零 JS error 零横溢。ECS 备份 `/tmp/qre-nl-a1-deepseek-review1-pre-20261026/`（app.py）后同步并仅重启 qre-saas；公网最小复核：合法 MACD 缓存命中 200（零裁判零配额，配额 5→5）、乱码 + force 仍 422、公网三页与 9090 隧道 200、jobs/cache 不变。裁判 prompt 未变，未重复真实 12 条评估。
## Task ID

QRE-SAAS-PUBLIC-BETA-OPS（P1：公测运营反馈闭环与关键浏览器自动化）

## Created By

KIMI_CODE（2026-10-26；依据 `14_LAUNCH_ROADMAP.md` §11.3 条目 4「运营反馈闭环」）

## 目标与边界

1. **9090 管理台新增「公测运营」tab（GET /api/saas/console/ops，admin 门禁不变）**，指标全部来自权威库/执行路径，明确时间窗口、分母与空数据口径，不编造历史：
   - NL 编译：成功率、缓存命中率、热门失败原因。新增最小隐私安全事件表 `nl_compile_events`（ok/cache_hit/error_class/scope/created_at；**不存策略文本、API key、原始 IP**）；**自本功能上线起统计**，上线前显示「—」。
   - 回测（kind='full'，smoke 内部试算不计入）：成功率、平均排队时长（started_at−created_at）、平均执行时长（finished_at−started_at）、热门失败原因（error_class 分组）。jobs 表有全量历史，窗口 今日/近7天/近30天/累计 均为真实值。
   - 游客到注册转化：游客独立会话数（jobs.guest_key 去重，**仅统计提交过任务的游客，未提交访客不可见——口径明示**）与当日/窗口新增注册（users.created_at）两个**独立计数**。二者无跨会话关联：**不计算转化率**（ratio=null + measurement=unlinked；未关联总量的比可超过 100%，是误导），未来做真实转化须先建会话关联记录，本切片只做诚实降级、不扩展用户追踪 schema。
   - 空数据口径：分母为 0 时比率返回 null，前端显示「—」。时间窗口 today 按 **Asia/Shanghai 自然日**（A 股运营口径；UTC 零点会漏当日凌晨 8 小时），7d/30d/all 为滚动窗口/不限。
2. **意见反馈分类与处理状态闭环（最小可用，不建工单系统）**：`feedback` 新增 `category`（bug/experience/factor/other，默认 other，提交端 allowlist 校验）与 `status`（open/doing/done/closed，默认 open）。提交页加类型选择、本人列表透出类型/状态；管理台反馈 tab 支持按类型/状态筛选与状态流转（POST /api/saas/console/feedback/<id>/status，仅 admin，非法状态 400、不存在 404）。保留既有用户隔离、每日 20 条上限、管理员鉴权。
3. **关键浏览器自动化**：可重复执行资产落 `deploy/saas/public-beta-audit/`（seed.py + browser_audit.py + run_audit.sh，复用 `.tmp/browser-venv` Playwright 与 `.tmp/ms-playwright` Chromium；Playwright 仅测试工具，不进生产依赖）。场景覆盖：游客/登录、新建页、NL 编译 stub、任务等待/失败恢复、结果只读与权限、反馈分类、管理台运营指标；桌面 1280 与 375 只验证不破版；不启动真实 worker、不跑真实回测，任务状态经 seed/worker 协议模拟。
4. **Schema 由 postgres 幂等 apply**（`nl_compile_events` 建表 + feedback 两列 DO 块；ECS 表 owner 是 postgres，应用层懒自愈只兜底本地/测试库）；发布仅同步 app.py、console.html、feedback.html、cloud_schema.sql 并重启 qre-saas，不重启 worker。
5. TDD 先 RED 后 GREEN：新 `tests/test_saas_public_beta_ops.py`；相关套件 + 全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` 必须通过。证据落 `.tmp/public-beta-ops/`。
6. 遵守 R-UI-001（无灰色小字备注，解释用 tip-trigger+data-tip+LabUI.helpTips）、R-ADMIN-001（运营指标展示与执行/库同源）、R-DEPLOY-001（先部署后验收再提交）。

## 验证

- 单测：事件记录（成功/失败/缓存命中/scope、无文本无 IP）、ops 窗口与比率/排队/失败分组/转化口径与空数据 null、反馈分类 allowlist 与状态流转权限矩阵、页面标记（ops tab、反馈筛选与状态列、feedback.html 分类控件）。
- 真实 Chromium（临时 PG + 8099 staging + stub LLM + worker 协议模拟）：上述 7 类场景零 JS error、零横向溢出（1280 与 375）。
- ECS：备份 → postgres apply schema → scp 四文件 → 仅重启 qre-saas → 9090 隧道验证 ops API/tab 与反馈流转；公网临时数据彻底清理，不输出凭证。保留「已部署待用户验收，未 commit/push」。

## 实施结果（2026-10-26，用户验收通过，已部署并发布）

- **改动文件**：`src/quant_research_engine/gui/saas/ops_support.py`（新）、`src/quant_research_engine/gui/saas/app.py`、`src/quant_research_engine/gui/saas/templates/console.html`、`src/quant_research_engine/gui/saas/templates/feedback.html`、`deploy/saas/cloud_schema.sql`、`deploy/saas/public-beta-audit/{seed.py,browser_audit.py,run_audit.sh}`（新）、`tests/test_saas_public_beta_ops.py`（新）。未改引擎/worker/数值/配额/NL A2A3 语义。
- **TDD**：RED=17 errors（对 HEAD 基线 stash 实现）；GREEN=17 passed；相关 5 文件 227 passed + 1 skipped；**全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → 2770 passed + 6 skipped**（基线 2753+6 零回归）。证据 `.tmp/public-beta-ops/{red,green,full-tests}-evidence.txt`。
- **真实 Chromium**（临时库 + 8099 staging + stub LLM + worker 协议模拟，未启动真实 worker/回测）：9/9、零 JS error、零横溢；`browser-evidence.json` + 11 截图（含 375 两张）。
- **生产缺陷热修**：`feedback_id_seq` 缺 USAGE → 登录用户提交反馈 500（feedback 特性此前从未部署 ECS，首次上线暴露；同 share_links 序列坑）。生产 GRANT USAGE, SELECT；schema 增加角色存在时幂等 DO 块（含序列存在性检查）。
- **发布**：ECS 四文件与 HEAD 基线 SHA256 一致 → 备份 `/tmp/qre-public-beta-ops-pre-20261026/` → scp 五文件 → postgres 幂等 apply → 仅重启 qre-saas（active，worker 在家未动）。生产 ops 鉴权三态、空口径诚实（编译前 nl.total=0/first_event_at=None）、反馈闭环、游客真实 DeepSeek 编译两次 cache_hit false→true（A2A3 无回归）、ops all 窗口 nl.total=2/first_event_at=2026-10-26；临时数据清理（temp_users=0/feedback=0）；9090 隧道 console 200 含 ops 标记、ops API 无 token 401；公网 /saas/、login、new、feedback、help 200，/saas/console 仍 404。证据 `production-verification.txt`。
- **遗留**：NL 指标自功能上线起统计（上线前无历史，不回填）；游客访客口径仅覆盖提交过任务的独立会话；转化率不计算（需会话关联）；反馈状态无备注字段；`nl_compile_events` 无自动清理（仅索引）。

## 复核修正（2026-10-26，主 Agent 2 项 Required Fixes 已解决，重新部署待人工验收）

1. **转化比率误导**：`compute_ops` 不再计算 new_users/guest_sessions 之比（生产实测「注册 / 游客 300.0%」）；返回 `ratio=None` + `measurement="unlinked"`；console 卡改「转化率 —」，保留两个真实计数；未扩展用户追踪 schema。回归 `test_conversion_ratio_never_computed`。
2. **今日边界**：`window_start('today')` 改上海当日零点（`_now_shanghai()` + `ZoneInfo("Asia/Shanghai")`，转 UTC 比较）；7d/30d/all 不变。回归 `test_today_start_is_shanghai_midnight` + DB 级 `test_today_window_includes_shanghai_early_morning`。
- TDD：RED=4 failed → GREEN；ops 测试 20 passed；相关 3 文件 135 passed；**全量 2772 passed + 6 skipped**（1 例已知 flake 复跑通过）。Chromium 重跑 9/9 零 JS error 零横溢（console-ops-1280/375 确认无伪转化率）。ECS 备份 `/tmp/qre-public-beta-ops-review1-pre-20261026/` 后仅同步 ops_support.py + console.html 并重启 qre-saas（无 schema 变更）。

## Archive: TRADING-GAME-V1-CORE（《我不是股神》纯交易状态机首切片）

## Created By

KIMI_CODE（2026-10-26，长期设计 `docs/agent/22_TRADING_GAME.md` 已获用户批准）

## 目标与边界

1. 新建独立、纯 Python 的 `game` 交易核心，不依赖 SaaS/前端，支持初始资金、限价委托、未成交、T+1、100 股、0.01、现金/持仓/总权益和结束判定。
2. 直接复用 `core.models.Order/Bar/Fill/OrderSide` 与 `markets.ashare.AShareMarketProfile` 的费率、成本和市场规则，不复制费率常量。
3. 每股票同一时间只允许一个 pending 委托；触及委托价成交且滑点为 0，一字涨停禁买、一字跌停禁卖，未触及不成交，重复委托/重复结算拒绝。
4. 先 TDD，再实现；本切片不做 UI、数据库、随机抽样、公网中继或全量回测。后续切片再接匿名逐日数据与页面。

## 验证

覆盖触及/未触及、跳空、一字板、T+1、整数手、价格边界、资金/持仓不足、刷新/重复结算幂等、费用勾稽、总权益结束条件。只做小样本单元测试，不跑真实回测。

## Archive: QRE-SAAS-NL-A2A3（持久限频与版本化编译缓存）

## Created By

KIMI_CODE 规划，Step 5 实施（2026-10-26，批准计划 `mister-terrific-echo-vision.md`）

## 目标与边界

1. `nl_rate_limits` 用 PostgreSQL 原子计数替代游客文件计数；游客仍每日 10 次且 403/code 不变，会员每日次数不限但 6 次/分钟防突发（超限 429），admin 不限。
2. `nl_compile_cache` 以规范化描述 + model/base_url + 完整 prompt 哈希 + 编译缓存版本生成 key；同 key advisory lock 防并发重复调用。只缓存 ok=true 结果，命中不调用 LLM、不占配额，失败不缓存。
3. 不改 `gui/nl_compiler.py` 的编译/纠错/YAML 校验，不运行真实回测，不公开缓存、不存 API key、不新增灰色小字备注。生产先 postgres apply schema 再发代码。
4. 新支撑模块 `gui/saas/nl_compile_support.py` + app.py 编排 + schema + `tests/test_saas_nl_compile_cache.py`；TDD 先 RED 后 GREEN，覆盖缓存命中/版本失效/并发/限流持久化/恢复窗口/admin/失败不缓存。
5. **R-ADMIN-001（用户补充）**：9090 总览必须展示 NL 真实生效权限（游客每日 10、会员每分钟 6、admin 不限）与缓存/限流计数，值直接来自执行常量与两张表，不复制第二套配置；完成可视化与公网核验后才允许 commit/push。

## 发布规则

遵循 R-DEPLOY-001：备份 `/tmp/qre-nl-a2a3-pre-20261026/`，直接部署并仅重启 qre-saas；用临时 session 对生产 MACD 描述纯编译两次，第二次 cache_hit=true 且 YAML 一致，不创建回测。更新 04/05/09/10/11/14/16/17，保留「已部署待人工验收，未 commit/push」。验收通过后才提交；不通过立即回滚。建议提交 `feat(saas): 增加持久编译限流与策略缓存`。

## Archive: QRE-SAAS-CLASSIC-ACTIONS-UI（经典策略按钮与结果操作卡精修）

## Created By

KIMI_CODE 规划，Step 5 实施（2026-10-26，批准计划 `amadeus-cho-cannonball-cyborg.md`）

## 目标与边界

1. 经典策略页删除灰色长文/弱链接与重复提示，底部改为「复现经典策略」+「新建同款策略」主按钮，页头说明移入既有问号提示；策略 subtitle 保留。
2. job 将 `#box-actions` 与 `#box-share` 合并进 `#result-actions-card`，保存=主按钮、信号/分享=次按钮；保留全部现有 ID、权限、事件绑定和 API。新增空安全 `syncResultActionCard()`，任一组可见才显示外层。
3. 改动区域禁止 `.opt`、muted/faint 段落或灰色小字备注；解释统一 `tip-trigger + data-tip + LabUI.helpTips`。按钮至少 44px 高，375px 不横溢。
4. 不改 API/schema/引擎/worker/数值/权限，不跑真实回测；TDD 先 RED 后 GREEN，临时 PG + Chromium 模拟任务验收。

## 发布规则

遵循 R-DEPLOY-001：测试后核对基线并备份 `/tmp/qre-classic-actions-pre-20261026/`，直接同步 `showcase.html`、`job.html`、`lab-theme.css` 到 ECS 并仅重启 qre-saas；公网验证后保留「已部署待人工验收，未 commit/push」。用户通过后才提交；不通过立即回滚。更新 04/05/09/10/11/14/16 与必要的 12 号 UI 文档。

## 实施结果（2026-10-26，已部署待人工验收，未 commit/push）

- **改动文件**：`src/quant_research_engine/gui/saas/templates/showcase.html`、`src/quant_research_engine/gui/saas/templates/job.html`、`src/quant_research_engine/gui/static/lab-theme.css`、`tests/test_saas_classic_actions_ui.py`（新）、`tests/test_saas_access_hardening.py`（3 处更新）、`tests/test_gui_saas_pages.py`（1 处 marker）。未改 API/schema/引擎/worker/数值/权限。
- **TDD**：RED=新测试 11 失败 + access_hardening 2 失败；GREEN=新 12 passed、access_hardening 66 passed、相关 10 文件 289 passed、全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q` → **2701 passed + 5 skipped**（基线 2689+5 零回归）。证据 `.tmp/classic-actions-ui/red-evidence.txt`、`green-evidence.txt`、`full-tests.txt`。
- **真实 Chromium**（临时库 `qre_readonly_share_browser` + 8099 staging，worker 协议模拟 completed，未跑真实回测）：9/9、零 JS error、零横溢；`browser-evidence.json` + 7 截图（showcase/job/signal-panel/guest/readonly 桌面 1280 + showcase/job 375）。
- **发布**：ECS 三文件与 HEAD 基线 SHA256 一致 → 备份 `/tmp/qre-classic-actions-pre-20261026/` → scp 三文件 → 仅重启 qre-saas。公网：showcase/job58/`/static/lab-theme.css` 200 且新标记齐全、删除标记为零、CSS SHA256 与本地一致；`/saas/`、help、login、new、symbols 两页 200。证据 `public-verification.txt`。
- **遗留**：`syncResultActionCard` 只在 init 两个入口同步；若未来新增第三种操作组需同步纳入数组。游客/只读整体隐藏已由 Node 矩阵 + 真实浏览器双重覆盖。

## Archive: QRE-SAAS-UI-DECLUTTER-001（结果页口径展示与说明页导航精简）

## Created By

KIMI_CODE 直接实施（2026-10-26，用户明确指定三项 UI 删减）

## 目标与边界

1. job/showcase/个人回测记录三处不显示结果合同、验证徽标、合同版本与新旧口径；`result_contract` 继续留在 API 和系统内部，showcase verified 公开门槛不得放宽。
2. 删除 job/symbol 各模块的 `/saas/help#...` 说明链接，保留既有悬停提示；`renderContract` 只驱动曲线口径提示。
3. `/saas/help` 顶部跳转为桌面 sticky 侧边栏目，卡片标题 20px；窄屏无横溢。帮助页不再展示验证状态或新旧口径。
4. 仅改模板、`lab-theme.css` 与测试；不改 API/schema/引擎/worker/数值/权限，不跑真实回测。

## 验证

TDD 先 RED 后 GREEN；相关套件 + 全量测试；真实 Chromium 检查 job/symbol/showcase/profile/help 桌面与 help 375 的标签消失、侧边布局、字体、锚点、零 JS error 与零横向溢出。证据 `.tmp/ui-declutter/`。不自动 commit/push/ECS。

## Archive: QRE-SAAS-READONLY-SHARE（P1：默认私有的可撤销只读分享）

## Created By

KIMI_CODE 布置，Step 5 实施（2026-10-26，用户批准计划 superman-hellcat-crystal）

## 目标

让登录用户把自己的已完成回测结果分享给他人只读查看，同时保持默认私有、链接可撤销、可设有效期、明文令牌只显示一次：

1. **最小 schema**：`share_links`（token_hash 唯一 / job_id ON DELETE CASCADE / owner_id / expires_at / revoked_at / created_at + 两个索引）；不要 token 明文/前缀、guest_key、last_used_at。应用层按现有 information_schema + 进程 guard 懒自愈建表；生产发布前必须由 postgres 幂等 apply `cloud_schema.sql`，避免表 owner/权限问题。
2. **令牌生命周期**：`secrets.token_urlsafe(32)`；库中只存完整 SHA-256(token + 现有 salt) 哈希；明文仅出现在创建响应。创建 URL `/saas/jobs/<job_id>?share=<token>`；校验只允许未撤销、未过期且 job_id 一致的记录。
3. **所有者管理 API**：创建（登录+本人+completed；游客 401、他人/不存在 404、未完成 409；有效期只接受 1/7/30/0 天，默认 7，服务端算 expires_at）；列表（仅本人最近 50 条，状态 active/expired/revoked，不回 hash/token）；撤销（仅创建者，重复/他人/不存在统一 404，立即失效）。
4. **公开只读通道**：`_require_completed_result` 在有效 `?share=` 时按 token 对应 job 放行只读（readonly_kind=share），不依赖登录或游客会话；无效/过期/撤销/错 job 不降级授权（匿名 401、登录他人 404，错误体与既有语义一致，不泄露任务或链接状态）。范围仅现有结果 GET；不开放 jobs/results 列表、用户策略 API 或 worker/console；generate 对 showcase 和 share 都 403；其余写端点仍只认原归属。
5. **未验证与 showcase 边界**：未验证历史结果允许所有者主动分享，合同徽标「旧口径·未验证」必须保留；showcase 仍只允许 verified；游客不能创建分享。
6. **UI**：job 页登录+completed+非公开只读显示「分享结果」（自定义模态选有效期、成功后代只读 input + 复制、明确只显示一次、不写 localStorage）；profile「我的分享」列表与撤销二次确认；分享视图 chip「只读分享」+ 中性返回文案，与 showcase 区分；隐藏取消/保存/信号/重跑/游客引导。

## 实施边界

- 不改回测引擎、worker 执行逻辑、结果数值、配额、NL A2/A3、策略库、默认私有语义；不跑真实回测；不做压测/性能/硬件；不做移动/App 专项（仅保持 375 不破版）；不 commit/push/部署 ECS。
- 游客每日清理 jobs 逻辑不改（CASCADE 自动清理孤儿分享）；showcase verified 门与 P0-2 游客隔离语义零变化。
- 复用既有自定义模态/淡紫组件与 Clipboard API，不新增依赖、不新增长篇灰字。

## Validation

- TDD 先 RED 后 GREEN：重点扩展 `tests/test_saas_access_hardening.py`（fixture 清理纳入 share_links），覆盖创建准入/存储形态/全端点绑定/过期/撤销/写保护/CASCADE/未验证/showcase 不变 + 前端 Node harness（job 分享流、只读文案分流、profile 列表与撤销、token 传播、localStorage 零痕迹）；`tests/test_gui_saas_pages.py` 三个既有 Node harness 补 shareUrl/shareSuffix/initShareButton 透传桩。
- 相关 22 个文件 655 passed；全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q`（2687 passed + 5 skipped，基线 2651+5，零回归）。
- 真实 Chromium（临时 PG + 8099 staging + seed/worker 协议模拟，不启动真实 worker/回测）：登录创建复制→匿名只读渲染→异 job/过期/撤销拒绝→profile 撤销二次确认；URL 不写 localStorage；零 JS error、零横向溢出；证据 `.tmp/readonly-share/`。
- `scripts/check-progress-docs.sh`、`scripts/git-finalize-check.sh`、`git diff --check` 通过；凭证扫描命中项均为 token 字段名/测试 dummy，人工核对无真实凭证；更新 04/05/06/08/09/10/11/14/16/17/19。

## Archive: QRE-SAAS-RESULT-UNDERSTANDING（P1 第二切片：结果理解、集中帮助与数据/费用口径）

## Created By

KIMI_CODE 布置，Step 5 实施（2026-10-25，用户批准计划 wonder-woman-medusa-psylocke）

## 目标

让普通用户能看懂回测结果，而不在结果页堆叠长备注：新增公开、集中的「使用说明」页，从结果页各模块精准跳转；同时补齐交易费用、数据截止和 VaR/ES 的关键口径。只整理和展示现有数据。

1. 新增 `GET /saas/help`（游客与登录用户均可访问，继承 base，不新增 API 或数据库表）：按 `#contract`/`#metrics`/`#benchmark`/`#fees`/`#risk`/`#attribution`/`#replay` 锚点分节，内容简明可扫描；合同口径文案由路由传入 `DAILY_RETURN_BASIS`/`TOTAL_RETURN_BASIS`（result_contract 常量同源，不复制权威口径）。主导航加入精简「使用说明」入口，沿用现有 active 状态和移动样式，不增加侧边悬浮按钮。
2. job/symbol 各模块标题区加入小型「说明 →」链接（合同/收益曲线/交易磨损/FRM/归因分别跳对应锚点；个股摘要数据截止跳 `#contract`）；job 收益曲线 tip 在 `renderContract(c)` 时用合同口径更新，无合同时保留静态回退；主指标仍保持 6 张，盈亏比只在帮助页与重播解释。
3. 五张交易磨损卡增加卡级提示（佣金/卖出印花税/过户费及其他残差含滑点/总磨损/磨损占买入成交额合计；毛收益=未扣费、净收益=扣除费用）；job 费率 chip 增加默认/自定义配置提示；`bench-bar` 增加基准含义提示；重播指标为盈亏比、持仓暴露度、当前持仓增加统一提示。全部复用 `LabUI.helpTips`，桌面重复 hover、键盘 focus、移动 tap 可用，不新增常驻灰字。
4. symbol worker gzip 与本地 fallback 两条返回路径都注入 `data_until`（不改 gzip 产物、不回填）；头部 `#sym-note` 显示数据截止并链接 `#contract`，缺字段显示「未声明」；VaR/ES UI 与 job/风险报告统一为损失正数，仅改显示符号，不改风险原值与计算。

## 实施边界

- 不改 schema、收益/风险/费用数值、回测引擎、worker 执行逻辑、配额、NL A2/A3；不运行真实回测；不做性能/容量/硬件/云迁移；不 commit/push/部署 ECS。
- 不新增主指标卡（第 7 张）、不重算指标、不改 `risk` 原值；帮助页不写营销文案、不堆灰字、不引入第四色相或新 JS 框架。
- 保留 P0 权限语义（默认私有、游客会话归属、showcase verified 公开只读）与结果合同语义（verified/unverified 分类、两种收益口径权威文案）。

## Validation

- TDD 先 RED 后 GREEN：`tests/test_saas_result_help.py`（新，17 例）+ `test_saas_help_copy.py`（+2）+ `test_saas_symbol_ux.py`（+2 API）+ `test_gui_saas_pages.py`（+1 Node harness）；P0-2/P0-1B 既有用例全保留。
- 相关套件 502 passed；全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q`（2651 passed + 5 skipped，零回归）。
- 真实 Chromium（临时 PG + 8099 staging + seed/worker 协议模拟，不跑真实回测）：帮助页锚点导航、模块深链、连续 hover/focus/tap、symbol data_until 与 VaR/ES 正号、1280/375 零 JS error 零横溢；证据 `.tmp/result-understanding/`。
- `scripts/check-progress-docs.sh`、`scripts/git-finalize-check.sh`、`git diff --check` 通过；更新 04/05/08/09/10/11/14/16/17。

## Archive: QRE-SAAS-FIRST-SUCCESS-UX-001（P1 首切片：回测等待状态、worker 离线提示与失败恢复）

## Created By

KIMI_CODE 布置，Step 5 实施（2026-10-25，用户批准计划 big-barda-red-tornado-ghost-rider）

## 目标

在不跑真实回测、不做压测/性能/硬件、不改数据库 schema 的前提下，把已有但未被公网使用的队列位置、worker 心跳和取消能力接到用户界面：

1. 统一任务运行态响应：`GET /api/saas/jobs/<id>` 与 `/api/results/<id>/summary` 的 409 共用一套只读口径（queue_position 仅 queued、worker_online 布尔）；409 增补 strategy_id/error_class/error_message/cancel_requested，failed 返回真实失败原因；不泄露 worker 细节。
2. new.html 准确表达等待：排队位置/离线提示/已等待时间进 wait-mask；单次 15s AbortError 继续轮询；HTTP 500/终态 fail-fast；80 轮上限是独立 PollTimeoutError（不冒充策略失败、不自动提交全量）；createJob 15s 提交超时。
3. job.html 队列/离线/取消/失败恢复：活跃任务取消（自定义模态二次确认，复用 P0-2 游客会话归属）；failed/expired 展示真实 error_message；登录用户可「按原策略重新回测」跳 `/saas/new?strategy=<id>`，游客仅返回新建页；showcase 只读零取消入口。
4. 可访问性与移动：wait-mask 状态文本 aria-live=polite，秒数行纯视觉；375px 无横溢、按钮 44px；不改设计 token/8080/18080。

## 实施边界

- 不改 schema、回测引擎、worker 执行逻辑、结果数值、配额、NL A2/A3；不启动真实 worker、不跑真实回测（浏览器任务全部 seed/worker 协议端点模拟）；不做压测/性能/硬件；不 commit/push/部署 ECS。
- 游客取消必须复用 P0-2 `qre_guest_sid`/guest_key 归属：同会话成功、异会话 401、缺失会话不得看到或取消旧任务；登录用户他人 404；匿名/他人/不存在语义不泄露存在性。

## Validation

- TDD 先 RED 后 GREEN：`tests/test_saas_first_success_ux.py`（21 例）+ `tests/test_gui_saas_wait_mask.py`（3 例）+ `tests/test_gui_saas_pages.py` 新增 25 例 Node harness；旧 fail-fast 用例的 body-pending 预期改为「超时后继续轮询」。
- 相关套件 + 全量 `.venv/bin/pytest tests/ --ignore=tests/data_test -q`（2627 passed + 5 skipped，零回归）。
- 真实 Chromium（临时 PG + 8099 staging + seed/协议模拟）：queued N/离线/running/failed 恢复、游客同会话取消与异会话 401、登录用户取消与原策略重跑回填、15s 临时超时重试恢复、桌面 1280 与移动 375，证据 `.tmp/first-success-ux/`。
- `scripts/check-progress-docs.sh`、`scripts/git-finalize-check.sh`、`git diff --check` 通过；更新 04/05/08/09/10/11/14/17。

## Archive: QRE-SAAS-ACCESS-HARDENING-001（P0-2 测试账号、结果 IDOR 与游客归属）

## Task ID

QRE-SAAS-ACCESS-HARDENING-001（P0-2 测试账号、结果 IDOR 与游客归属）

## Created By

KIMI_CODE 布置，Step 5 实施（2026-10-25，用户批准按统一 Todo 推进）

## 目标

1. 核查 ECS `SAAS_TEST_ACCOUNT_EMAIL/PASSWORD` 是否存在，只报告存在性，不输出凭证。若存在，备份 `/etc/qre-saas.env` 后移除/注释并重启验证正式 Authing/账号登录不受影响。
2. 枚举全部面向用户的 job/result/symbol GET 端点，补齐匿名与其他用户的 IDOR 测试：不得泄露任务存在性，统一既有 401/404 语义；showcase verified 公开行为不变。
3. 新游客结果从“纯 IP 归属”改为随机、HttpOnly、SameSite=Lax 的游客会话 Cookie 归属，防止同 Wi-Fi 互见。Cookie 缺失时由应用自动签发，密钥只用现有 salt，不明文存敏感信息。
4. 旧游客结果允许在原 guest_key 匹配时迁移一次到新随机会话；迁移后旧 key 不再作为新任务归属。明确历史同 IP 风险只限旧数据，新会话彼此隔离。
5. 默认私有、Authing、worker token、结果合同和 showcase verified 语义不变；主动分享留 P1，不做。

## 实施边界

- 使用现有请求/响应和用户鉴权链路，保持最小改动；数据库如需迁移必须幂等、可回滚。
- 不运行真实全量回测，不删除历史任务，不输出或提交任何凭证，不 commit/push/部署，待主 Agent 与用户验收。

## Validation

- 枚举端点清单与测试一一对应；匿名/其他用户/本人/不存在/公开白名单各分支通过。
- 两个独立游客会话结果互不可见；旧结果迁移一次后属新会话，其他会话不得访问；新游客任务不依赖 IP。
- ECS 测试账号只读检查与必要的安全配置修改有备份和正式登录验证。
- 相关与全量测试，真实 Chromium 双游客上下文与移动检查，证据 `.tmp/access-hardening/`。
- 更新 04/05/06/09/10/11/14/16/17/19（如涉及权限）和最终检查；不 commit/push/ECS 代码部署。


## 2026-11-14 实施状态补充

- `QRE-NL-BATCH-DEFECTS-20261114`：实现、定向/邻接回归、真实小样本、10 号自审与 ECS 部署均完成；未跑全量，未 commit/push。
- Game T5/T2：按 46 号契约完成快照、离线 Store 和测试入库，37 passed，游戏两修复已部署。

## 2026-12-22 Brief：RC 提交前预估（A1）与净值跟踪 A2

- 对应 `change_requests/CR-2026-12-22_rc_quote_and_nav_a2.md`（用户明确指令做 A1+A2，价格与扣费不动）。
- 改动面：`rc_pricing.py`（quote 估算纯函数）、`nav_tracking.py`（`pause_reason` 懒补列、`enforce_slot_limit`）、`app.py`（estimate-rc 端点、strategies 列表带跟踪状态、refresh-all/列表/创建/恢复触发超槽收敛、smoke_review 返回 full_params）、`cloud_schema.sql`（`pause_reason`）、`new.html`（运行卡预估块）、`job.html`（冒烟确认卡预估块）、`_records_scripts.html`（跟踪状态链接）。
- 验证命令：`uv run pytest tests/test_rc_quote_and_nav_a2.py tests/test_rc_pricing_m0.py tests/test_nav_tracking_api.py tests/test_nav_tracking_worker.py tests/test_nav_roller_incremental.py -q`；再跑 `test_gui_saas.py`、`test_gui_saas_pages.py`、`test_saas_membership_auth.py`、`test_gui_saas_console.py`、`test_template_inline_js_syntax.py`、`test_no_silent_failure_patterns.py` 与全量 `pytest -q`。
- 部署纪律：先备份 ECS 受影响文件与 `strategy_nav_trackings` 表结构，执行 `ALTER TABLE ... ADD COLUMN IF NOT EXISTS pause_reason`（纯增量可空列），再用 `deploy-ecs.sh` 部署并验证公网。

## 2026-12-22 Brief：个人收款自助闭环与 NL 跨表唯一纠错

- CR：`change_requests/CR-2026-12-22_manual_self_service_and_nl_crossfix.md`（用户「批准都做」）。
- 验证命令：`uv run pytest tests/test_manual_payment_self_service.py tests/test_nl_cross_table_correction.py tests/test_membership_orders.py tests/test_prelaunch_round1_b.py tests/test_gui_factor_correction.py tests/test_nl_factor_pipeline.py tests/test_gui_saas_console.py tests/test_saas_membership_page.py -q`，加模板 JS 语法与静默失败守卫、灰字文案守卫，最终全量 `pytest -q`。
- 生产顺序：先备份 ECS 文件与 `membership_orders` 结构 → 以 `postgres` 角色执行 3 个可空列 `ADD COLUMN IF NOT EXISTS` → `deploy-ecs.sh` 部署代码模板 → 验证公网默认仍关闭（`can_purchase=False`）与开关未开时不破坏原行为。**不擅自打开 `QRE_PAYMENT_ENABLED` / `QRE_MANUAL_PAYMENT_ENABLED`，不发起真实支付**，开关与收款码 URL 留给用户决定并配置后启用。

## 2026-12-22 Brief：收款链路模拟隔离与购买回跳闭环

- CR：`change_requests/CR-2026-12-22_payment_link_hardening_loop.md`（用户「先进行代码上的推进」）。
- 验证：新增 `tests/test_payment_link_progression.py` 先RED后GREEN；跑 `test_manual_payment_self_service.py`、`test_gui_saas_console.py`、`test_membership_orders.py`、`test_saas_membership_page.py`、`test_gui_saas.py`、`test_gui_saas_pages.py`、模板JS与灰字守卫，再跑全量 `pytest -q`。
- 部署：无 schema 变更（纯 py/html），备份后经 `deploy-ecs.sh` 部署并验证默认支付关闭不变；用户未说 commit 前不提交。
