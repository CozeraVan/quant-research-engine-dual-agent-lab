# 14_LAUNCH_ROADMAP.md — 上线路线图与工作手册（2026-09 定稿）

> 面向：未来的人类开发者或 AI。读完本文 + `12_UI_STYLE_GUIDE.md` 即可无缝接续。
> 本文件只沉淀计划与约定；逐任务流水账看 `05_PROGRESS.md`，单任务交接看 `04_TASK_HANDOFF.md`。

---

## 1. 项目现状总览

**QRE 引擎能力**（截至 2026-09-15）：

- 日线下载（tushare → 本地 PostgreSQL）、因子计算（Alpha191 全量 + 技术指标族）、回测（单标的 / 批量 / 共享资金三模式，simulator 与 vectorized 双实现）、FRM 风险报告（VaR/ES/回测/压力测试）。
- 日更定时链：qre-refresh.timer 驱动增量更新与策略刷新。
- 流式批量回测（2026-09-14 落地）：股票数 >250 或全市场时按块加载/跑/落盘，内存峰值有界。

**三个端口分工**：

| 端口 | 服务 | 角色 |
|---|---|---|
| 8080 | qre-gui | 管理台（因子库/刷新/策略管理），**冻结，不许动** |
| 8081 | qre-gui-lab | 策略实验台（面向普通用户的正式 UI） |
| 18080 | 静态预览 | UI 设计稿 `synthesis.html`（已冻结，UI 唯一基准） |

**近期成果**（commit c714820 / 7e3f94a / 807928e 等）：

- 流式批量回测：内存峰值 941MB→299MB（500只×2年实测）；5 年全市场实测峰值 ~513MB（14 分钟采样 383–534MB 有界往复）。
- precheck bug 修复：流水线第③步曾硬编码 `precheck: true`，导致「完整回测」实际只跑 180 天截断小样本（full_params 无消费方）；已改 false，小样本验证由冒烟步骤承担。
- 僵尸 run 自愈：提交时 status.json 写 `gui_pid`，列表读取时 `_reap_zombie_run` 判死（无 PID/PID 不一致/探活失败）自动标 failed 并注明检测原因与时间。
- 空 CSV 修复：流式路径无交易个股的空 DataFrame 落盘为无表头空文件，读回抛 EmptyDataError → 读侧容忍（`_DiskBackedSingleResult._read` 捕获返回空 DataFrame，字节兼容）。
- 记录页时区本地化（`LabUI.fmtLocalTime`，后端 UTC 存储不变）、超额收益列+排序、整行可点、胶囊按钮、36px 等高控件。
- 内存限额：qre-gui-lab 与 qre-gui 的 MemoryMax 2G→8G（/etc 线上 unit；仓库 deploy/ 模板保持 2G 基线不动）。

## 2. UI 设计规范（要点；完整版见 12_UI_STYLE_GUIDE.md）

- **唯一基准**：8081 正式 UI 以 18080 设计稿 `/home/van/qre-outputs/ui-drafts/synthesis.html` 为准（已冻结，一个字节不许再动）。淡紫主题（主紫 #6750A4 系）+ A股红涨绿跌（红 #C93A3A / 绿 #1E8E5A 只给涨跌）+ 黑白灰。
- **工作纪律（铁律）**：UI 改动先在 18080 设计稿上做、用户验收后才移植 8081；8080 管理台一行不动；lab 侧改动**原位改模板，不重写页面**；冲突一律以 18080 为准。
- **已验证交互规范**（归纳自 lab-theme.css 定稿）：表格整行可点（行内按钮/链接自身拦截）；「查看结果」类入口用淡紫胶囊 view-link；行内混排控件统一 36px 等高（form-grid）/30px（栏头部）；排序表头 ▲▼ 且空值恒排最后；折叠区容器透明化（防双背景套娃）；运行状态徽章用紫点呼吸（不占红绿）；时间戳 UTC 存、前端转本地显示。

## 3. ECS 上线架构（已定稿，勿再推翻）

**目标环境**：阿里云 ECS 2C2G（47.119.127.40，Ubuntu 24.04），域名 aguhuice.com，ICP 备案已通过。

**分工原则（2G 内存约束驱动）**：

- **ECS 只跑**：Flask Web + Redis 队列 + PG 用户小库（仅存用户/策略/结果元数据；shared_buffers ≤256MB；总内存预算 ~1.2G）。
- **123GB 行情库/因子库与回测计算留在家用 PC（WSL）**。
- 家用宽带无公网 IP → 家里 worker **主动向云端 Redis 队列拉任务**（纯出站连接，不做内网穿透），算完结果回传云端小库。
- LLM 编译走 DeepSeek/Kimi API（密钥只在服务端 env）。
- 大文件（Excel 明细等）未来走 OSS 而非 ECS 直吐（3M 带宽约束）。
- **安全基线**：安全组只开 80/443/22；Redis/PG 绑 localhost；密钥走环境变量，禁止入库入仓。

## 4. ECS 迁移路线图（分阶段）

### Phase 0 — 本地前置（部分已完成）
- 回测执行器与 Web 解耦：队列协议定义（job schema：strategy_yaml/params/run_id/回调），本地验证。
- 现状：流式回测已落地，执行器拆独立服务列为挂起项（见 §7）。
- 验收：本地起「web + worker」两进程经 Redis 跑通一条 NL→编译→回测→结果链路。

### Phase 1 — ECS 环境安装（照做清单）
- 系统：`apt install python3.12 python3.12-venv redis-server postgresql nginx git`；创建 `qre` 用户。
- PG（2G 适配）：`shared_buffers=256MB`、`work_mem=8MB`、`max_connections=30`、`effective_cache_size=1G`；建小库 `qre_cloud`（仅元数据表）。
- Redis：`bind 127.0.0.1`、`maxmemory 256mb`、`maxmemory-policy allkeys-lru`。
- Python 栈：与仓库 `.venv` 同版本（`pyproject.toml` 为准）；**不装** tushare 数据同步依赖。
- systemd：模板用 `deploy/hardened/`（注意其中 MemoryMax=2G 为仓库基线，ECS Web 用 1G 即可；worker 在家里）。
- 验收：redis-cli ping 通、PG 可建表、venv 可 import 引擎、nginx 返回静态占位页。

### Phase 2 — Web 层部署
- 代码拉取 + venv + env 文件（0600，gitignore 已覆盖）；systemd unit（hardened 模板改造）+ Nginx 反代 8081→80；HTTPS 走 Let's Encrypt（certbot --nginx）。
- 验收：http→https 跳转、证书自动续期定时器在、8081 端口对外不可见、页面 200。

### Phase 3 — 家里 worker 服务化 + 端到端联调
- 家里 PC：worker systemd 服务（轮询云端 Redis，纯出站）；断线重连与任务租约（lease）语义。
- 验收：ECS 提交 → 家里 worker 拾取 → 算完 → 结果在 ECS 页面可见；worker 重启不丢任务。

### Phase 4 — 域名切换 + 灰度
- 域名解析切 ECS IP；先白名单内测再公开。
- 验收：aguhuice.com 全链路可用；一周无 P0。

## 5. 已知的坑与运维手册（两周实测踩坑）

1. **WSL 镜像网络端口抢占**：Windows 的 iphlpsvc 动态端口排除 + portproxy 会抢占/黑洞 WSL 端口。案例：8081 被一条 `::1→127.0.0.1` portproxy 堵死，服务活着但 curl 不通。排查命令：Windows 侧 `netsh interface portproxy show all`、`netsh int ipv4 show excludedportrange protocol=tcp`；WSL 侧 `ss -tlnp`。修法：删 portproxy 或换端口。
2. **WSL localhost 转发 IPv4/IPv6 黑洞**：监听 `::` 时 Windows 转发只命中一侧协议族；服务显式绑 0.0.0.0 与 :: 双栈最稳（qre-gui-lab 已双栈）。
3. **OOM 与 MemoryMax 的教训**：先靠提限额（2G→8G）止血是治标——**引擎流式化才是正解**（峰值 941MB→299MB）。限额只能兜底，且限额会掩盖内存 bug 的暴露。
4. **precheck 语义**：`/api/run` 的 `precheck: true` 只跑截断小样本并记录 full_params（无自动续跑）。流水线里小样本验证由冒烟步骤承担，正式提交必须 `precheck: false`。
5. **curl 本地服务加 `--noproxy '*'`**：本机装了 Clash，否则本地请求走代理失败。
6. **UI 验证用真 Chromium，不信 jsdom**：jsdom 无排版/字体/真实事件时序，曾漏报；Playwright headless-shell 在 `~/.cache/ms-playwright/`，脚本放 `~/.kimi-code/skills/smart-web-scraper/`（有 node_modules），node 在 `/home/van/codex-local/node-v22/bin/node`。
7. **共享输出目录**：lab /api/run 的 output_dir 多 run 共用会互相覆盖，审计以 run 目录 artifacts 为准（worker 已有持久化）；output_dir 隔离列为后续改进。

## 6. 工作流约定（vibe coding 主战场在 WSL）

- **commit 需用户逐次批准**；未批准前一律不 commit、不 push。
- 改代码同步更新 `docs/agent/05_PROGRESS.md`（pre-commit hook 会检查）；任务级状态写 `11_AGENT_STATE.md`。
- 测试基线命令：`cd <repo> && .venv/bin/pytest tests/ -q`；当前基线 **2072 passed + 4 skipped**（不许变红）。
- 子代理分工惯例：agent-97 后端/worker，agent-105 UI/lab。
- **铁律**：全量回测前先小样本冒烟（流水线已固化）；18080 设计稿冻结不动；8080 管理台不动；配色纪律不破（淡紫+红绿+黑白灰）。

## 7. 挂起 / 远期任务清单

| 任务 | 状态一句话 |
|---|---|
| 聚类动量因子研究 | 8080 已有 demo 页（v7 前端性能已优化），策略化未启动 |
| Alpha191 因子本地化 | 计算入库已完成（191 个全量在库）；固定池训练IC→时间外回测驱动已落地，因子研究按门禁继续，不自动全量 |
| cluster-ashare 聚类 | 数据库已建（company_tags 三层），消费场景待扩 |
| 回测执行器拆独立服务 | R6 证明必要性（GUI OOM 杀回测），ECS Phase 0 前置项 |
| 回测 output_dir 隔离 | 共享目录多 run 覆盖问题，待改 |
| 缺因子申请闭环 | 8081 已能提交申请（JSONL），自动补因子入库未做 |
| 策略 NL 生成增强 | DeepSeek 编译可用（有因子名纠错层），macds 类缺列仍需人工修正 |
| 分时级别数据源调研 | 未启动 |
| SaaS 多用户层 | saas app 代码保留（鉴权/队列/工作流），模板被否后按 lab 观感重做挂起 |
| ECS 部署 | 备案已过，Phase 0–4 见 §4 |

## 8. 下阶段任务清单（2026-09-29 用户拍板，TOKEN 恢复后启动，brainstorm 后执行）

| # | 任务 | 要点 |
|---|---|---|
| N1 | 管理台集中优化 | a) 游客测试统计口径（次数/成功率/热门策略）；b) 会员权限管理：管理台可配游客/注册/付费会员的回测时间范围、每日次数、标的范围等参数（参数化入库，不写死）；c) 会员阶梯留空占位：权限分配系统先建好框架（角色→权限映射表），付费等级与权益一一对应待未来用户增长后填 |
| N2 | SEO 优化 | 让百度/Google/Bing 可收录：sitemap.xml、robots.txt、meta description/keywords、OG 标签、结构化数据、服务端可渲染的首页文案；百度搜索资源平台+Google Search Console 提交 |
| N3 | 引擎压力/性能测试 | 测当前配置（ECS 2C2G + 本机 worker 32G）下：每小时可处理多少个全期全量回测任务；并发多少任务不 OOM/不超时；产出容量报告，作为 R2 弹性调度的输入 |
| N4 | 安全防护初步 | 防 DDoS（nginx 限流/阿里云基础防护）、SQL 注入复查（全链路参数化查询审计）、XSS/CSRF、接口限流、敏感端点（console/feedback）访问控制复核 |

> 执行顺序建议：N1（管理台，内测运营刚需）→ N4（安全，公网暴露面）→ N3（压测，出容量基线）→ N2（SEO，持续见效慢，早提交收录）。启动前逐项 brainstorm 对齐颗粒度。

## 9. 数据源评估记录（2026-10-03）

- **HiThink-Tech/Financial-API**（同花顺官方 hithink-finance，fuyao.aicubes.cn）：官方维护、统一 API Key，REST/MCP/CLI/Python SDK/DuckDB 多接入。日线/财务/估值/交易日历/指数板块/涨跌停与 Tushare 高度重叠，**可作 Tushare 稳定互备**（断更事故的保险）；公开 API 不含分钟 K/tick/L2，**解决不了分时数据需求**。结论：值得注册看额度，作为互备源候选，暂未接入。
- **simonlin1212/a-stock-data**（2026-09-29 评估）：爬虫型 34 源聚合，腾讯分钟 K（1~60min）是分时数据候选，但稳定性/合规性弱，只配当备胎。暂不接入。

## 10. 容量基线（2026-10-03 N3 压测，本机 worker）

| 指标 | 数值 |
|---|---|
| 单任务全量（全A×2年） | 110.8s / 峰值 5.79G |
| 2 并发 | 各 118.5s（-7%）/ 各 5.79G |
| 安全并发上限 | 4（内存闸门：6G × N ≤ 25.6G） |
| 吞吐 | 串行 ≈32 次/时；4 并发 ≈120+ 次/时 |

> R2 弹性调度以"内存余量 ≥ 6G"为全量任务准入条件；多任务排队时多开少核，单任务时集中核心。

### R2 已落地（2026-10-03，commit d5da0dd / 965362d 起）

- **任务分级**：`jobs.weight_class`——light（smoke / ≤5 显式标的）走 2 个轻量槽（预算 1.5G/个），heavy（板块/全市场）走 3 个重量槽（预算 6G/个）；合计 21G ≤ 25.6G。分类器 `classify_job_weight()`（saas/app.py）。
- **分类认领**：`POST /api/worker/jobs/claim` 支持 `classes=light|any`；轻槽只领轻任务，游客单股测试永不被全市场任务堵死。
- **内存闸门**：槽位领取前查 /proc/meminfo MemAvailable（轻 2000MB / 重 6500MB，env 可配），本机有其他负载时 worker 自动降速。
- **子进程隔离**：每个 job 在 fork 子进程执行（GIL/内存隔离，OOM 只死子进程报 exitcode，取消可 terminate）。
- **cgroup 兜底**：user systemd `MemoryMax=26G`（实测委派生效）；超限杀 worker，任务租约过期自动重排。
- **ECS 配套**：gunicorn 改 gthread 2×8（sync 2 workers 被长轮询饿死的坑）；qre-saas.service / qre-worker.service 均收编 deploy/saas/。
- **排队可视化**：job 详情 `queue_position`；console overview 队列深度拆轻/重。

---

## 11. 公测阶段最高优先级（2026-10-25 用户拍板）

未来一段时间以**公网优化和用户体验为最高优先级**。第四入口（外部 AI Agent API）排在最后，设计仅记录于 `docs/superpowers/specs/2026-10-25-external-agent-api-brainstorm.md`，不在本轮启动。

**当前范围修订（2026-10-25 用户再次拍板，优先于本节其他顺序表述）**：现阶段不做任何压力测试、深度性能测试、硬件扩容或其他硬件相关推进，只聚焦公网中用户直观可见、可感知的产品体验。P0-3 的容量实测、磁盘/备份演练和 §11.4 扩容工作全部暂停；§11.7 整体上云仅保留长期方案，不启动。worker 离线时的明确排队/维护提示归入首次使用体验，不做容量或硬件调参。**移动端、App 端与可访问性深化按用户最新要求暂时跳过并挂起。** 当前顺序为：P0-2 权限加固验收发布 → 首次成功路径（NL 编译反馈、排队/等待/错误/重试、worker 离线提示）→ 结果理解与集中帮助 → 默认私有的可撤销只读分享 → 经典策略及结果操作 UI → NL A2/A3 → 公测运营反馈与关键浏览器自动化。NL A2/A3 仅作为减少等待、失败和重复编译的体验支撑，不扩展为性能工程。下文保留容量、云迁移、移动/App 和性能条目仅为完整 backlog，均不得在当前阶段主动启动。

**NL A2/A3 已验收发布（2026-10-26，QRE-SAAS-NL-A2A3，已 commit/push + ECS）**：`nl_rate_limits`（PG 原子计数：游客 guest_daily=10 保持 403/code=guest_nl_limit；会员 member_minute=6 超限 429/code=nl_rate_limited+reset_seconds，每日仍不限；admin 不计）+ `nl_compile_cache`（规范化描述+model/base_url+完整 prompt 哈希+缓存版本生成 key；同 key 咨询锁防并发重复 LLM；只缓存 ok=true，命中不调 LLM 不占配额）。**R-ADMIN-001 管理台同步**：9090 总览「自然语言编译」卡直接读执行常量展示游客/会员/admin 限额与缓存条目/累计命中/限流计数（同源，无第二套配置）。发布前全量 2753 passed + 6 skipped；公网纯编译两次 cache_hit false→true、YAML 一致、未建回测；隧道临时 admin 验证 overview nl 字段与常量/表计数一致。详见 04/05/09/11。下一主线为公测运营反馈与关键浏览器自动化。

### 11.1 对 Step 5 全项目审查的复核意见

主 Agent 认同其核心判断：日线引擎与数据底座已较成熟，当前主要风险是**数字可信度、公网权限与运维容量**，不是继续堆引擎功能。优先级作以下修正：

1. `price_basis` 先核查再定性，不能未经实测宣布线上结果错误；历史产物先隔离/标注未验证，不为了公测大面积回填。经典策略只展示已验证结果。
2. 默认私有 + 端点 IDOR 是 P0；主动分享链接属于 P1 的传播能力，不阻塞首批内测。
3. NL A2（持久限频）与 A3（编译缓存）应提到 P1，直接关系公网成本和编译速度；A1/Jev 输入裁判可后放。Step 5 所述“内存计数”已过时，当前游客 NL 限流是文件计数，仍需覆盖注册账号与成本侧。
4. 禁 root、文档漂移和测试 flake 是运维 P1，不与数字可信度混为同一级别。
5. 扩容先实测再采购：家里 worker 是算力瓶颈，ECS 2C2G 是 API 小层，不能一概升级。GPU 对当前 CPU 回测无直接收益。

### 11.2 P0：邀请用户前的可信与安全底线

| 顺序 | 工作包 | 可验收结果 |
|---|---|---|
| P0-1 | 结果口径与历史产物治理 | 核查 worker `price_basis` 与因子复权口径；页面区分日复利曲线和资金加权总收益；未验证旧结果隐藏或明显打标；经典策略只保留已验证项 |
| P0-2 | 权限与账号安全 | 核查并移除内置测试账号（若存在）；所有结果 GET 补归属/IDOR 自动化；游客归属改 IP+会话 Cookie 或明确迁移；默认私有保持不变 |
| P0-3 | 容量与单点韧性 | 先小样本效率测试，再做受控容量实测；输出当前吞吐/并发/P95/内存曲线；worker 离线时网页明确维护/排队而非无限等待；ECS 磁盘水位、结果保留清理、备份恢复演练落地 |

**公测放行规则**：P0 不全完成则不扩大邀请。发现数字口径不确定时宁可下线相关展示，不用“看起来很好”的结果做推广。

**P0-1A 核查结论（2026-10-25）**：worker 环境与实际进程均 `QRE_PRICE_BASIS=raw`；stock_daily 为原始价并含 adj_factor，job74 订单为原始价尺度。Step 5 的 price_basis 疑点排除，不重跑经典策略。后续 P0-1B 只做结果合同版本、口径标签和历史未验证结果隔离。

**P0-1B 实施结论（2026-10-25，Kimi，未 commit/push/部署）**：结果合同已落地——`gui/saas/result_contract.py` 为唯一权威（版本 `2026-10-25.1`；曲线口径=日收益累乘交集口径剔注入，总收益口径=初始资金加权 Σfinal/Σinitial−1；显式例外表 58/66=verified、74=unverified、其余历史默认未验证；分类不依赖时间）。新结果在 worker 回传接收层带合同，worker/引擎/历史数值零改动；`/api/saas/showcase` 与 showcase 公开只读通道只放行 verified（74 不再公开可见，白名单行/job/产物保留，属主照旧可见）；页面用可见徽标 + data-tip 区分两种收益口径。全量 2559 passed + 5 skipped，真实 Chromium 1280/375 通过，证据 `.tmp/result-contract/`。**上线前置**：ECS 需 DBA apply `deploy/saas/cloud_schema.sql` 的 `results.result_contract` 列（app 账号非 owner）。
**P0-2 发布结论（2026-10-25，commit `0799890` 已 push + ECS）**：①ECS 内置测试账号已移除，正式 Authing 链路保持正常。②全部用户侧 job/result/symbol GET 的 IDOR 矩阵落地（`tests/test_saas_access_hardening.py` 31 例）：匿名 401、其他用户 404、不存在与他人错误体逐字节一致、showcase verified 公开只读 200、未验证白名单项同样 401/404。③游客归属已从纯 IP 改为随机 Secure/HttpOnly/SameSite=Lax 会话 Cookie（`qre_guest_sid`；归属键同形同列，**无 schema 变更**），旧 IP 归属结果在新会话首次创建任务时一次性迁移。发布前全量复跑 2590 passed + 5 skipped；真实 Chromium 同 IP 双游客隔离 + 移动 375 通过。ECS 仅同步 app.py 与 cloud_schema.sql 注释并重启 qre-saas；公网双独立游客 Cookie 值不同、私有 74 匿名 401、58 verified 200、showcase 仅 58/66。备份 `/tmp/qre-access-hardening-pre-20261025-release/`；证据 `.tmp/access-hardening/` 与 `.tmp/access-hardening-production/`。

### 11.3 P1：公测首周用户体验与转化

1. **首次成功路径**：自然语言输入→编译→小样本验证→结果。重点做 NL A2 持久配额、A3 编译缓存和明确错误/重试；展示队列位置、预计等待和可取消操作，避免重复提交。
   **首切片已发布（2026-10-25，QRE-SAAS-FIRST-SUCCESS-UX-001，commit `a84a9a3`）**：队列位置、worker 在线/离线提示、已等待时间进入 new/job 两页；取消（含游客会话归属）与失败恢复（真实 error_message + 按原策略重跑）可用；单次轮询超时不误判失败、80 轮前台超时分流任务页、不自动提交全量。全量 2629 passed + 5 skipped，真实 Chromium 12/12，ECS 公网文件与权限回归通过。
   **NL A2/A3 已部署待人工验收（2026-10-26，QRE-SAAS-NL-A2A3，未 commit/push）**：游客每日 10 次改 PG 原子计数（跨 worker/重启可靠，403/code 不变），会员 6 次/分钟防突发（429/nl_rate_limited/reset_seconds，每日仍不限），admin 不限；相同输入命中版本化编译缓存（key=规范化描述+model/base_url+完整 prompt 哈希+缓存版本），命中不调用 LLM 也不占配额，失败不缓存。管理台同步（R-ADMIN-001）：9090 总览「自然语言编译」卡展示真实生效限额与缓存/限流计数。全量 2731 passed + 6 skipped；公网纯编译两次 cache_hit false→true、YAML 一致、未创建回测。备份 `/tmp/qre-nl-a2a3-pre-20261026/` 与 `/tmp/qre-nl-console-pre-20261026/`；验收通过后才 commit/push。
2. **结果理解与分享**：补集中帮助中心/指标口径、数据截止与费用说明；默认私有前提下增加可撤销、可设有效期的只读分享链接。经典策略只展示验证过且可复现的内容。
   **首切片已发布（2026-10-25，QRE-SAAS-RESULT-UNDERSTANDING，commit `9fd3b3d`）**：公开 `/saas/help` 使用说明页（七锚点），合同文案同源；job/symbol 模块精准深链；五类磨损卡/费率/基准/重播提示补全；symbol 两路径注入 data_until，VaR/ES 统一损失正数；个股过户费重复显示已修。全量 2653 passed + 5 skipped，真实 Chromium 10/10，ECS 帮助页与个股 data_until 验证通过。剩余：默认私有的可撤销只读分享链接（P1 条目 6）。
   **只读分享已发布（2026-10-26，QRE-SAAS-READONLY-SHARE，commit `08b4a27`）**：`share_links` 只存完整 token 哈希（明文仅创建响应一次）；创建/列表/撤销三个 owner API；单 job 绑定公开只读通道（无效/过期/撤销/错 job 不降级，也不回退 showcase）；未验证结果可分享且徽标保留、showcase verified 门不变、游客不开放；job/profile 分享 UI 与「只读分享」chip。最终全量 2688 passed + 5 skipped，真实 Chromium 12/12；ECS schema 与公网创建→匿名只读→撤销验证通过，临时链接已清理。剩余：经典策略及结果操作 UI 精修。
   **结果页精简已发布（2026-10-26，QRE-SAAS-UI-DECLUTTER-001，commit `8accb66`）**：job/showcase/个人记录不再展示结果合同与新旧口径，系统内部合同与 verified 权限不变；job/symbol 模块帮助深链删除，保留悬停提示；help 改桌面侧边栏目与 20px 标题，窄屏双列导航。全量 2689 passed + 5 skipped，真实 Chromium 6/6；公网五个页面与六文件哈希验证通过。小游戏/Steam 仅保留想法并挂起。
   **经典策略与结果操作 UI 已发布（2026-10-26，QRE-SAAS-CLASSIC-ACTIONS-UI，已部署待人工验收、未 commit/push）**：showcase 底部灰字长文改「复现经典策略」问号提示 +「新建同款策略」主按钮，页头备注与 `#sc-hint` 删除；job「下一步」与「分享结果」合并为「结果操作」卡（保存/确认信号=主按钮、信号/分享=次按钮，状态文本去灰字，信号 T+1 提示移入问号），新增 `syncResultActionCard()` 按组可见性控制外层（游客/只读整体隐藏）；按钮 ≥44px、375px 不横溢。TDD RED→GREEN（新 12 例 + 既有断言更新），全量 2701 passed + 5 skipped，真实 Chromium 9/9；ECS 备份 `/tmp/qre-classic-actions-pre-20261026/` 后同步三文件仅重启 qre-saas，公网验证通过。验收通过后才 commit/push。
3. **[挂起] 移动端、App 端与可访问性深化**：用户 2026-10-25 明确暂时跳过；既有移动适配和 Chromium 测试资产保留，未来由用户明确重启。
4. **运营反馈闭环**：管理台优先看编译失败率、回测成功率、排队时长、游客到注册转化、热门失败原因；意见反馈按类型分派，不先堆会员等级和付费功能。
   **已部署待人工验收（2026-10-26，QRE-SAAS-PUBLIC-BETA-OPS，未 commit/push）**：9090 管理台新增「公测运营」tab（`GET /api/saas/console/ops`，窗口 today/7d/30d/all，admin 门禁不变）——NL 编译次数/成功率/缓存命中率/失败原因 Top5/统计起点（新表 `nl_compile_events`，只存 ok/cache_hit/error_class/scope/created_at，不存策略文本/API key/原始 IP，**自功能上线起统计、上线前显示「—」**，超限拒绝不计入分母）；回测（kind='full'，smoke 与用户主动取消不计入）成功率/平均排队/平均执行/失败原因 Top5；游客到注册转化（游客独立会话=guest_key 去重——仅覆盖提交过任务的游客；新增注册=users.created_at；**二者无关联，不计算转化率**——ratio=null + measurement=unlinked，未扩展用户追踪 schema）；反馈按类型/状态计数；分母为 0 一律 null→「—」。**时间窗口 today 按 Asia/Shanghai 自然日**（`_now_shanghai()` + zoneinfo；原 UTC 零点漏当日凌晨 8 小时）。**反馈分类闭环（最小可用，不建工单系统）**：feedback 增 category（bug/experience/factor/other）/status（open/doing/done/closed），提交 allowlist、console 筛选与状态流转端点，用户隔离/每日 20 条/admin 鉴权全保留。**关键浏览器自动化**：可重复执行资产落 `deploy/saas/public-beta-audit/`（seed/browser_audit/run_audit；复用 `.tmp/browser-venv` Playwright + `.tmp/ms-playwright` Chromium，未进生产依赖；stub LLM + worker 协议模拟，不跑真实回测），覆盖游客/登录、新建页、NL 编译 stub、任务等待/失败恢复、结果只读与权限、反馈分类、管理台运营指标；真实 Chromium 9/9 零 JS error 零横溢（1280 与 375）。**主 Agent 复核 2 项 Required Fixes 已解决并重新部署**（2026-10-26）：①转化比率误导——不计算 new_users/guest_sessions 之比（生产实测 300.0%），API ratio=null + measurement=unlinked，console 卡改「转化率 —」；②today 窗口改上海自然日。新回归 3 例，TDD RED=4→GREEN，ops 测试 20 passed，全量 **2772 passed + 6 skipped**（1 例已知 flake 复跑通过）；Chromium 重跑 9/9，console-ops-1280/375 确认无伪转化率；备份 `/tmp/qre-public-beta-ops-review1-pre-20261026/` 后仅同步 ops_support.py + console.html 并重启 qre-saas（无 schema 变更）。生产热修 `feedback_id_seq` 缺 USAGE（提交反馈 500；该特性此前未部署过 ECS）。全量 2770 passed + 6 skipped；生产临时会话验证后彻底清理，9090 隧道与公网页面核验通过。**未 commit/push，待用户人工验收。** 详见 04/05/09/11。

### 11.4 扩容方案（测量驱动，先韧性后硬件）

- **先做**：保留轻/重槽与内存闸，按新实测调参；为人工任务保留响应能力；设置磁盘/结果保留策略、告警、备份和回滚包。
- **再考虑**：若持续队列过长且 CPU 有余量，优先调整并发；若内存持续成为瓶颈，再评估家里主机升 64GB。若长期容量不足，再增加第二 worker，但独立电源/网络/机器才算真正降低单点风险。
- **不先做**：不直接升级 ECS 算力、不买 GPU、不增加未经验证的第二套常驻 worker。ECS 仅在 API CPU/内存/带宽实测超阈时升级。

建议容量指标：每小时完成 full jobs、P50/P95 排队与执行时间、失败率/OOM 率、轻任务被重任务阻塞时间、结果目录日增量、备份恢复时间。扩容验收以这些指标改善为准，不以硬件型号为准。

### 11.5 灰度公测节奏与度量

先邀请 20–50 名用户，维持现有“游客/注册用户”两层，不急于收费。每日观察首次编译成功率、首次回测成功率、P95 出结果时间、重复提交率、移动占比、注册转化和反馈分类；P0 事故立即停止扩量并回滚。公测稳定后再逐步放宽配额。

### 11.6 后续顺序（第四入口最后）

1. P0 数字可信、安全、容量底线。
2. P1 首次成功路径、NL 成本与速度、结果分享/帮助、移动体验、运营指标。
3. 灰度反馈驱动的 UI/稳定性修正与按需扩容。
4. 付费分层、分时回测、ML 聚类等远景项另行立项。
5. **最后：第四入口外部 AI Agent API**（仅提供规则、校验、任务与结果；目标和优化循环由外部 Agent 负责），预估 12–15 人日，未启动。

### 11.7 未来整体上云与数据迁移（用户确认的重点方向）

**当前定界**：home PC 继续作为数据中心与主测 worker；ECS 只承担公网 Web/API 和用户小库。当前邀请朋友测试负载不大，不为早期流量做过度迁移。用户推广放量后，将行情库、因子库、回测引擎和 worker 整体上云，届时重点工作是**数据迁移以及 worker 与数据库之间的数据传输**，不是重写产品。

**现在应保留的云就绪边界**：

- 数据库连接、worker 地址、输出目录和对象存储均通过环境配置，不把 home 路径写死在业务代码中；保持 data store、worker client、result manifest 的接口边界。
- 回测产物保持自描述：run_id、策略/参数、数据快照、引擎与口径版本、artifact 清单和校验信息齐全，未来可从对象存储直接服务结果。
- 任务协议保持云端 authoritative，worker 可替换；避免 Web 直接依赖 home 文件系统或本地数据库。

**未来迁移路线（独立项目，先设计后执行）**：

1. 盘点表体量、日增量、TimescaleDB hypertable/compression/GRANT 和结果产物，确定目标云 region、数据库、计算与对象存储。
2. 建立云 schema/权限/网络，先快照全量迁移，再按 trade_date/watermark 增量追数；原始价、复权因子和因子口径必须逐项对账。
3. 记录表级行数、主键、最大交易日、抽样值和校验和；分钟线大表分块校验，不能只看“导入成功”。
4. 云 worker 小样本→全量性能验证，重点测跨 worker/DB 的查询量、延迟、带宽、内存与结果回传；禁止未经验证直接全量切换。
5. 双读/影子运行对比，随后灰度切流；home 保留只读回滚窗口，验收后再停写入和退役，不做不可逆切换。

**数据与传输原则**：尽量让 worker 与数据库同 region/同可用区，减少跨公网明细传输；云端只回传结果产物，大文件走对象存储，元数据入小库。迁移以 RPO/RTO、校验一致性和回滚能力验收，不以复制速度作为唯一目标。

**顺序**：当前 P0/P1 与灰度优先 → 云迁移方案与容量/成本评估 → 云上小样本与影子验证 → 灰度迁移 → 第四入口最后。

### 11.8 统一待办总表（防丢项，2026-10-25 恢复；**2026-10-29 全量重建**）

> TodoList 只允许增删完成项或调整优先级，**不得用当前阶段短清单覆盖全量 backlog**。
> 已完成且经核实的旧项不再重复列入；长期挂起项必须保留并标明。
> **本表是主线 todolist 的唯一权威**；`11_AGENT_STATE.md` 的待办清单已改为指向本表，
> 不再另存一份（此前两份清单漂移就是「todolist 怎么又变少了」的根因）。
> **A–E 只覆盖公测阶段主线**；2026-11-02 起，公测前的远期/挂起 backlog 统一登记在
> **F 节「扩展 backlog」**（32 项，来自 §7/§8/§11.4/§11.7 与专项文档），
> 防止再出现「调出来的 todolist 很短、挂起任务不见了」。

#### A. 2026-10-26 ~ 10-29 已完成并验收（不再列入待办）

| 项 | 证据 |
|---|---|
| TradingView 化 R1–R6 收官 | 记分卡 K线95/作图90/指标95/回放95；逆向侧签收无保留意见；`TV_FINAL_ASSESSMENT_BRIEF_2026-10-29.md` |
| 旧系 MACD 退场机制 + 产物归档 | 周扫 timer / 证据链持久化 / 保留期 15 天 / 归档后 `legacy_total 0`；`CR-2026-10-29_artifact_archive.md` |
| 夜间模式（先上线，后**整体暂停**） | `10f0073`；暂停是用户决定，恢复只改两处开关 |
| 全站字号 +2px / div 间距 / width 1920 | `8789a15`、`7945d13`；28 寸 + MacBook 双端验收 |
| header 与内容列对齐 / K 线加高 / FRM 七卡 | `b612fdf` |
| 小数据卡统一白底磨砂玻璃 | `f47ae05`、`61188e8`；`card-class.css`（AGENTS.md 必读） |
| 平均持股周期 + α/β/IR/Sharpe | `79c1812`；口径合同 `24_PERF_METRICS_CONTRACT.md` |
| 平均持股周期空值 bug | `e9c3252`（无数据时说明成因 + 锁死两条取值链路） |
| 因子前复权锚点按 K 线末日 + 1013 存量产物补救 | `e37c5cd` |
| 持仓期年化爆表（920832 / 920556） | `a1516f0`、`1ad14d6`；底层数据已实测正常，前端目视见 B-2 |
| 因子别名系统 + 中文名全覆盖 895/895 | ROUND3 R3-5 + QRE-FACTOR-ZH-COVERAGE |
| NL A1 校验+裁判 / A2 持久限频 / A3 编译缓存 | `b42fe18`、`288370d` |
| NL holding 参数默认 0 + DeepSeek 模型 ID 修正 | 已核实（`deepseek-v4.1-flash`） |
| 公测运营指标 + 反馈分类闭环（9090） | `8da207b` |
| 经典策略页 + 后台增删 + 日更 | `/saas/showcase`（74/66/58），console 可管理 |
| 可撤销只读分享 + 分享链接热修 | `08b4a27`、`13db2a2`、`e6f4f77` |
| 结果权限加固 + 游客会话隔离 | `0799890` |
| 回测等待/失败恢复 + 结果帮助 + 集中帮助 | `a84a9a3`、`9fd3b3d` |
| 分时 CSV 入库定时工作流 + 遗留数据清理 | QRE-DATA-CLEANUP-EXECUTION |
| 回测 OOM 修复（稳定性优先于速度） | 已部署 |
| **复权口径硬契约 QRE-FACTOR-BASIS-CONTRACT** | 2026-10-29；1013/1013 产物带 `qfq_anchor_v1`，审计脚本 + 拒发留痕 + 白名单；契约见 `23_KLINE_IMPLEMENTATION.md` §4a |
| 年化爆表修复确认（P0-2） | 真实浏览器实测 job 58/920832、66/920556 均显示「—」+ 原因，零科学计数法；全库 1013 产物极值扫描无真实爆表 |
| **删除被污染的全期任务 58/66/74/78** | 2026-10-29 用户裁定；DB 5 张表 40 行 + uploads/archive 6 个目录；备份 `backups/polluted-jobs-20261029/`；`CR-2026-10-29_polluted_jobs_purge.md` |
| **宇宙侧设闸排除北交所三板残留代码** | QRE-UNIVERSE-NEEQ-LEGACY；6 个宇宙解析点全接 + 穷举/反向静态锁（13 例测试，含敏感度验证）；`data/universe_rules.py` |
| **统计口径全局生效复核（P0-6）** | 2026-11-01；两个 worker 结果回传路径均注入 `result_contract`；batch 总收益=`Σfinal/Σinitial−1`；生产仅 job 82 带新合同，旧 6 结果未验证且 showcase 为空；相关 163 + 91 passed |
| **回测详情隐私隔离回归（P0-7）** | 2026-11-01；生产匿名抽查 job76 summary/symbols、job82 summary 均 401；`share_links=0`；access_hardening + gui_saas_pages 162 passed，result_contract/access/gui_saas 163 passed |
| **结果端点 IDOR 普查 + 路由合同（P0-8）** | 2026-11-01；清点 12 条 `job_id` GET 路由并冻结清单；结果 GET 全走 `_require_completed_result`，`/api/jobs/<id>` 自查归属；新增 `tests/test_saas_job_endpoint_audit.py`，access_hardening 69 passed |
| 本地冗余库清理（`qre_saas`/`dbg` 前缀等） | 已执行 |

#### B. 当前可推进（主线，按优先级）

> **2026-11-03 新增最高优先项（压测实测，数据丢失级）**：
> **P0-9 全量回测结果回传缺陷**——`MAX_FORM_PARTS=1000` 导致 >1000 个 part 的回传 413、
> 产物一个都不落盘；且 `uploading` 无终态，reaper 会把已算出结果的 job 重排重算。
> 详见 `change_requests/CR-2026-11-03_result_upload_413_and_uploading_terminal.md`。
> 修复前，全市场回测的回传成功率没有保证。

**P0（公测底线）**
1. **经典策略页重新填充**：showcase 现已清空（原 58/66/74 已删）。
   宇宙闸已落地；2026-11-01 已完成第一阶段——`strategies/classic/` 三个可复现策略
   + 合同测试 + 5 只股票近两年小样本验证，并解耦 `showcase_roller.py` 的硬编码
   JOB_RUN_MAP（改由 ECS 下发 `summary.run_id` 定位本地基线 run）。
   **2026-11-03 冒烟已授权并启动 S0**：对当前 118 个 catalog 策略（历史 111 + 新增 7）整理说明、分层随机测试公网三入口，
   再以固定随机 100 股 × 两年 × 统一 batch 参数串行冒烟，核查统计路径与缺因子。
   计划/门禁：`34_CLASSIC_CATALOG_PUBLIC_SMOKE_2026-11-03.md`。
   **2026-11-11 已全部完成**：CF-001～118 全期全量回测 **118/118 完成**，showcase 119 条公网只读；两个零交易（CF-018/CF-074）已修复并重跑（job356/357）。验收报告 `42_CF_FULLSCALE_ACCEPTANCE_2026-11-11.md`，索引 `classic_catalog/CF_RESULT_INDEX.json`。
   **2026-11-03 用户已授权后续自动全量**：冒烟收官后按 `CF-001~118` 串行执行，一次一个；
   失败自动派子代理补因子/修 bug，修后小样本再恢复。合同见 `36_CLASSIC_FULLSCALE_AUTO_RUNBOOK_2026-11-03.md`。

**P1（公测体验）**
- **P1-13（本周新增）回测输入参数完整展示与一键复现**：结果页集中展示最终实际执行的完整参数；
  提供标准化 `run_config`（最终 YAML、规范化 params、实际股票池、数据截止与引擎/因子版本）及格式化读取；
  “按原策略重新回测”升级为恢复原任务全部输入。现状：`jobs.params` 与策略原文/YAML 已持久化，
  **2026-11-11 已完成**：新端点 `/api/saas/jobs/<id>/params`（完整 params + 策略 YAML/NL/入口 + 幂等键），结果页「回测参数」折叠卡（参数全表 + YAML 全文 + 复制 JSON/YAML + 用同样参数重跑，新幂等键 `-rerun-<ts>`）。测试 194 passed；已部署 ECS。
   **2026-12-22 补充**：结果列表超额排序已改真实派生列+用户复合索引，生产1436行回填/17 NULL/差异0，同参数顺序一致，查询1018.610ms→4.264ms；旧`excess_return` JSONB排序性能遗留销项。
2. Web 文案精简化收尾：灰色小字清零（统一 `tip-trigger` + `data-tip`）；
   同步 `12_UI_STYLE_GUIDE.md` 字号基线（实际 H1 32 / 正文 19 / 表格 16，
   `line-height` 1.65 **冻结不许改**）。
   **2026-11-01 完成**：字号基线同步；静态/动态/其他页面灰字备注分四段清理（symbols/new/job/strategy/feedback/factor_request/help/login），`.chart-empty` 空态改墨色；剩余 `.muted` 仅用于加载/空态状态文字与次要数据标签，不再作为解释性备注。新增 `tests/test_saas_copy_declutter.py` 锁定。
3. FRM 波动率：`threshold` 绝对轴真实浏览器验证（需新跑一次回测，
   让产物带 `thresholds_annual`）；核查低/中/高分档是否真在分组（曾连续三次均匀）。
   **2026-11-01 完成**：分组核查完成；修复全零波动率误判 high；用确定性样本生成带 `thresholds_annual` 的风险视图，并通过真实浏览器绝对轴断言（阈值/分段/刻度/mark）。
4. 《我不是股神》重启：**前置的复权硬契约已落地**（P0-1），
   重启时必须改用 `factor_basis` 契约或显式声明独立口径（现有一套平行实现
   `game/data.py::qfq_anchor`，不允许第三套），并复用 `factor-layout.js` 呈现层。
5. 上云与数据迁移方案（§11.7）：测量驱动、先韧性后硬件；worker 与 DB 同 region。
   **2026-11-02 进展**：完全准备已完成（不实际迁移）——`28_CLOUD_MIGRATION_RUNBOOK_2026-11-02.md` + `deploy/cloud/` 备份/迁移/对账/产物同步/云端 worker 模板；本地大库基线已实测（519GB，分钟线 36.5 亿行）；**2026-11-11 正式扩容方案已定型（暂不执行）**：用户端 2C4G + 计算 8C16G + RDS 4C16G/1TB + OSS，同 VPC 内网互联，见 `32_CLOUD_FULLSTACK_PREP` §0。
6. 分钟线：用户明确「不做分钟线任务」；仅在有新 CSV 时走既有定时入库工作流。

**2026-11-16 六项非支付功能包（用户要求全部完成后统一验收）**
- G-1～G-6 已于2026-11-16全部实现并部署，统一验收通过：经典搜索/筛选/4项对比、NL质量页、日更状态、板块样本过滤、JSON/CSV导出与分享、会员上线通知。
- 206项整包回归通过/14 skipped；公网真实交互与375px无横溢、零pageerror。证据 `.tmp/nonpay-browser.json`，未跑全量回测。

**P2（随后立项）**
7. 参数网格唤醒（用户裁决 A 休眠中）：需先定义 TOP-N 与截断序叠加语义。
   **2026-11-01 进展**：CR 已立；产物侧首版已实现（TOP-N=20、超预算先砍变体、manifest 计数）；小样本实测 ratio 1.73（约 +71.7KB/股），真实浏览器参数切换 12→3 列通过；待全量预算批准。
8. 波动率时序曲线：需后端透出 ewma/garch 序列（现只透 5 个字段）。
   **2026-11-02 进展**：后端可选序列 + 前端曲线均已实现；**用户已批准默认开启**，`generate_risk_report` 默认输出 500 点抽稀序列；实测 report 9,244→19,405 bytes（ratio 2.10）。
9. 回测产物 → 短视频重点提取：**2026-12-08工具已实现**，`scripts/video_package.py`支持Job/Run定位、精选数据与FILES.csv；Job400真实包已生成，待视频产出后评估。

**P0-9（2026-11-03 压测实测新增，建议最优先）**：结果回传 413 + `uploading` 无终态 →
CR-2026-11-03；关联项：20 MiB 静默截断无标记（§8.5）、`/tmp/qre-worker-job*` 不清理（§8.7）、
batch 全量 `progress` 不更新（§8.11）、逐 job 分布在单跑下退化（§8.12，需多 job 并发另测）。
**2026-11-03 状态**：A+C 与 Builder 修复均已发布；剩余分片上传/截断标记/tmp 清理/progress/reaper
**2026-11-11 已全部入库**（commit `fcce047`）：分片上传/回传落终态/截断/tmp 清理/progress，并新增 429/502/503/504 有限重试（CF-083 曾因 429 白丢 135714 笔）。

**P0-10（2026-11-03 压测实测新增，容量假设被推翻）**：全市场全期单跑内存峰值**不是恒定的 6GB**——
item3（MACD，50.4 万笔）worker RSS 峰值 **13.97 GB**，MemAvailable 最低 6.28 GB；
峰值出现在**绘图/报告/序列化**阶段而非计算阶段。§10「安全并发上限 4（6G × N ≤ 25.6G）」
与 R2 内存闸门（heavy 6500MB）在此策略形态下**不成立**，需按交易笔数/聚合规模重新建模，
否则并发 2 个 item3 级任务就会 OOM。证据：`27_STRESS_TEST_2026-11-02.md` §0/§7.5。
**2026-11-11 已入库并实测**：`capacity.py`（实测包络 + BudgetLedger 在途记账 + RSS 早停），heavy 准入值支持 `QRE_WORKER_HEAVY_ADMISSION_GB` 覆盖；CF 双路并行实测约 2.1×，cgroup 峰值 16.09 GiB / 上限 18 GiB。

#### C. 挂起（保留，不删除）
10. 分时因子计算 + 引擎分时适配：**2026-12-24 用户最终拍板**：分钟回测目前仅为下一阶段意图，公网**不真实上线分钟回测**；当前只做网站 UI/结构分离与独立建设页 `/saas/minute`（建设中），后续前置条件为分钟数据源治理追平与撮合鲁棒性验收（服务端与 Worker 已硬关闭分钟执行并有测试锁）。
11. 会员分层 / 付费权益 / 微信信号推送（用户 2026-10-27 明确暂缓）。
12. 深度性能与压力测试、硬件扩容（用户明确现阶段不做）。
13. 移动端 / App / 可访问性深化。
14. worker `price_basis=qfq` 保真问题评估立项（等用户决策）。

#### D. 时间表项（到点必须做）
15. **`familyOf` 旧系 MACD 分支退场**：条件① 需连续 4 次 `--record` 周扫计数为 0，
    预计 **2026-11-02 / 11-09 / 11-16 / 11-23** 四次；**11-23 之后**才可删。
    删前必须处理后置风险（否则 58/66 详情页退回「三指标各自独立副图」）：
    **2026-10-29 更新：后置风险已消失**——归档产物随 job 58/66 删除一并消失，
    不再有依赖旧名渲染的在线产物，11-23 后可直接删该分支（无需再选映射/改写/重跑）。

#### E. 最后
16. 第四入口外部 AI Agent API。**2026-11-02 M0 设计定稿（待用户批准，未写码/未部署/未上线）**：
    定位修订为「个人量化研究员 agent」——外部 agent 负责对话定边界、列工作清单、解释结论；
    QRE 只提供执行、记账、聚合。用户三条硬边界：①不自建/不调任何模型（智能全在外部 agent）；
    ②可调用库内全部数据但只做回测相关动作；③不做投资建议，只做数据结果聚合。
    设计文档 `docs/superpowers/specs/2026-11-02-external-agent-api-design.md`（V1：`api_tokens` +
    `capabilities` 成本信封 + `research_runs` 会话容器 + `validate` + `sweeps` 串行展开与聚合 +
    配额/限流/夜间窗口/产物 TTL + 9090 审计页；约 20–25 人日，M1–M6 六切片）。
    CR：`change_requests/CR-2026-11-02_external_agent_api.md`（含 6 项待批准决策）。
    原 brainstorm `2026-10-25-external-agent-api-brainstorm.md` 已标记被本文档取代。
    **启动前必须**：11-02 压测结果校准成本信封；产物 TTL 与 compact 与 sweep 同时上线；
    nightly_only 默认开启；强制 screen→confirm 两阶段。

#### F. 扩展 backlog（2026-11-02 汇总；公测前的远期清单，**未并入上面 A–E，全部保留不删**）

> 来源：本文件 §7 挂起/远期清单、§8 N1–N4、§11.4 扩容 / §11.7 上云，以及专项文档
> `19_MONETIZATION_MATRIX.md`、`20_DATA_DICTIONARY_DAILY_MINUTE.md`、
> `21_FACTOR_LIBRARY_PLAN.md`、`22_TRADING_GAME.md`、`11_AGENT_STATE.md`、`16_ECS_DEPLOYMENT.md`。
> 这些条目此前只存在于上述分散位置，是「todolist 怎么又变少了」的直接原因；自本节起统一在此登记。
> 状态变更只改本节，不新建第二份清单。

**F.1 研究与因子（来源 21_FACTOR_LIBRARY_PLAN、§7）**
1. 聚类动量因子研究：8080 已有 demo 页；**公网只读看板（与大盘风险合并于 `/saas/market-boards`）2026-12-23 实现并走本机快照推送上公网**（CR-2026-12-23）；**策略化本身仍未启动**。
2. Alpha191 因子策略层应用：191个已全量入库，模板已落地；四批筛选均无全量依据。第四批固定100股并做训练/次年验证，014训练+31.50%→次年−16.79%、020训练+22.23%→次年−15.76%，跨期失效；后续必须保留时间外门禁，不直接全量。
3. cluster-ashare 聚类消费场景扩展：`company_tags` 三层已建；job374冻结簇验证已延长至2026-12-21，330股仍仅3笔闭合交易/3只有交易，证据不足、不进入策略化；后续仍须覆盖足够闭合交易，不以未平仓浮盈替代结论。
4. 因子通道B：`alpha_125/250/500/1000d_000300`、`alpha_528/792/1320d_000001` 七个回归 alpha
   + `small_cap_reversal_21d`（截面）——**已于2026-10-19入库并接日更，不是待做**；2026-12-09独立公式复核通过，2026-12-10通用canonical固定池时间外驱动已支持并用5股验证，不重复回填、不自动全量。
5. `dividend_yield_3y_avg`：**已完成（2026-12-22销项）**。因子本就在Value 11中，旧“未复现/等dividend回填”描述过时。真实源表停10-23已补齐至max_ann12-22（254303行、主键重复0）；dividend已改按ann_date日增量并接quant_ts每日任务，官方value_size重算11-02～12-21完成，最新非空5575、总非空15109514，独立公式12样本最大差6.94e-18。quant_ts代码未commit。
6. 缺因子申请闭环：**2026-12-09 raw纠偏后全部验收**——`stoch_j_9_3_3` raw全量5869/5869成功，最新日5575个非空J与3K−2D不一致=0；factor_admin子进程强制raw，真实队列13/13 fulfilled、0 active。

**F.2 引擎与工程（来源 §7、§8 N1–N4、§11.4）**
7. 回测执行器拆独立服务：R6 证明必要性（GUI OOM 杀回测），ECS Phase 0 前置项——**挂起**。
8. 回测 `output_dir` 隔离：**2026-11-15 已完成**——GUI 每次 run 使用 `<父目录>/<run_id>`，111 项相关测试通过；历史 run 不迁移。
9. 策略 NL 生成增强：DeepSeek 编译可用（有因子名纠错层），`macds` 类缺列仍需人工修正。
10. N3 引擎压力/容量测试：被 2026-10-25 用户拍板**暂停**（本轮 3 点压测为唯一例外授权）。
11. N2 SEO 深化：基础已上线；**2026-12-08公开结果Dataset JSON-LD已实现并部署**，真实区间与下载链接完整，私有页不输出；搜索平台提交复核持续。
12. N4 安全防护深化：**2026-11-15 已完成本轮复核**——244 项安全/权限/页面测试通过；IDOR 路由合同与分享测试基础设施已更新。
13. N1 会员权限参数化框架：管理台可配游客/注册/付费会员的回测范围、次数、标的范围；
    角色→权限映射表先建，付费等级占位——**待排**（会员分层本体见 C 表第 11 项挂起）。
14. §11.4 扩容 / §11.7 整体上云：长期方案保留；**P1-12 已完成完全准备**（见 §11.8 B-5）。
15. 分时级别数据源调研：历史记录为“仅新 CSV 走定时入库”；**2026-12-24 起用户决定推进分钟回测**，现阶段回测执行侧**不启用分钟读取**，仅保留既有 CSV 定时入库与建设页规划。

**F.3 数据与运维遗留（来源 11_AGENT_STATE / 16_ECS_DEPLOYMENT / 20_DATA_DICTIONARY）**
16. `public.stock_daily_qfq_legacy` 已不存在：**待用户决定**接受无 qfq 回滚，或从 tushare 重拉应急档（另起新名）。
17. 分钟线压缩：**2026-12-08已完成**。新分钟数据入库后单chunk验证，再批量压缩220 chunks，T-7未压缩=0；磁盘可用187G→393G，回收约206G，查询正常。日志`quant_ts/logs/minute_compress.log`。
18. 分钟线落后日线（定时器空转）：**待确认数据源侧**。
19. `akshare_data` 5.8GB 无消费者：**待用户确认删除**。
20. 本地无 `tushare_data` 逻辑备份 / 定期 dump 策略：**2026-11-11 用户裁定挂起**——本地单盘备份意义有限，**等全线上云、有多个地点的数据盘可存储后再做**。脚本与 systemd timer 已备（`deploy/cloud/backup-market-db-weekly.sh` + `qre-market-backup.timer`），届时 `systemctl enable --now qre-market-backup.timer` 即可启用。首次试跑的半成品已删除。
21. `ema_250` 口径核查与并存：**2026-12-09`ema_250_hfq_v2`已入库并部署**。新列15,027,477行/5869只，shadow逐值mismatch=0；canonical、日更、NL/SaaS目录和显式游戏灰度完成，真实DB灰度1282点误报0。旧列和公网游戏默认保留复现，未UPDATE/换名。证据`.tmp/ema250-hfq-v2-import-audit-20261209.json`与`.tmp/ema250-hfq-v2-game-smoke.json`。
22. NL 编译缓存自动清理：**2026-11-15 已完成并部署**——cache 90 天未命中清理、rate 7 天未更新清理，每进程每日一次；管理台展示同源 TTL 与真实计数。后处理变化仍须手动 bump `NL_COMPILER_CACHE_VERSION`。
23. 游客→注册转化无跨会话关联（口径 `unlinked`，未扩展追踪 schema）；NL 裁判无置信度输出、不做阈值校准结论。
24. `stock_daily` 北交所异常低价：**已完成**。2026-11-11实测79行异常已归0；2026-12-08以相同条件`ts_code LIKE '920%.BJ' AND low < 0.2*close`复核仍为0，无需再改库。

**F.4 《我不是股神》（来源 22_TRADING_GAME；2026-11-11 用户裁定：从 WSL 分离到 Windows 下开发，交接文档 `43_GAME_WINDOWS_DEV_2026-11-11.md`）**
25. 持久化与公网中继、独立化（后续单独立项）。
26. 分时/月线、财报、杠杆、扰动、排行榜、Steam（远期，不做）。

**F.5 变现与产品（来源 19_MONETIZATION_MATRIX、§11）**
27. 会员分层 / 付费权益 / 微信信号推送（与 C-11 同一项，挂起）。
28. 「跟踪此策略净值」opt-in 付费候选：复用滚动器架构按配额开放。**2026-12-22补充方案**：`58_STRATEGY_NAV_TRACKING_PRICING_2026-12-22.md`区分现有信号提醒与增量净值跟踪，给出推荐的槽位制计费（免费1/初级2/高级6/钻石20，扩展槽9.9元/月，每槽每周期换绑上限4次）及备选按日RC方案；**2026-12-22已实施方案A并部署提交`61c94c0`**：槽位0/1/2/6/20、自然月换绑上限4次、不扣回测次数/SU、9.9扩展槽未上架；M0只读RC同步上线（模拟未扣费），价格未动。与回测RC扣费分开。
29. SaaS 多用户层：saas app 代码保留（鉴权/队列/工作流），模板被否后按 lab 观感重做——挂起。
30. 夜间模式恢复：功能已在，只改两处开关即可重新启用。
31. worker `price_basis=qfq` 保真问题评估立项（与 C-14 同一项，等用户决策）。
32. 回测产物 → 短视频重点提取（与 B-9 同一项，等视频产出后评估）。
33. 付费 Remote MCP：路线见 `47_PAID_MCP_ROADMAP_2026-11-16.md`。M0 已提交 `a8fedfb`；M1 公网服务与 M2 异步 screen 已部署，首次真实 MCP 回测 job360 完成，待验收提交；M3 计费、M4 规模化未启动，不自动解除上云/付费会员挂起项。
34. MCP 平台上架：**2026-11-16 用户批准列入**——千问真实接入→百度书面商务核查→魔搭免费试用候选→阿里云企业商业化→腾讯暂缓；见 `48_MCP_COMMERCIALIZATION_2026-11-16.md`。
35. 分层会员付费链路：用户改定会员制，取代 Token Plan；初版档位见51。**全量/大规模与中小任务已改分池**，SU 只作内部资源测算；2000随机上限/80%覆盖/NL参数闸与9090展示已部署。影子计量只记录不收费；后续订单/Native/幂等权益/到期退款对账见49/50。
36. 个人主体收费合规：公司主体办理期间只做准备；备案/经营许可、收单类目、税务发票、退款续费和金融边界核实前不开真实支付。
37. 会员到期与降级：**2026-11-16 已实现部署**——新付费档到期回落登录，历史结果保留，到期时刻/新任务/续费测试通过。
38. 退款与撤销权益：**模拟全额退款已实现**——降级、权益撤销、重复幂等；部分退款和真实渠道仍待做。
39. 订单异常恢复：**已具备**——超时过期、关闭、掉单查单、支付成功履约重试、重复回调/查单、续费顺延和升级降级；真实商户渠道验收挂起。
40. 权益审计与9090运营：**已具备本轮基础能力**——订单/会员历史、天数增减、履约异常与9090计数；每日渠道账单和真实到期/退款未降级演练待商户资料。
41. 支付渠道可靠性：证书轮换/序列号、回调防重放、超时重试、渠道账单和每日对账；无商户时先模拟。
42. 购买界面与灰度：协议、二维码、轮询/成功页、退款记录；主体商户就绪后小额真实支付。**2026-12-16代码与模拟闭环已部署，支付默认关闭且白名单生效；真实资金验收仍挂起。**
43. 付费异常补偿：真实退款申请/查询、同号重试、续费退款保护与失败/取消/过期单次权益恢复已于2026-12-16实现；真实渠道通知/账单仍按54号验收。

---

**已核实完成，不再误列旧待办**：买卖价格选项、NL holding 默认 0、全站说明与参数提示、
因子三级弹窗、因子中文注册表、Tushare P0–P8、ECS 上线与基础 SEO、信号板块选择、
price_basis 核查（P0-1A）、结果合同与旧结果隔离（P0-1B）、**以及 A 表全部**。

### 11.9 并行项目：《我不是股神》（2026-10-26 启动）

唯一长期设计与实施文档为 `docs/agent/22_TRADING_GAME.md`。V1 复用现有 UI/指标/费用/结果组件，不做专门美术、分时、财报、杠杆、扰动、排行榜或 Steam。公网中继和独立化后续单独立项。

**WSL Demo 与本轮修复（2026-10-27，待用户试玩，未 ECS/未 commit/push）**：交易状态机、随机窗口、匿名揭盲、前复权、限价成交、T+1/整数手/费用已具备。DeepSeek 在当前 `game/` 基线修复 OHLC 与因子的复权口径错位，价格型因子按 `value / qfq_anchor` 对齐，非价格因子不换算；页面重做为主 K 线/成交量/MACD/RSI 一体化终端，右侧集中操作。主 Agent 复核游戏专项 28 passed、8092 HTTP 200 并查看桌面/移动截图。入口 `http://127.0.0.1:8092/game`。上游 `ema_250` 尚有 2026-10-12…2026-10-26 共 11 点独立重算异常（max_abs=0.287911），另立数据修复项，不全库重算、不部署 ECS。


### P1-13 完整 run_config 完成补充（2026-11-14）

- 新增 `gui/saas/run_config.py`：统一输出原始输入、规范化 params、实际执行 codes/excluded_codes、run_id/symbol_count、data_until、engine/factor_basis/result_contract 版本。
- `/api/saas/jobs/<id>/params` 返回 run_config；结果页新增下载按钮；同参数重跑同时保留 nl_text 与 wizard_state。
- 生产 job 358 实测 actual_codes=100、excluded=[]、版本完整；8 项定向 + 228 项 SaaS/模板回归通过，已部署。
