# 付费内测上线前审查报告与专项修复方案（2026-12-20 Round 1）

- **审查基线**：分支 `perf/backtest-10x`，HEAD `3835052`（含当前工作区全部 21 项未提交/未跟踪改动，特别是 `symbol_store` 生产化文件）
- **审查方式**：全程只读代码与配置审计（未修改代码、未操作生产库、未跑全市场回测、未发起支付、不记录真实密钥/DB URL/IP）
- **轻量实测**：`tests/test_symbol_store.py` + `tests/test_postgres_store.py`（`51 passed in 0.48s`）；本地复现 `wechat_native.py` 中文 body `latin-1` `UnicodeEncodeError`；验证 `api_smoke_review` `test_request_context` 的 `Content-Length` 行为。
- **总判定**：**暂不建议立即开启付费内测**。完成本文「最小上线修复清单（第 5 节）」并通过 Round 2 复审后，方可进入**有条件小规模个人收款内测**。

---

## 1. 上线阻塞项总览（P0 必修 / P1 建议内测前修）

### 1.1 P0 阻塞项（13 项，上线前必须闭环）

| 编号 | 分类 | 问题摘要 | 关键证据位置 |
|---|---|---|---|
| **P0-1** | 计费/履约 | 个人收款阶段完全缺少「管理员人工确认收款 & 幂等发放权益（含 9.9 元 `single_full`）」入口（UI/API/CLI 全缺）；现有 `console/users/<id>/tier` 不可替代（无 `single_full`、不写 `member_expire_at` 变永久付费会员、无订单与审计留痕） | `gui/saas/payments.py:289-354,401,520`；`templates/console.html:64-66,334-356,626-635`；`gui/saas/app.py:5773-5793`；`gui/saas/membership.py:161` |
| **P0-2** | 支付 | 微信 Native `_call` 以 `str` 传中文 `description`，启用后 4 个中文 SKU 必现 `UnicodeEncodeError: 'latin-1'`（502 并关单） | `gui/saas/wechat_native.py:73-76`；`gui/saas/payments.py:14-18,330-332` |
| **P0-3** | 登录/会话 | `gunicorn --workers 2` 下 `SECRET_KEY` 为进程内随机值、`oidc_states` 存进程内存，Casdoor 回调约 50% 失效 | `deploy/saas/qre-saas.service:17`；`gui/saas/app.py:1600,3499,3516`；`gui/saas/oidc_client.py:146-165` |
| **P0-4** | 安全/配额 | 客户端可向 `POST /api/saas/jobs` 注入 `params.db_url`（SSRF/任意 PG 探测）与 `params.codes_auto_fill`（1 股扩为 5000 股占轻槽） | `gui/saas/app.py:3647-3770`；`worker/runner.py:300,338` |
| **P0-5** | 配额绕过 | 省略 `codes`/`random_n`/`universe`/`all_market`（或空数组/空对象）完全绕过 `max_codes` 与 `quota_pool='large'`，免费会员可跑全市场、付费档无限跑全市场 | `gui/saas/membership.py:103-140`；`gui/saas/app.py:3700,3788`；`gui/engine.py:573-574,581` |
| **P0-6** | Agent API | 若生产开启 `QRE_AGENT_API_ENABLED=1`（**待验证**）：任意登录用户可自签 `allow_full_market=true`/`nightly_only=false`/`rate_per_minute=0` Token 绕过全部配额；且多组合 sweep 共享 `yaml_texts[0]` 全部错跑 combo 0 | `gui/saas/agent_api.py:181-202,1077-1082,1107-1108,1128-1156,1238,1319,2046-2139`；`gui/saas/app.py:4219-4222` |
| **P0-7** | 冒烟状态机 | `api_result_files` 调用 `cleanup_terminal_smoke` 漏传 `connection=conn`，事务未提交 `completed` 时第二连接误判并立刻删盘（`api_fail_job` 同病） | `gui/saas/app.py:4689-4691,4726,4738`；`gui/saas/smoke_review.py:57-68` |
| **P0-8** | 冒烟/执行 | `strategies.yaml` 按 `(user_id, name)` 原地覆写，而 `api_claim_job`/`api_result_meta`/`api_result_summary`/`saas_job_report_json` 读 `strategies.yaml` 不读 `input_snapshot.yaml`，破坏冒烟→正式哈希绑定 | `gui/saas/app.py:1955,3833-3846,4090-4091,4219-4222,4522,4589,5166`；`deploy/saas/cloud_schema.sql:46-54` |
| **P0-9** | 新存储开关 | `worker/runner.py:338` 传非空 `db_url` 使 `gui/engine.py:549-553` 走 `DatabaseSettings(market_db_url=db_url)`，**生产 worker 实际完全绕过了 `QRE_FACTOR_TABLE_SCHEMA`、`QRE_MARKET_DAILY_TABLE` 和 `QRE_PRICE_BASIS`** | `worker/runner.py:338`；`gui/engine.py:249,549-553`（及 `nl_compiler.py:348`、`admin.py:150`、`factor_wizard.py:270`、`research_run.py:162`、`apps/cli.py` 11 处） |
| **P0-10** | 引擎/复权 | `QRE_PRICE_BASIS=raw` 时 `postgres.py:96-118` 将价格乘 `adj_factor`（后复权尺度），但下游用后复权价算手数与 5 元最低佣金，且 `symbol.html:2250` 用 QFQ K 线减 HFQ 成交价算浮盈（**切勿在未修此项前先修通 P0-9 并保持 `raw`！**） | `data/postgres.py:94-118`；`data/settings.py:37-38,64`；`gui/lab_result.py:730-738,1006,1155-1183`；`templates/symbol.html:2249-2250` |
| **P0-11** | 引擎/前视 | `load_security_metadata` 将最新全市场 `MAX(trade_date)` 快照（且不滤 `suspend_type='S'`）贴到全历史；`shared.py` 存在同根 `close`/`high` 前视与缺行持仓归零；`universe.py` `min_amount` 用全窗口均值；`evaluation/signals.py` 未禁 `shift(-1)`/`bfill()` | `data/postgres.py:360-405`；`portfolio/shared.py:88,118,251-252,268,514,595-601,656,718,822-832`；`portfolio/universe.py:225-248`；`evaluation/signals.py:93-103` |
| **P0-12** | 报表/指标 | `full_market_report.py` 6 处单位/字段错误（batch `net_profit` 存收益率、`expectancy` 恒 `0.0`、`sharpe` 被格式化为 `%`、`net_profit/小数回撤`、shared `open_trade_count` 恒 `None`、shared `best/worst` 键名错标）；个股页将**股票自身买持夏普**显示为策略夏普 | `portfolio/full_market_report.py:225-248,665-666,708,738-743,1018-1019,1221-1224`；`gui/lab_result.py:1210-1232`；`templates/symbol.html:647,654` |
| **P0-13** | 新存储同步 | `symbol-store-daily.timer`（工作日 17:10）早于 `panel-factors-daily.timer`（17:45），无 `flock`/依赖/告警，`min(latest)` 会倒退覆盖 `sync_watermarks` 至 T-1；`factors._pit_financial_panel`（99 列）漏出 `FACTOR_TABLES` 且被测试正则漏过 | `deploy/systemd/symbol-store-daily.{timer,service}`；`scripts/sync_symbol_store_latest.py:26-30`；`data/symbol_store.py:11-30,108,115,131-145`；`tests/test_symbol_store.py:30` |

### 1.2 P1 重要风险项（建议内测前同步修复）

- **P1-1（`single_full` 硬校验绕过）**：`app.py:3695-3704,3788`、`membership.py:103-150` — `single_full` 放行跳过 `random_n<=2000`、合法整数与 `start<=end` 校验（非法 `random_n` 直接 500）。
- **P1-2（资金与核销竞态）**：`payments.py:484-498,534-569,583-608,641-676,688-704`、`app.py:6226-6248` — 退款 vs 核销无 `FOR UPDATE` 竞态（可退款+白跑）；`close_order` 无行锁可覆盖 `fulfilled`；`restore-single-run` + 管理员 `retry` 可 1 单跑 2 次。
- **P1-3（续费/退款逻辑漏洞）**：`payments.py:236-248,254-275,596` — 连购两单退首单因取 `MAX(ends_at)` 白嫖 30 天；买低档覆盖降级 `diamond`；续费重置 `member_since` 刷新周期次数；月卡用尽仍可自助全额退款。
- **P1-4（SMS 与 IP 限流缺陷）**：`app.py:1049-1051,1119-1140,1205-1220,3196-3228` — 短信码无错码锁定且消费 `UPDATE` 无 `AND used_at IS NULL`；发码限流读 `remote_addr`（nginx 下恒 `127.0.0.1`，10 次/时可全站 DoS）且驻留单 worker 内存；`_client_ip()` 信任最左 `X-Forwarded-For`（可绕过游客限流及劫持未迁移历史游客任务）。
- **P1-5（会话与盐值安全）**：`app.py:68,260,304,3277,3388,3431,5810-5813`、`cloud_schema.sql:23-28`、`base.html:287,425-429` — `sessions.id` 明文入库、存 `localStorage`、无服务端 `logout`、禁用账号不清 session；`SAAS_AUTH_SALT` 缺省回退 `"qre-saas-dev-salt"`。
- **P1-6（支付表 DDL 与 Native 健壮性）**：`payments.py:75-115,174-208,317,420-473`、`wechat_native.py:31-46` — `ensure_payment_tables` 每次请求发 DDL（非 owner 角色必 500）；Native 未配时开灰度会静默落 `simulator`；缺 `QRE_WECHAT_API_V3_KEY` 预检、退款回调路由与迟到支付异常落库。
- **P1-7（NL/YAML 与冒烟展示失真）**：`new.html:131-141,439-448,1011-1034,1284-1370`、`gui/engine.py:561-566,638-640,760-835`、`worker/runner.py:398-414`、`job.html:42` — 表单默认 `holding=20`/`exit=open` 覆盖 NL 结果；`gui/engine.py` 忽略 YAML `risk.*`/`universe.*`/`portfolio.*`、`single` 忽略止损、`stop_loss_pct=0` 崩溃；SaaS `new.html` 仍未修 doc 52；冒烟页承诺看“买卖点”但 worker 跳过 `tag_analysis` 与个股详情。
- **P1-8（Worker 协议与上传健壮性）**：`app.py:209,1263-1266,1363,1387,4212,4614,4638-4686`、`worker/daemon.py:160,335,479,501`、`worker/client.py:148,174` — `result_upload_error` 仍会触发整单重算；`api_result_files` 不查 `cancel_requested`/`leased_by`/`lease_expires_at`、token 放 query string 进日志、未用 `hmac.compare_digest`、`dest.resolve()` 缺失；`started_at` 在 claim 计时且重排不重置；`result/meta` 不刷 `heartbeat_at`；3m 心跳阈值与 15m 租约失配；上传重试不跳过已传文件且不重试 `CloudError(status=None)`。
- **P1-9（并发公平与配额漏洞）**：`deploy/saas/qre-saas-worker.serial.conf:7`、`app.py:453-472,2291-2339,3748-3766,4589`、`membership.py:103-115` — `0 light + 2 heavy` 饿死冒烟/个股详情；游客/会员计数缺行锁；`smoke`/`stock_pool` 无频次上限且 `stock_pool` 绕过因子上限；`quota_pool` `random_n=1999`/`4160` 股逃逸；`backtest_usage` 被非 full 任务污染。
- **P1-10（A 股规则与指标合同）**：`markets/ashare.py:17-30,63-73,88-109`、`portfolio/risk.py:12,43`、`gui/static/perf-metrics.js:150-177`、`data/assembler.py:20-70`、`portfolio/shared.py:260-303,546-548` — 印花税/过户费未分历史费率；默认滑点 `0` 与 YAML `0.0005` 矛盾；`689xxx.SH`/科创创业北交 ST/创业板 2020-08-24 前/银行家舍入/只查 `raw_open`；`perf-metrics.js` 缺口错位；Sharpe `rf=0` vs `0.03`、3 套 Sortino、2 套 Alpha、`252` vs `365.25` 年化；`assembler.build(ts_codes=None)` 漏滤 `920%.BJ`；`NaN`/`0` 价格与 `0*NaN` 污染权益。
- **P1-11（大结果、删除序与运维）**：`app.py:4398-4411,4657,4839-4848,5124-5149,5210,5313`、`agent_api.py:1465-1469,1633-1676`、`cleanup.py:25-39`、`tests/test_showcase_roller.py:439`、`deploy/saas/pull-ecs-backup.sh:11` — `_result_cols` 默认拉全量 `chart_data`；`gzip.decompress` 无上限；删任务先删盘后删库且无在途/showcase 保护；`api_worker_signals_ingest` 循环内早退会提交半批；`backtest_store` 缺读取水位检查、位置式 `SELECT *`、漏日/除权不补；测试文件硬编码密码；ECS 备份 `0644` 且无恢复演练、无 `/healthz`/告警/`purge_expired_agent_artifacts` timer；新引擎文件仍未入库。
- **P1-12（冒烟审核竞态与 NL 缓存）**：`app.py:2067-2075,2155,4070-4118`、`nl_compile_support.py:30`、`nl_compiler.py:488,512,599` — approve/reject 释放 `FOR UPDATE` 后并发竞态；`NL_COMPILER_CACHE_VERSION` 未随 `81a1018` 递增、备模污染主模缓存、503 仍扣次。

---

## 2. 链路结论与五维度评分

- **注册→登录→会话**：不可靠（P0-3、P1-4、P1-5）
- **套餐/9.9 元权益/个人收款**：硬阻塞（P0-1、P0-2、P1-2、P1-3、P1-6）
- **策略输入/NL→YAML/配额**：存在绕过与失真（P0-4、P0-5、P0-6、P1-1、P1-7）
- **冒烟测试→用户确认**：闭环断裂（P0-7、P0-8、P1-7、P1-9、P1-12）
- **正式全量回测**：引擎口径与同步有雷（P0-9、P0-10、P0-11、P0-13、P1-8）
- **结果查看/下载/清理**：读 ACL 可靠，指标与清理有错（P0-12、P1-11）

**五维度评分**：引擎正确性 `5.0/10`｜性能（含 `backtest_store`）`5.5/10`｜并发与稳定性 `4.5/10`｜安全 `4.0/10`｜运维 `4.5/10`。

---

## 3. 已验证可靠（修复时务必保持，不要破坏）

- 全部 16 个 `/api/saas/console/*` 端点均调用 `_require_admin` 且 nginx 屏蔽公网访问；常规订单、权益、分享、结果读/下接口均严格按 `user_id`/`guest_key`/分享/showcase 隔离，防路径穿越。
- `PRODUCTS` 服务端唯一定价；`membership_entitlements`/`payment_events`/`refunds` 具唯一约束；`single_full` 核销与 `api_claim_job` 分别使用 `FOR UPDATE` / `SKIP LOCKED`。
- Native 默认关闭（`QRE_PAYMENT_ENABLED=0`、白名单空、`SAAS_PAYMENT_SIMULATOR` 仅认 `app.config`）。
- 检查范围内无 SQL 拼接注入；`yaml_guard.py` `safe_load` + AST 白名单；密码 PBKDF2-HMAC-SHA256 + `hmac.compare_digest` + 5 次错锁；`api_tokens`/`share_links` 存加盐哈希；仓库历史无云密钥泄露。
- `single_symbol` 与 `vectorized` 常规无止损下因果性/T+1/逐值一致；批量预留本金曲线自洽；小样同步不推全局水位；无 GPU/VRAM 依赖。

---

## 4. 文档与实际代码不一致清单

1. `09_CODING_HANDOFF.md:5` / `11_AGENT_STATE.md:24,29` 称生产 worker 已启用 `backtest_store`/`raw` 并完成回退演练，实为 `runner.py:338` + `engine.py:549-553` 绕过三个 env；`825.920s` 实跑 `qfq` 且缺 `parity.json`；基线引擎耗时为 `9107.096s`（同引擎 `simulator` 约 `6.78×`）。
2. `CR-2026-12-16_symbol_store_production.md` 称读取前检水位、`ON CONFLICT` 重写除权、10 表、timer 未启用；实际无读取前检查、`DELETE+INSERT SELECT *` 单日同步、已建 18 表仍缺 `_pit_financial_panel`、timer 已在 17:10 运行。
3. `job.html:42` 称“确认买卖点”，`worker/runner.py:398-414` 对冒烟跳过了 `tag_analysis` 与个股详情。
4. `new.html:130,136-141,173,184` 与执行实现矛盾（止损 `0` 崩溃、冒烟 20 股/180 天、默认 `holding=20` 覆盖 NL）；doc 52 仅修 8081 未修 SaaS `new.html`。
5. `24_PERF_METRICS_CONTRACT.md` 与 `portfolio/risk.py`/`replay.js`（`rf=0`）、`perf-metrics.js`（缺口错位）、`symbol.html:647`（股票自身夏普）不一致；`ashare_daily_default.yaml` 滑点 `0.0005` 与代码默认 `0.0` 不一致。
6. `17_JOB_PROTOCOL.md` 与 `cloud_schema.sql:138`（`max_attempts` 3 vs 2）、`app.py:4212`（`started_at`）、`app.py:4638`（上传期取消）、`worker/daemon.py:479`（`result_upload_error` 重试）不一致。
7. `templates/login.html`、`new.html:185`、`console.html` 与 `51` 号文档多处文案仍为旧“注册会员不限”或漏算 `starter`/`advanced`/`diamond`。

---

## 5. 最小上线修复清单（供 WSL Agent 专项实施与 Round 2 复审对照）

按批次推进，每批均需补对应自动化测试与真实验证证据（**涉及权限/配额/限流变更须同步遵守 R-ADMIN-001 在 `console.html` 可视化，新 UI 遵守 R-UI-001 禁止灰色小字备注**）：

### 批次 A：安全红线与生产开关止血（对应 P0-3/4/5/6、P1-1/4/5/11）
- [x] **A1**：保留键统一在 `app.py:241` 的 `RESERVED_JOB_PARAM_KEYS` 剥离；`worker/runner.py` 仅取 worker 环境连接。测试 `test_reserved_job_params_are_removed_before_server_defaults`、`test_upload_and_worker_security_contract`。
- [x] **A2**：`membership.py:103` 起缺失/空范围按全市场计；`validate_scope_params` 独立硬校验，single_full 不再绕过。测试 `test_missing_scope_is_all_market`、`test_single_full_cannot_bypass_hard_scope_validation`。
- [x] **A3**：`app.py` 仅在显式 `QRE_AGENT_API_ENABLED=1` 时注册 Agent API；生产已设 0，9090 同源显示。测试 `test_agent_api_is_not_registered_by_default`。
- [x] **A4**：`app.py` 环境化 SECRET_KEY 并在生产缺失拒启；`oidc_client.py:146` PG 一次性 state；`app.py:75` PG SMS 桶、`app.py:1234` 五次错码锁与条件消费；nginx 已启用 X-Real-IP。测试 `test_secret_key_is_stable_and_production_requires_configuration`、`test_oidc_state_is_shared_and_one_time_across_app_workers`、`test_sms_wrong_code_locks_and_consume_is_conditional`。
- [x] **A5**：上传接口具备 header 常量时间比较、取消/租约校验、resolve containment 与代码规范化；worker client 已改 header；测试密码已移除。测试 `test_upload_and_worker_security_contract`、`test_no_hardcoded_database_password_in_showcase_test`。
- [x] **A6（生产只读核验）**：生产 env 已有强 SECRET_KEY/AUTH_SALT、Cookie Secure=1、dev/bypass/stub 均关闭；Agent API=0、X-Real-IP 生效；备份/SQL 文件权限收紧至 0640。`/saas/nl-quality` 继续由管理员鉴权隔离。未输出任何敏感值。

### 批次 B：个人收款人工履约闭环与计费竞态（对应 P0-1/2、P1-2/3/6）
- [x] **B1**：`payments.py:552-670` 新增管理员订单列表、manual 同事务确认履约与撤销；`console.html` 有人工工作台；直接调档强制有效天数（`app.py:5886`）。测试 `test_manual_single_full_confirm_is_atomic_and_idempotent`、`test_manual_confirm_requires_exact_amount_and_admin`、`test_manual_membership_refund_restores_previous_entitlement`、`test_consumed_single_full_cannot_be_manually_refunded`。
- [x] **B2**：`wechat_native.py:75` UTF-8 bytes；缺 Native 且未显式模拟时 503 fail-closed；`payments.py:78` 先查 information_schema 并缓存。测试 `test_wechat_chinese_description_is_utf8_bytes`、`test_missing_native_does_not_silently_create_simulator_order`、`test_payment_table_check_is_cached_and_nonowner_safe`。
- [x] **B3**：close/退款/恢复均加行锁；Native 退款引入 refund_pending 防止核销竞态；重试拒绝已恢复 single；续费不重置 member_since、不高档降低档、退首单保留后续权益；旧会员不限文案已改。测试 `test_manual_membership_refund_restores_previous_entitlement` 与 `test_gui_saas_console.py` 全文件。

### 批次 C：冒烟确认与 NL/YAML 执行一致性（对应 P0-7/8、P1-7/9/12）
- [x] **C1**：result files/fail 清理复用 conn；claim/meta/结果列均优先 input_snapshot；approve/reject 以 approving 条件迁移防竞态；仅 full 记 SU。测试 `test_worker_reads_immutable_input_snapshot`、`test_smoke_cleanup_reuses_transaction_and_usage_only_full`、`test_smoke_user_confirmation.py`。
- [x] **C2**：冒烟页如实提示交易统计而非承诺个股买卖点；`new.html` 增加 syncCompiledExecution 与 YAML 解析绑定，0 止损不提交；`gui/engine.py:120` 正值归一、spec 回退且 single 透传。测试 `test_engine_risk_fallback_and_single_symbol_propagation`、`test_nl_compile_binds_execution_form_and_zero_stop_is_disabled`。
- [x] **C3**：worker 轻槽=1；已有 results 的上传失败不再重算；删除先库后盘并拒删在途/showcase。测试 `test_upload_failure_does_not_recompute_existing_results`、`test_light_slot_and_safe_delete_contract`。

### 批次 D：引擎口径与 `backtest_store` 止雷（对应 P0-9/10/11/12/13、P1-10）
- [x] **D1（严防联动雷区）**：生产已先锁定 `QRE_PRICE_BASIS=qfq` 并保留回滚 `/tmp/qre-saas-worker.env.bak-round1-d`；`gui/engine.py:113` 与其他入口只覆盖 URL，env 的 schema/table/basis 均生效且枚举 fail-closed。测试 `test_db_url_does_not_bypass_env_store_and_basis`、`test_price_basis_is_validated`。
- [x] **D2**：`postgres.py:202,336` 逐日 PIT 且滤 S；`full_market_report.py` Sharpe/净利润/期望值/未平仓/best-worst 单位修正；个股夏普改策略净值；perf metrics 按日期成对差分；禁负 shift/bfill；全市场滤 920 与零价。测试 `test_metadata_is_point_in_time_and_excludes_suspensions`、`test_no_lookahead_shift_or_backfill`、`test_all_market_filters_untrusted_and_zero_prices_do_not_pollute_equity`、`test_report_units_and_symbol_strategy_sharpe_contract`、`test_perf_metrics_aligns_each_return_by_date`。
- [x] **D3**：timer 改 18:10 且在 panel 后，service flock+OnFailure；watermark 两处 GREATEST；`_pit_financial_panel` 已补建 14,388,477 行（源/副本一致）；目录守卫正则已补；读取前 `assert_current` fail-closed。测试 `test_symbol_store_monotonic_watermark_and_pit_panel`、`test_symbol_store.py`、`test_postgres_store.py`。
- [x] **D4**：`app.py:1682` `/healthz` 真实 DB 探针，nginx 已补转发，公网 200；systemd verify 通过；ECS 最终回滚 `/tmp/qre-deploy-20261220T114616Z.bak`。未 commit/push，等待 Round 2。

---

## 5.1 Round 2 精准返修证据（2026-12-21）

- **SMS 窗口锁死**：`app.py:75-94` 两个 UPSERT 改为 `CASE WHEN window_start=EXCLUDED.window_start`，跨窗口重置 hits=1 并始终 RETURNING。真实 PostgreSQL 测试 `test_sms_rate_limit_resets_after_real_pg_window_rollover` 验证同分钟第二次拒绝、回拨分钟/小时后放行且 hits=1。
- **Agent API fail-closed**：`app.py:6410` 缺省 QRE_AGENT_API_ENABLED=0；`test_agent_api_is_not_registered_by_default` 删除环境变量后验证无 `/api/agent/*` 路由。
- **前视静态闸**：`evaluation/signals.py:28` 起 shift/pct_change/diff 的位置及 periods 参数均要求静态非负整数，覆盖 periods=-1、0-1、变量等绕过。
- **0 值风控**：`new.html:1031-1033` sl/tp/ts 统一仅正值提交。
- **价格口径红线重申**：`QRE_PRICE_BASIS=raw` 内测期仍禁用，生产 worker 继续锁定 `qfq`；本次未改变该安全边界，未修改生产数据、未跑全市场回测或真实支付。
- 定向：`uv run pytest tests/test_prelaunch_round1_a.py tests/test_prelaunch_round1_d.py -q` = **32 passed**；四文件指定回归 = **113 passed**。Round 2 未 commit/push，交最终放行确认。

## 6. 明确延后项（本轮专项修复不做，避免过度设计）

- 微信 Native 退款回调路由、定时退款轮询、月卡阶梯退款（待商户号获批后再按 `54` 号手册收尾）
- Agent API / MCP 商业化与多维 SU 计费闭环（内测期关闭即可）
- 北交所/科创板 200 股起步+1 股递增、历史分档印花税精确表、`shared_cash` 组合引擎大重构（若内测不主推 `shared_cash` 可先在 UI/文档明确范围与已知限制）
- Redis 队列、OSS 迁移、完整 Prometheus/Grafana/Sentry 栈、`worker/sandbox.py` 全量容器化

## 5.2 外部最终放行与提交（2026-12-22）

- 外部 Agent 已完成 Round 2 验证并通过；用户随后明确批准 commit/push。
- 全部 Round 1/Round 2 改动已提交为 `f49781ad88ea369d772d809f2c310adf17df665f` 并推送 `origin/perf/backtest-10x`。
- 本结论仅放行代码审查，不等同批准真实收费；生产支付与 Agent API 继续关闭，worker 继续锁定 `qfq`。

## 5.3 后续安全与稳定性加固（2026-12-22）

- 会话：新Bearer仅哈希入库，旧明文惰性迁移；服务端logout、前端吊销和生产盐fail-closed完成。相关379 passed/14 skipped，浏览器退出验证通过。
- NL：主备缓存按实际provider隔离，版本`2026-12-22.1`；未配置LLM不扣次。相关111+184 passed。
- Worker：回队重置started_at、meta刷新心跳、断网有限重试。相关45+88 passed。
- 轻任务：冒烟/股票池每分钟6次，YAML股票池按tier因子限制，9090同源显示。相关243 passed/14 skipped。
- 结果/信号：gzip解压上限64MiB，watch_id事务前校验杜绝半批写入。相关66 passed。
- 上述均已部署ECS和本机服务，未commit/push；真实商户支付仍不在范围内。
- 最终全量 **4144 passed、38 skipped、0 failed，329.23s**，`scripts/git-finalize-check.sh`通过。
