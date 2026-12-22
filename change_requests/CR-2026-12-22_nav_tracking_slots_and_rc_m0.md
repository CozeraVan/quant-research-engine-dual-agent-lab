# CR-2026-12-22 净值跟踪槽位（方案A）与RC只读监测展示

状态：用户已批准方案A，进入实现；未经人工验收不commit/push。

## 边界

- **现有会员价格、月费、回测扣次/分池、支付开关完全不改**；净值跟踪自动日更不消耗RC、不进入`/api/results`回测历史。扩展槽9.9元仅作后续价格说明预留，本轮不上架商品、不接订单。
- 槽位上限纳入`membership`统一policy：`max_nav_trackings`默认游客0、登录1、初级2、高级6、钻石20（旧paid默认6）；admin不限。9090权限页同源展示与编辑（R-ADMIN-001）。
- 每个策略绑定不可变快照（YAML、base params、base run、yaml SHA、binding_version）；策略后续编辑不影响既有跟踪。暂停后恢复不耗换绑；换绑不同策略计一次，单跟踪每自然月最多4次（账本字段记录自然月窗口，因自动日更按自然日调度）。
- 首版只支持batch、无trailing_stop的已完成基线任务；因子字段/表数不得超过当前有效tier上限；基线run产物不在Worker本地时明确报错，不静默全量重算。

## 1. 增量滚动内核与状态一致性

- 扩展`scripts/showcase_roller.py`的`RolledDay`内部状态字段与成交events，新增从持久`FreezeState`推进的函数；从上一state_date bar重建末日信号调度，只聚合其后日期，保证分块推进与一次性连续推进逐值一致。
- Worker状态文件位于Worker可写的持久目录（默认`/home/van/qre-outputs/nav_tracking_states/`），文件名绑定tracking_id+binding_version。**候选状态在meta成功回传后才由daemon原子替换正式状态**，防云端失败但本地游标前进漏行。SaaS按`(tracking_id,binding_version,trade_date)`幂等upsert兜底。
- 新建轻任务`kind='nav_tracking'`、`weight_class='light'`、priority=-5、quota_pool='nav_track'，专用server enqueue路径创建（用户公开`/api/jobs`仍不允许直接指定该kind）；分类器与`worker.capacity.job_tier`镜像同步为light。不进入`/api/results`，不调用现有full扣次与SU记录。

## 2. SaaS表、接口与自动触发

- `strategy_nav_trackings`保存绑定快照、版本、基线日期/权益、最后成功交易日/权益、状态、rebind窗口与计数；`strategy_nav_tracking_daily`保存日净值、收益、超额（vs上证）、现金/市值、持仓数、买卖数及成交事件JSON（每日最多100条）。
- 用户接口：
  - `GET /api/saas/nav-trackings`（含槽位used/limit/rebind用量）
  - `POST /api/saas/nav-trackings` `{strategy_id, base_job_id}`（base_job可选默认最近completed同策略batch full；幂等返回已active）
  - `GET /api/saas/nav-trackings/<id>`（归属本人，含当前binding日线与最近事件）
  - `POST /api/saas/nav-trackings/<id>/pause|resume|refresh|rebind`
  - `POST /api/saas/internal/nav-trackings/refresh-all`（worker token，供panel成功后的脚本调用）
- 回传接口`api_result_meta`对`kind=='nav_tracking'`走专用事务：校验job归属、tracking归属与binding_version，防旧版本回写；upsert日线并更新tracking游标与job completed，不写`results`表。
- `scripts/refresh_nav_trackings.py`通过worker token调内部接口，新增systemd drop-in在`panel-factors-daily.service`成功后执行；漏跑补算按交易日顺序推进。

## 3. 用户界面与会员价格表

- 新页面`/saas/nav-tracking`：显示槽位用量与价格档对照（不含新收费商品）、我的跟踪卡（基线日、数据截至、最新净值/累计收益/超额/回撤、当日买卖数）、净值SVG曲线、成交事件表；支持暂停、恢复、立即补算、换绑（弹层选本人策略与基线job），375px不横溢，不用灰色小字（说明全走tip-trigger）。
- `strategy.html`新增“净值跟踪”独立卡（与“信号监控”分开），基线job下拉只列completed的batch full并提示不支持范围，开启后链到`/saas/nav-tracking?focus=<id>`；`/job`结果页“结果操作”增加“开启净值跟踪”直达按钮（用当前base job，后端校验归属）。
- 个人中心“我的策略库”标题旁加“净值跟踪 →”；`membership.html`套餐对比增加“净值跟踪槽位”行（各档读同源policy）与信号提醒区分，会员价格/价格展示值不变。

## 4. M0 RC只读采集与展示（不扣费）

- 新增纯函数`gui/saas/rc_pricing.py`：`S=T*max(1,M/6)+5*IO+0.001*TR`，分母8205.775、按100取整、最低5000；只用于M0模拟展示。
- Worker父进程`ResourceTracker`在`execute_job_subprocess`采样进程树累计`read_bytes/rchar`、RSS峰值（含VmHWM），原子写`work_base/resource_live.json`；结束时把`resource_usage`附加到正常payload或异常对象。计时为子进程计算时间，不含上传。
- 心跳附带`resource_usage`；`client.report_result`与`fail`显式转发。服务端`job_resource_metrics`按job_id幂等存原始指标、live/final状态和模拟RC；Worker只传原始指标，RC由服务端重算。`jobs`或独立表挂接`GET /api/jobs/<id>`响应`resource_usage`（仅本人/管理员，公开/分享不返回）。
- 运行页与完成页复用现有轮询展示：`实时暂估`/`最终实测（模拟未扣费）`卡片和四分量；接口失败不影响任务结果与心跳。
