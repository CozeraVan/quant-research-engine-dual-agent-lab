# CR-2026-12-16 股票序回测副本生产化

## 基线

- 性能提交 `3835052`；原正常回退 `ec1ce47`。全市场 5201 股 vectorized 815.115s，当前双引擎逐值对账通过。
- 现有 `perf_lab` UNLOGGED 表只用于实验，不能直接承接生产。

## 方案

1. 新增显式 `QRE_FACTOR_TABLE_SCHEMA`；缺省 `factors`，所有现有调用、YAML、目录和权限不变。只有显式设置才将策略因子表名映射到指定 schema。
2. 行情继续复用 `QRE_MARKET_DAILY_TABLE`。读取副本前必须有同日行情、因子水位；不同步则拒绝启用，不能静默读取旧副本。
3. 生产副本使用 LOGGED 普通表，主键 `(ts_code,trade_date)`；首版字段覆盖现有十张 dispatcher 因子表及回测所需行情字段，panel 因子可后续纳入。
4. 日更在原因子提交完成后执行增量同步：按交易日 `INSERT ... ON CONFLICT`；除权股票沿用源表全历史重写结果。同步记录源/目标行数、最新日和校验状态。
5. 提供 dry-run、指定股票/日期小样本、全量回填分离命令；未通过逐值审计不设置生产开关。
6. 回退只需移除 `QRE_FACTOR_TABLE_SCHEMA` 并恢复原 `QRE_MARKET_DAILY_TABLE=public.stock_daily`，不重建或换名源表。

## 验收

- 缺省 SQL 与现有完全一致；非法 schema fail-closed。
- 副本缺最新交易日时启动校验失败。
- 小样本行情和全部请求因子逐值一致；sync 重跑幂等。
- 先部署代码但不开启开关，待完整副本和水位验收后再灰度。

## 执行进度（2026-12-17）

- 新增 `build_symbol_store.py`：显式确认后逐表创建全历史 LOGGED 普通表，已有目标表拒绝覆盖，源/目标行数必须一致。
- 全历史 `backtest_store` 构建任务 `bash-8ndwno5r` 正在运行；行情15,057,037行已完成，其余因子表进行中。
- 新增 `sync_symbol_store_latest.py` 与 `deploy/systemd/symbol-store-daily.{service,timer}`，取所有源表最新日的最小值，避免行情先于因子推进。timer 尚未安装启用。
- 全量只读审计脚本 `.tmp/audit_symbol_store_full.py` 已准备；任何行缺失、额外行或 NULL 不安全字段差异都会失败。
- 2026-12-17 全历史构建完成：11表、约1.52亿行、785s；最新日水位11/11 current。逐行逐列审计任务`bash-1ayqn9kx`、完整回归`bash-e1jg0jij`运行中。
- 生产直读验收脚本`.tmp/perf_production_store_full.py`已准备，使用正式开关映射到`backtest_store`，不再通过探针monkeypatch；审计通过后才运行。
- 全历史审计已通过：11表所有行和字段mismatches=0，1115.558s；证据`.tmp/symbol-store-full-audit.json`。正式开关全市场验收825.920s完成。
- 与早期UNLOGGED实验产物比较发现11股差异，查询证明是早期`perf_lab.momentum_all`漏股；LOGGED副本有完整源数据。当前Timescale重跑这11股与正式副本全部逐值一致，40,515行证据`.tmp/perf-production-store-full/missing-eleven-parity.json`。
- 最终独立完整回归`bash-ipamv972`运行中；timer仍未启用。

## 稳定性补全（2026-12-17）

- 覆盖审计发现8张公开目录表未纳入首版：alpha101、alpha191、growth、liquidity、quality、risk、size、value。已立即从worker env移除副本开关并重启，恢复稳定源表读取；回退动作本身完成。
- `FACTOR_TABLES`新增8表，并新增目录覆盖守卫测试，防止以后新表漏接入。补建任务`bash-6x77gj6l`运行中。
- 在补建、审计和代表性策略对账完成前，不重新启用生产worker副本。
- 8表补建完成，全历史逐行逐列审计mismatches全0，证据`.tmp/symbol-store-extended-audit.json`。
- 多因子+止盈止损与Alpha191五股全期代表策略均逐值通过；多因子Timescale 163.477s→副本7.373s，Alpha191 6.548s→5.909s。证据`.tmp/stability-representative/summary.json`。
- 19数据集最新日同步进行中，完成后恢复worker副本并跑最终回归。
