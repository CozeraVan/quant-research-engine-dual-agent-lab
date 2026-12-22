# 回测记录超额收益排序索引设计

日期：2026-12-22

## 目标与边界

将 `/api/results?sort=excess_return` 的排序键从 JSONB 即时提取改为真实数值列，消除大字段 detoast 与重复转换。保持 SQL 分页、接口字段、权限、收益口径以及 NULL 排序语义完全不变；不修改历史收益值，不改 UI，不跑回测。

## 方案比较

1. **可空真实列 + 回传写入 + 一次性回填（采用）**：`results.excess_return DOUBLE PRECISION` 与 chart metrics 同源，列表排序使用该列。优点是读取直白、可审计、后续可扩展其他排序字段；代价是增加一列和一次受控迁移。
2. **STORED 生成列**：数据库自动保证同源，但 `ADD COLUMN ... STORED` 会重写包含大 JSONB 的结果表并持锁，生产变更窗口和回滚成本更高，本阶段不采用。
3. **JSONB 表达式索引**：改动最小，但索引仍绑定大 JSONB 表达式，语义和后续维护不如真实列清晰，本阶段不采用。

## 数据与写入设计

- `cloud_schema.sql` 新增可空 `results.excess_return DOUBLE PRECISION`，并创建 `(user_id, excess_return DESC NULLS FIRST, job_id DESC)` 复合索引。
- `api_result_meta` 与旧单包 `api_report_result_legacy` 在插入或冲突更新结果时，均从同一份 `chart_data.metrics.excess_return` 提取数值；空字符串、缺失、非有限数值和不可转换值写 NULL，不改变原 chart_data。
- `/api/results` 的 `ORDER BY` 改用 `r.excess_return`，继续保留 `DESC NULLS FIRST`、`ASC NULLS LAST` 以及 `j.created_at DESC, j.id DESC` 稳定次序。
- 响应仍读取既有 `chart_data.metrics`，不改变 API 合同。

## 生产迁移与回滚

1. 部署代码前先备份 schema 定义及派生值审计结果，记录待回填行数与 NULL 行数。
2. 先加可空列；仅对派生列为 NULL 且 chart metrics 存在有效数值的行做同源回填，逐行对账总数与抽样值，不修改 summary/chart_data。
3. 建索引后部署应用并重启 `qre-saas`；worker 与行情/因子数据不动。
4. 验证列表排序、分页、匿名 401、公网健康和 SQL 执行计划/耗时。
5. 回滚应用文件即可恢复旧读取逻辑；新增可空列与索引对旧代码兼容，无需紧急删列。

## 测试与验收

- 先新增失败测试：列表 SQL 不再以 JSONB 表达式排序，结果回传后真实列与 chart metrics 一致，非法/缺失值为 NULL。
- 复跑结果列表、上传、权限与 SaaS 回归；验证升降序、跨页不重叠和 NULL 次序。
- 生产以同一用户、同一排序和分页参数对比迁移前后结果，记录耗时与执行计划，不输出用户隐私。
