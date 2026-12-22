# CR-2026-12-22：提交前 RC 预估卡（A1）与净值跟踪 A2 收尾

- 用户指令：2026-12-22「请你做A1 与A2」。价格、月费、回测次数/SU、支付开关继续不动；预估与跟踪均不做扣费。
- **A1 提交前预计资源消耗**：
  - `rc_pricing.estimate_rc_quote(params)` 纯服务端计算：标的数取 `codes` 长度或 `random_n`，缺省/全市场按 5201 参考只数并显式标注估算；区间天数取 `start/end`（缺失按 6507 天并标注）。规模因子 `w=(N/5201)*(D/6507)`（裁剪到 [0.0005,20]）。T 锚定新引擎全量实测 825.92s，TR 锚定历史中位 113,672 笔，IO=40w GB，M=`max(1,min(16,2+4.38*w**0.25))`（w=1 精确等于实测 6.38GB，不用 OOM 准入上限）。
  - 返回中位预估 `rc` 与宽区间 `[rc_low,rc_high]`（T 0.6–1.8 倍、TR 0.5–3.0 倍、M 0.75–1.6 倍覆盖换手差异），以及未截断的 `sfu_ratio=s/S_ref`（折合历史中位全量基准倍数，用户友好口径）。全部标 `billing='simulation_not_charged'`、`state='quoted'`。
  - 无状态端点 `POST /api/saas/estimate-rc`（不写库、不收客户端 RC 值），`new.html` 运行卡展示并在参数变更防抖刷新；`job.html` 冒烟「全量前确认」卡按 `smoke_reviews.full_params`（真实将执行的全量参数，非冒烟小样本）展示预估，`api_get_job` 的本人 `smoke_review` 附带 `full_params`。
- **A2 收尾**：
  1. 超槽自动暂停：`strategy_nav_trackings` 增可空列 `pause_reason`（幂等 ALTER，生产先备份再增量 ALTER）。`enforce_slot_limit` 按 `created_at DESC,id DESC` 保留最新开启的前 `limit` 条 active（admin 不限），超出者置 `paused`、`pause_reason='tier_slot_limit'`，并取消这些跟踪仍为 `queued` 的 nav 任务（running 结果由既有版本/状态校验自动忽略）；历史日线与冻结字段全保留。触发点：跟踪列表查询、创建/恢复前、`refresh-all` 入队前按属主逐个执行（防止不打开页面的降级会员仍每日消耗算力）。手动暂停写 `pause_reason='user'`，恢复清空。
  2. 策略库标识：`/api/saas/strategies` 每项新增 `nav_tracking`（`{id,status}` 或 None），`_records_scripts.html` 在策略名称下既有状态行加「净值跟踪中/已暂停」链接（指向 `/saas/nav-tracking?focus=...`），不新增灰色小字解释段落。
- 验证：TDD 新增测试 → 定向回归（api/pages/console/membership/worker）→ 模板 JS 守卫 → 全量 pytest → 生产备份+增量 DDL+ECS 部署+本机核验 → 更新长期文档；用户未授权 commit/push 前不提交。
