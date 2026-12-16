# 17_JOB_PROTOCOL.md — SaaS 化 job 协议与状态机规范（A1，可直接编码）

> 定稿日期：2026-09-19。本文件是 ECS（调度中心）↔ 家里 worker（执行端）之间
> job 协议的唯一权威定义；编码时以本文为准，偏离需先改本文。
> 上游约束：`15_SAAS_SYSTEMS_DESIGN.md`（架构）、`16_ECS_DEPLOYMENT.md`（ECS 现状）。
> 参考实现：`gui/engine.py`（run 提交/status.json 生命周期/gui_pid 僵尸自愈）、
> `gui/strategy_lab_routes.py`（/api/run 参数结构）、`gui/saas/app.py` + `worker/`
> （M1–M3 已实现的单机过渡版队列——本文是它的目标态超集，差异见 §7）。

---

## 1. 状态机

### 1.1 状态枚举

| 状态 | 含义 | 进入条件 | 负责方 |
|---|---|---|---|
| `queued` | 排队待认领 | 用户提交（或派生 full job）；lease 超时回队 | server |
| `leased` | 已被 worker 认领，未确认开工 | claim 成功返回 | server |
| `running` | worker 执行中（收到首个 heartbeat 起算） | 首个 heartbeat | server（由 worker 心跳触发迁移） |
| `uploading` | 执行完成，产物回传中 | worker 调 result/meta 开始回传 | worker 触发 |
| `completed` | 成功终态 | result 全部回传且校验通过 | server |
| `failed` | 失败终态（attempts 耗尽或不可重试错误） | worker 报 fail 且 attempts 用尽，或错误类别不可重试 | server |
| `expired` | 硬超时终态（见 §5） | 超过 job 级硬超时 | server |
| `canceled` | 用户取消终态 | 用户取消且未进入 completed | server |

### 1.2 合法迁移图

```
queued ──claim──▶ leased ──首个心跳──▶ running ──result 开始──▶ uploading ──校验通过──▶ completed
  ▲                  │                     │                        │
  │                  │租约超时              │租约超时                  │租约超时
  │                  ▼                     ▼                        ▼
  └──回队（attempts+1 未耗尽）◀─────────────┴────────────────────────┘
  │                  │                     │                        │
  │                  └──── worker fail 可重试（attempts 未耗尽）────▶ 回队 queued
  │
  ├── attempts 耗尽 / 不可重试错误 ──▶ failed
  ├── 用户取消（queued/leased/running/uploading 任意时刻）──▶ canceled
  └── 硬超时（见 §5）──▶ expired
```

规则：
- 终态（completed/failed/expired/canceled）不可再迁移；终态不可被 claim。
- 回队时 `status=queued`、`leased_by=NULL`、`lease_expires_at=NULL`，`attempts` 保留累加。
- `leased → running` 是唯一由 heartbeat 驱动的迁移；claim 后 worker 沉默不超 lease 即视为未开工。
- 用户取消不杀进程：worker 在下一次心跳/回传时发现 `cancel_requested`，自行终止并上报（见 §5）。

---

## 2. Job 数据模型

表 `jobs`（PG；列类型以 PG 为准）：

| 字段 | 类型 | 可空 | 默认 | 说明 |
|---|---|---|---|---|
| id | BIGSERIAL PK | 否 | — | |
| kind | TEXT | 否 | — | `smoke` / `full`（仅此两种，同协议不同参数） |
| status | TEXT | 否 | `queued` | §1.1 枚举 |
| idempotency_key | TEXT | 否 | — | 用户侧去重键（§4.5），`(user_id, idempotency_key)` 唯一 |
| strategy_id | BIGINT | 可 | NULL | 引用已保存策略；与 strategy_yaml 二选一 |
| strategy_yaml | TEXT | 可 | NULL | 内联策略 YAML（用户未保存策略时） |
| params_json | JSONB | 否 | `{}` | 回测参数，字段与 /api/run 对齐（§2.1） |
| priority | INT | 否 | 0 | 大者先跑（付费预留） |
| attempts | INT | 否 | 0 | 已认领次数（含失败重试） |
| max_attempts | INT | 否 | 3 | |
| leased_by | TEXT | 可 | NULL | worker_id |
| lease_expires_at | TIMESTAMPTZ | 可 | NULL | 租约到期（§4.1） |
| heartbeat_at | TIMESTAMPTZ | 可 | NULL | 最近一次心跳 |
| progress | SMALLINT | 否 | 0 | 0–100，worker 心跳上报 |
| progress_message | TEXT | 可 | NULL | 人话进度（「正在加载数据」等） |
| cancel_requested | BOOL | 否 | false | 用户取消标记（§5） |
| error_class | TEXT | 可 | NULL | fail 分类（§3.4） |
| error_message | TEXT | 可 | NULL | 用户可读原因 |
| created_at / started_at / finished_at | TIMESTAMPTZ | 可 | now()/-/- | |
| user_id | BIGINT | 可 | NULL | 登录用户；游客可空（会话 Cookie 归属，见 §4.6） |

派生关系：`smoke` job completed 且带 `derive_full` 参数时，server 端自动创建对应
`full` job（同 strategy + params 去掉 smoke 截断），`parent_job_id` 记录来源（可加列）。

**2026-12-16 用户确认扩展（QRE-SMOKE-USER-CONFIRMATION）**：显式 `review_required=true`
的登录用户 smoke 在创建时写入 `smoke_reviews`，锁定最终 YAML SHA-256 与完整参数。完成后
`POST /api/saas/jobs/<id>/smoke-review` 的 approve 复用现有 `/api/jobs` 创建同源 full，reject
不建 full；审核 pending 的 completed 产物延迟清理，决定后再清理。该路径优先于任何旧的自动
派生描述，不改变内部非审核 smoke、游客单股直提或直接 full 的既有行为。

关联表 `share_links`（QRE-SAAS-READONLY-SHARE，2026-10-26）：只读分享链接，`job_id
REFERENCES jobs(id) ON DELETE CASCADE`（删 job 无孤儿，游客每日清理逻辑不变）、
`owner_id REFERENCES users(id)`（仅登录 owner 可创建/撤销；游客不开放）、`expires_at`
NULL=永久、`revoked_at` 撤销即失效、`token_hash` 只存完整 SHA-256(token+salt)（明文仅
创建响应一次）。分享通道只放行该 job 的结果 GET，不改 §1 状态机与 §3 worker 协议。

### 2.1 params_json 字段（与现有 /api/run 对齐）

| 字段 | 类型 | 说明 |
|---|---|---|
| start / end | "YYYY-MM-DD" | 回测区间（必填） |
| mode | "single"/"batch"/"shared" | 默认 batch |
| codes | [ts_code] | 缺省且 all_market=false 且 random_n 空 → 报错（同 /api/run 校验） |
| all_market | bool | 全 A 股 |
| random_n | int 1–2000 | 服务端随机抽样（沿用 QRE-LAB-RANDOM-UNIVERSE 语义） |
| universe | {group, key} | 板块/概念范围（QRE-SAAS-012 体系，worker 侧解析成 codes） |
| initial_cash / max_positions | number/int | |
| commission_rate, min_commission, stamp_tax_sell, transfer_fee_rate, slippage_buy_rate, slippage_sell_rate | float | 费率覆盖（同 /api/run profile_override_keys） |
| stop_loss_pct / take_profit_pct / trailing_stop_pct | float | 可空 |
| engine_impl | "simulator"/"vectorized" | 默认 simulator |
| precheck | bool | smoke job 恒 true（截断由服务端按 kind 生成，前端不传） |

smoke 参数派生规则（server 侧）：1 只固定标的（600519.SH）× 近 6 个月、precheck 语义，
与既有冒烟口径一致。

---

## 3. Worker 协议（4 端点；全部 HTTPS，头 `X-Worker-Token: <token>`，见 §4.6）

### 3.1 `POST /api/worker/jobs/claim`（长轮询）

请求：
```json
{"worker_id": "home-pc-1", "wait_seconds": 30, "capabilities": {"engine": "streaming", "max_job_kind": "full"}}
```
- server 持有请求最长 `wait_seconds`（默认 30s），有任务立即返回。
- **空响应**：200 + `{"job": null}`（不是 404/204，worker 收到后继续下一轮）。
- 取任务 SQL：`SELECT ... WHERE status='queued' ORDER BY priority DESC, id FOR UPDATE SKIP LOCKED LIMIT 1`，同事务置 `leased` + 租约。

响应（有任务）：
```json
{"job": {
  "id": 123, "kind": "full", "strategy_yaml": "...", "params_json": {...},
  "attempt": 2, "lease_expires_at": "...", "hard_deadline": "...",
  "cancel_requested": false
}}
```

### 3.2 `POST /api/worker/jobs/<id>/heartbeat`

每 **60s** 一次（worker 实现允许 55–65s 抖动）：
```json
{"worker_id": "home-pc-1", "progress": 42, "message": "回测中 2100/5200"}
```
响应：`{"ok": true, "cancel_requested": false, "lease_expires_at": "..."}`。
- server 侧动作：`heartbeat_at=now()`、`lease_expires_at` 顺延、`progress/message` 更新；首个心跳把 `leased → running`。
- **progress 口径（P0-9 §8.11，2026-11-03）**：batch 流式回测由 runner 按「逐股产物目录数 / 预期股票数」真实计算（5% 起步、90% 封顶），shared/single 等无逐股中间产物的模式只更新 message 不报百分比（**不虚构执行百分比**）；执行完 95「产物回传中」，分片上传期间 95→99 ramp 并续租。worker 侧单调守卫：进度不回退。
- **终态进度由服务端落定（Required Fix 2，2026-11-03 job 212 实测）**：completed 后 heartbeat 会被拒（WHERE 只放行 leased/running/uploading），因此 `progress=100 / progress_message='结果已回传'` 由服务端在置 completed 的同一事务写入（files 全部落盘 / meta-only / 旧单包三条路径同口径）；worker 不发 completed 后心跳。partial upload 保持心跳原值，不提前 100。
- `cancel_requested=true` 时 worker 必须尽快终止执行并走 §3.4 fail（error_class=`canceled`）或直接静默退出（server 已置 canceled）。
- 心跳时 job 已非本 worker 持有（409）→ worker 立即停止该 job。

### 3.3 `POST /api/worker/jobs/<id>/result`

分两步（避免大 multipart，便于断点重传）：
1. `POST .../result/meta`：`{"summary": {...}, "chart_data": {...}, "tag_analysis": {...}, "data_until": "...", "files": [{"name": "equity_curve.csv", "size": 12345, "sha256": "..."}, ...]}` → server 校验后返回 `{"upload_token": "..."}`，job 置 `uploading`。
2. `POST .../result/files`（multipart，带 upload_token）：逐个上传产物文件。
全部校验通过 → `completed`；缺文件/校验失败 → server 按可重试处理（回队或 fail）。

**分片上传（P0-9，CR-2026-11-03；协议零变化）**：manifest 文件数可能远超
`MAX_FORM_PARTS`（全市场回测实测 1,537，item3 达 26,026），单请求必 413。
worker 按「≤100 文件或 ≤8 MiB」**分批多次 POST 同一端点**：服务端每批落盘后按
`upload_token` 幂等结算（已落盘文件不进 `remaining`），全部到齐才 `completed`——
断点续传、重复提交覆盖写、批间顺序无关。任一批 4xx/传输失败即抛
`CloudError(status)`，走 §3.4 分类落终态。旧 worker 单包 POST 仍被接受
（parts ≤ 5000 时 200）；分批是对任意大小 manifest 的根治，配置放大只是抬高上限。

**回传完整性元数据（P0-9 §8.5，additive）**：`result/meta` 请求体可带
`result_files`（`{truncated, max_total_bytes, included_count/bytes,
skipped_count/bytes, total_local_bytes, missing_count, skipped_files[≤50]}`）
与 `symbol_details`（逐股详情产物统计）。超 20 MiB 预算跳文件时
`truncated=true` + 跳过计数——**显式标记，不再静默丢弃**。服务端落
`results.result_files` JSONB 列（schema 幂等 `ADD COLUMN IF NOT EXISTS`，
ECS 老库由 DBA apply；应用层懒补列，缺列降级不写），`GET /api/results/<id>/summary`
增量返回 `result_files`（null=老结果/缺列）。旧 worker 不带这两字段 → 存 NULL，
既有字段形状不变。

**结果合同（QRE-SAAS-RESULT-CONTRACT-001，2026-10-25；协议不变）**：worker 请求体**不新增字段**。服务端在接收 `result/meta`（及旧单包 `/result`）时注入 `results.result_contract`：合同版本、`data_until`、两种收益口径（曲线=日收益累乘交集口径剔注入；总收益=初始资金加权）、验证状态。历史行该列为空，由应用层显式例外表归类（58/66 verified、74 未验证），不按时间推断。worker 与引擎零改动。

**数据截止只读字段（QRE-SAAS-RESULT-UNDERSTANDING，2026-10-25；协议不变）**：`GET /api/results/<id>/symbols/<code>` 响应新增 `data_until`（= `results.data_until`，ISO 日期或 null）。worker 回传 gzip 与本地 fallback 两条返回路径都由**接收层/响应层**注入，gzip 产物、worker 与引擎零改动、不回填历史；页面头部展示「数据截止 YYYY-MM-DD」并链接口径说明，缺值显示「未声明」。公开使用说明页 `GET /saas/help`（无鉴权门槛，不属 worker 协议）。

### 3.4 `POST /api/worker/jobs/<id>/fail`

```json
{"worker_id": "home-pc-1", "error_class": "engine_error", "error_message": "...", "retryable": true}
```
error_class 枚举：

| error_class | 含义 | retryable |
|---|---|---|
| `strategy_compile_error` | 策略 YAML/表达式不合法 | 否（直接 failed） |
| `data_missing` | 因子/行情缺失 | 否 |
| `engine_error` | 引擎运行异常 | 是 |
| `system_error` | worker 资源/系统错误 | 是 |
| `result_upload_error` | 产物回传失败（传输/5xx，P0-9 2026-11-03 新增） | 是 |
| `result_upload_http_<4xx>` | 产物回传被云端拒绝（如 `result_upload_http_413`，P0-9 新增） | **否**（直接 failed） |
| `canceled` | 响应取消 | —（终态） |

> **P0-9 说明（2026-11-03，源自全期全量压测实测）**：回传失败此前只打日志「等租约过期
> 重排」，job 会滞留 `uploading`，随后被 §4.2 的超时回队重排回 `queued`，
> **同一份已算完的结果会被重复执行**（实测 42 分钟 / 6 GB 白跑）。因此回传失败必须
> 显式调 `fail` 落终态：4xx 归 `result_upload_http_<code>`（不可重试——重试无意义），
> 传输/5xx 归 `result_upload_error`（可重试）。worker 侧白名单与 SaaS 侧
> `ERROR_CLASSES` 各存一份，由 `tests/test_result_upload_error_classes.py` 锁一致性。
>
> **P0-9 后续（2026-11-03，同一 CR 剩余五项）**：①回传改分片上传（≤100 文件/批，
> 根治 >1000 part 的 413，见 §3.3）；②上传期间心跳携带 progress 并续租
> （95→99 ramp，防 30 分钟上传硬超时）；③`result_upload_error` 亦由 §4.2 的
> reaper 在「uploading + 已有 results + 租约过期」时落库（worker 死在回传中途的兜底）；
> ④worker 沙箱目录 `/tmp/qre-worker-job<id>-*` **只在 completed 且云端完整副本
> 已确认（应传 blob 全部落盘、无 20 MiB 截断）时清理**；上传失败/上传开关关闭/
> 截断/取消/过期/未知终态一律保留本地（可能是唯一完整副本），叠加目录归属
> 判定（Required Fix 2026-11-03：初版「安全终态即删」会误删唯一副本，已废止）；
> ⑤`progress/progress_message` 由 runner 的逐股产物计数真实驱动（§3.2）。

retryable=false → 直接 `failed`；retryable=true 且 attempts<max_attempts → 回队。

---

## 4. 租约与故障语义

### 4.1 参数（server 配置，可调）

| 参数 | 值 | 说明 |
|---|---|---|
| 租约时长 | 15 min | claim/每次心跳顺延 |
| 心跳间隔 | 60 s | 远小于租约，容忍 ≥10 次丢包 |
| max_attempts | 3 | 第 3 次失败置 failed |
| claim 长轮询 | 30 s | |

### 4.2 超时回队

server 侧定时扫描（或每次 claim 时顺带）：`status IN (leased,running,uploading)
AND lease_expires_at < now()` → attempts<max_attempts 则回队，否则 failed。
这从协议层根除单机版「执行器死了 status 永远 running」的僵尸问题
（本地 gui_pid 自愈的分布式等价物）。

**防重算例外（P0-9 §8.15，CR-2026-11-03）**：`uploading` 且已有 `results` 行
（meta 已入库、blob 回传中途 worker 死亡）→ **直接 failed**
（`error_class=result_upload_error`，message「回传中断、结果不完整」），**不回队**——
回队会让同一份已算完的结果整单重算（压测实测 42 分钟 / 6 GB 白跑）。无 results
行的 uploading（meta 事务未落成的理论态）与 leased/running 维持原回队语义
（重试 attempt 会覆盖 results 行）。worker 主动回传失败时按 §3.4 落终态，
本条只兜「worker 进程死在回传中途」。

### 4.3 幂等

- claim：SKIP LOCKED 保证一任务只被一个 worker 拿走。
- result/meta：重复提交按 `upload_token` 幂等（同 token 覆盖写）。
- fail：对已终态 job 返回 200 no-op。

### 4.4 重复提交去重（用户侧）

`(user_id, idempotency_key)` 唯一约束；重复 POST 返回 200 + 既有 job（不新建）。

### 4.5 idempotency key 格式

客户端生成 `uuid4`；浏览器端每个「开始回测」点击生成一次（防双击/重试重复扣配额）。

### 4.6 认证

worker → server：`X-Worker-Token: <预共享密钥>`（env SAAS_WORKER_TOKEN，未配置 server 返回 503）。
用户 → server：登录用户 `Authorization: Bearer <session token>`（15 号文档 §1）。
游客（未登录）归属（QRE-SAAS-ACCESS-HARDENING-001，2026-10-25）：**不按 IP**。
Cookie 缺失时 server 签发随机 `qre_guest_sid`（HttpOnly/SameSite=Lax），
`jobs.guest_key = sha256("gsess:"+sid+salt)[:32]`；旧版 sha256(IP+salt) 行仅在
同一 IP 的新会话首次创建任务时一次性迁移到新键（先迁移后计数），迁移后旧键
不再参与归属。游客 NL 编译限流例外地仍按 IP（成本口径）。协议字段与状态机不变。

---

## 5. 取消与超时

- **用户取消**：`POST /api/jobs/<id>/cancel` 置 `cancel_requested=true`。
  queued → 直接 canceled；leased/running/uploading → worker 下次心跳（≤60s）发现标记后终止并停止回传，server 置 canceled；completed/终态 → 409。
- **硬超时**（server 配置，可调）：smoke **10 分钟**、full **6 小时**，自 `started_at`（首个心跳）起算；
  超时 → `expired`（终态，不回队）。上传阶段硬超时单独 30 分钟（自 uploading 起算）。

---

## 6. 服务端存储选型：内测期纯 PG（SKIP LOCKED），不上 Redis

结论：**内测期用 PG 的 `SELECT ... FOR UPDATE SKIP LOCKED` 当队列，不引入 Redis**。
理由：
1. ECS 只有 2G 内存，少一个常驻组件就是少一份 OOM 与运维面（Redis 持久化/密码/监控都是事）；
2. 队列语义（claim/租约/回队）全部是 PG 行级事务能精确表达的，SKIP LOCKED 是 Postgres 队列的成熟模式；
3. 内测量级（每日几十~几百任务）PG 毫无压力；
4. 单机过渡版（gui/saas + worker/）已用 PG 跑通 lease/heartbeat/result 全链路。
何时再上 Redis：队列深度长期 >1000 或 claim 延迟成为瓶颈时，以同一协议换实现（协议与存储解耦，本文不含任何 PG 专属语义泄漏到 worker 协议层）。

---

## 7. 与现有代码的映射（迁移对照表）

单机版 `status.json`（gui/engine.py run record）→ 本协议 job 字段：

| status.json 字段 | job 字段 | 备注 |
|---|---|---|
| run_id | 外部展示 id（`job-<id>` 或 uuid 列） | 历史 run 导入时保留原 run_id 于 `legacy_run_id` |
| status: running | queued/leased/running（按 gui_pid 活性折算） | 导入时无进程一律 failed |
| status: completed / failed | completed / failed | |
| mode / start / end / codes | params_json.mode / start / end / codes | |
| initial_cash / max_positions | params_json 同名 | |
| executor / engine_impl | params_json.engine_impl（executor 废弃，worker 恒 module） | |
| profile_overrides | params_json 费率平铺字段 | 展开为 §2.1 费率键 |
| stop_loss_pct / take_profit_pct / trailing_stop_pct | params_json 同名 | |
| precheck / full_params | kind=smoke + 派生关系 | full_params 即 full job 的 params_json |
| created_at / finished_at | created_at / finished_at | |
| error | error_message（error_class=engine_error） | |
| gui_pid | —（废弃，由租约替代） | |
| artifacts | results 产物清单（§3.3 files） | 单机版文件路径 → 上传文件清单 |
| sandbox_strategy / promotion_gate | —（lab 流程概念，不进协议） | |

与 M1–M3 已实现过渡版（gui/saas/app.py + worker/）的差异（升级到本协议时要做）：
- 状态枚举扩充：`done → completed`，新增 `uploading/expired/canceled`；
- claim 从短轮询改长轮询（30s）；heartbeat 从「仅续租」升级为携带 progress/message；
- result 从单包 JSON 改为 meta+files 两步（产物文件上云/OSS）；
- 新增 idempotency_key、cancel_requested、hard deadline、error_class 分类；
- jobs 表相应加列（迁移脚本随 A2 实现时提供）。

---

## 8. 用户侧运行态响应字段（QRE-SAAS-FIRST-SUCCESS-UX-001，2026-10-25）

> 本节是公网前端可消费的**只读运行态契约**：状态机、租约、取消语义均不变，
> 只是把既有队列/心跳/失败数据以不泄露 worker 细节的方式暴露给页面。

| 端点 | 新增字段 | 口径 |
|---|---|---|
| `GET /api/jobs/<id>`（含 `/api/saas` 别名） | `queue_position` | 仅 `queued`：同优先级按 `created_at` 先后，前面还有几个 queued 任务（§3.1 claim 同序） |
| 同上 | `worker_online` | 仅未终态（queued/leased/running/uploading）：任一 worker `last_heartbeat_at` 距 now < 3 分钟 → true。**只回布尔**，不回 worker 名称/地址/槽位/资源 |
| `GET /api/results/<id>/summary>` 未完成 409 | `queue_position` / `worker_online` / `strategy_id` / `cancel_requested` / `error_class` / `error_message` | 与上行同口径；failed 的 `error_message`/`error_class` 即 §3.4 落库值（用户可读原因）。仅任务所有者或既有合法只读调用方（showcase verified）可达 409，匿名 401/他人 404 语义不变 |

取消端点（§5）对游客开放（2026-10-25）：`POST /api/jobs/<id>/cancel` 按会话 Cookie
归属（§4.6 `qre_guest_sid`/guest_key）——同会话可取消（queued 直接 canceled；
leased/running/uploading 置 `cancel_requested`），异会话/无 Cookie 401（与不存在同体，
不泄露存在性），登录用户他人任务 404，终态 409。showcase 只读 job 不提供取消入口。

前端消费纪律（与本文档一致）：不虚构执行百分比或预计完成时间；排队/离线/已等待时间
为全部可展示运行态；前台等待超时（new.html 80 轮）必须与策略失败区分。

---

## 9. NL 编译限频与缓存（QRE-SAAS-NL-A2A3，2026-10-26，不属于 job 协议）

> `POST /api/saas/nl/compile` 是**同步编译端点**（LLM 调用，不创建 job、不进状态机），
> 其配额与缓存落在 cloud_schema 两张独立表上，与本文档的 job/租约/取消语义无关：

| 表 | 用途 | 口径 |
|---|---|---|
| `nl_rate_limits` | PG 原子编译计数（替代原 /tmp 文件计数，跨 worker/重启可靠） | `scope=guest_daily`（游客每日 10，超限 403/code=`guest_nl_limit`）/ `member_minute`（会员每分钟 6，超限 429/code=`nl_rate_limited`+`reset_seconds`；会员每日仍不限）；admin role 不计数。单条 `INSERT … ON CONFLICT DO UPDATE … WHERE hits < limit RETURNING`，并发不突破 |
| `nl_compile_cache` | 相同输入复用已通过校验的编译结果 | key=规范化描述（NFKC+空白折叠）+ model + 规范化 base_url + 完整 `build_system_prompt()` 哈希 + `NL_COMPILER_CACHE_VERSION`；只存 `ok=true` 完整结果（无 API key）；命中不调用 LLM 也不占配额；同 key 用 `pg_advisory_xact_lock(hashtext(key))` 防并发重复调用，不同 key 不串行 |

约束：不改 `gui/nl_compiler.py` 的编译/纠错/YAML 校验；失败与 `not_configured`（503）
不缓存；缓存版本覆盖 Prompt 文案与因子目录，编译后处理变化须手动 bump。
worker 与 job 状态机零改动。
