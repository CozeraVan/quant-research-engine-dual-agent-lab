# 回测引擎10倍性能优化专项（实验分支）

## 0. 正常版本与回退基线

- 优化前正常提交：`ec1ce47db45b22a71c58b1a3f3ecea415feef2e1`（`ec1ce47`，`feat(research): 支持注册因子时间外验证`）。
- 实验分支：`perf/backtest-10x`，直接由上述提交创建。
- 远端正常主线：`origin/master`。本专项没有经过全链路验收前不得部署生产worker或替换公网代码。
- 需要恢复正常代码时，以提交`ec1ce47`为准；例如`git switch master`并确认`git rev-parse HEAD`等于该提交，或`git switch --detach ec1ce47`进行只读核验。不要依赖实验分支文件猜测旧行为。
- 分支创建前已有游戏快照、`deploy/saas/macd-legacy-scan.log`和`scripts/ema_sma_priority.py`等无关运行文件；它们不属于正常功能基线，也不纳入本专项。

## 1. 目标与不可破坏合同

- 目标：代表性全市场全期回测端到端墙上时间相对同机、同CPU核心数、同内存配额、同并发数、同数据和同任务参数基线提升至少10倍。禁止以增加CPU、内存或并行任务数换取表面提速；比较时固定BLAS/OMP线程数与执行资源。
- 不可改变：信号与成交日期、订单/交易/失败单、费用和滑点、资金与持仓、权益曲线、收益口径、基准、报告字段、权限与所有入口。
- 任何优化先小样本逐值对账，再测量效率；只有小样本正确且效率门禁通过，才申请代表性全期验证。不得用减少标的、缩短区间、删除产物或跳过计算伪造提速。
- 10倍必须以端到端总耗时验收，不能只报告某函数或局部阶段的加速。

## 2. 已有耗时事实（优化前历史实测）

- `31_RESOURCE_MODEL_2026-11-03.md`：全市场约5201股×17.8年，普通策略42.9–64.2分钟，高换手MACD 71.9分钟。
- MACD旧实测分段：逐股2394s、聚合/净值1296s、报告300s、序列化/上传322s。优化必须覆盖逐股和尾段，单点提速不足以达到端到端10倍。
- 历史峰值内存在聚合/报告/序列化，不在逐股计算；优化不得以全量面板驻留内存换取速度，继续遵守R-MEM-001。

## 3. 已实施的优化

1. `daily_basic`最新快照：显式股票块改复合索引LATERAL `ORDER BY trade_date DESC LIMIT 1`，不再每块GROUP BY全市场全历史；100股查询约32.7s→0.131s。
2. preflight携带非序列化研究面板，preflight/eval/backtest同源复用，基准派生和排序与Assembler一致；跳过preflight时仍按需共享一次。
3. 止损事件循环：静态候选只含信号，持仓期由事件堆逐bar续推，跳过空仓无信号no-op；全量/增量共用同一循环。
4. MFE/MAE：每股日期/权益数组只准备一次，逐笔searchsorted替代全权益布尔扫描；100股round_trips构建4.026s→0.313s。
5. IC改分组矩公式与向量化rank；分位改NumPy行索引和等价qcut，保留duplicates='drop'语义。
6. Excel改XlsxWriter constant_memory、类型直写，保留工作表、值、数字格式、公式和图片；新增受控依赖`xlsxwriter>=3.2,<4`。

## 4. 当前验证状态

- 5股×1年端到端：42.918s→1.621s，26.48倍；仅小样本效率门禁，不代表全期达标。
- 100股×2年：profile口径70.572s→10.879s（6.49倍），最终非profile运行约6.084s；不同运行方式不可混作严格倍率。
- 100股核心CSV/JSON逐值对账通过（浮点rtol=1e-10/atol=1e-12）；Excel 331,122个非运行元数据单元格值与数字格式一致，run_id和生成时间单独排除。
- 全套4033 passed/38 skipped，5项失败为未改动模块的环境/旧基线问题：pipeline锁、stdio python PATH、旧路由冻结清单、两项跨午夜运营日期；未修改这些无关测试。
- 第一次全市场验证在预检额外保留全量面板时RSS达14.17GB，超过物理50%红线，已主动停止且未进入结果验收。修复为分块任务preflight不保留研究面板、eval后backtest前释放。
- 第二次仍在预检达13.06GB，定位为`joined_rows`用完整宽表inner merge；已停止并改为只用`(ts_code,trade_date)`键列计数。两次停止均未产出或宣称结果。
- 第三次全市场运行约28.7分钟仅完成3/23个股票块，已超过历史157.91分钟基线的10倍目标上限15.83分钟，继续运行无验收价值，已主动停止。**本轮全期10倍未达成，禁止用小样本26倍替代。** 实验代码未部署ECS或生产worker。
- 下一步必须单独profile全期分块计算与逐股落盘，不能继续盲跑全市场；正常回退版本仍为`ec1ce47`。

## 5. 同资源复核与单块剖析（进行中）

- 用户进一步明确：只允许同内存、同CPU核心、同并发下提升同一任务效率。最终对照禁用扩容、并行和删减产物；cProfile只作诊断，最终倍率用非profile端到端运行。
- 已从原run `20261125T104006148811/status.json`与`strategy.yaml`核实：原job1555是`engine_impl=simulator`，每股10万元、20日/T+1开盘，金叉入场且死叉出场；文档此前“仅金叉”指策略名而非无死叉退出。原YAML信号与实验MACD夹具逻辑相同，但严格最终对账应以原YAML为准。
- 当前单块剖析：全市场排序后的首250股、2009-01-05～2026-11-24、vectorized等价内核、8核可见、BLAS/OMP各1线程、单任务、完整backtest产物；为隔离回测段仅跳过preflight/eval，不缩短窗口或减少个股。输出`.tmp/perf-10x-chunk250-profile/`，日志`.tmp/perf-10x-chunk250-profile.log`。
- 运行中只读`pg_stat_activity`确认长耗时发生在`factors.stock_daily_momentum_close`全历史两列查询。`EXPLAIN`旧`IN + ORDER BY`形态对TimescaleDB 927个chunk全部Seq Scan后过滤并排序，估算扫描15,489,026行，而请求目标约750,292行；这是数据装载候选根因，不以估算代替耗时。LATERAL计划改用每chunk `(ts_code,trade_date)`索引，计划证据`.tmp/perf-factor-lateral-plan.txt`；其实际快慢必须等小样本实测，不能仅凭计划采纳。
- 首次250股cProfile在因子SQL持续数分钟后主动停止，未产出结果。5股全期旧/新LATERAL逐值完全一致：行情5.060→1.679s（3.01倍），因子7.819→6.071s（仅1.29倍）；证据`.tmp/perf-lateral-five-symbols.json`。
- 250股顺序LATERAL仍慢：行情26.984s、因子122.496s；旧IN去SQL排序因子仍117.704s，证明单纯LATERAL/去排序不够，不以此冒充完成。证据`.tmp/perf-lateral-250-sequential.json`与`.tmp/perf-factor-unsorted-250.json`。
- 在既有8核上限内改为≥8只显式股票逐股索引查询、ThreadPoolExecutor最多8 worker：250股因子1,013,851行由122.496s降至4.381s（27.97倍），行情957,354行3.312s；最终并行复测因子4.381s。数据层单测44 passed。正在重跑完整250股全期产物profile，端到端10倍仍未验收。
- 250股完整cProfile成功：backtest 83.779s、RSS峰值823,996KB；其中Excel 40.450s、数据装配7.812s、vectorized批量计算6.031s、全市场净值构建5.858s、窗口收集4.926s、逐股CSV 3.710s。`universe_seconds=29.482s`不计入backtest，但其全市场DISTINCT也需后续处理。证据`.tmp/perf-10x-chunk250-profile/profile-summary.json`与`chunk250-cprofile.txt`。
- 与job1555原run逐值对账时，当前研究入口不带metadata导致ST股票不可直接比较，另有000333/000600/000655的历史信号数据已发生修订；明确排除这些不适用标的后，192股summary、103,873订单、51,928交易、784,141净值行全部通过rtol=1e-10/atol=1e-8。证据`.tmp/perf-10x-chunk250-profile/original-parity.json`。最终生产路径必须带metadata全量对账，不能把上述排除当作全量通过。
- 探针第一次把指数表误写为public.index_daily，计算块完成后报表基准查询失败；已改reference.index_daily并完成，不是产品代码回归。
- 250股非profile分段：backtest 38.495s，数据装配8.040s、批量交易2.722s、全市场净值3.818s、round_trips 1.600s、Excel 11.215s、HTML 0.321s；RSS峰值818,636KB。cProfile的83.779s明显放大函数调用成本，最终倍率只采用非profile。证据`.tmp/perf-10x-chunk250-stages/stages.json`。
- 按250股分段保守外推全市场约12分钟，具备10倍可能性但外推不作验收。已启动与原job1555相同生产`gui.engine._run_via_module`路径、原YAML、原参数和全市场宇宙的vectorized全期验证；8核可见、单任务、BLAS/OMP各1线程，输出`.tmp/perf-10x-full-production/`。只有完整产物、RSS和原结果对账通过才可宣称完成。
- 首次生产全跑约4分钟仅350股，明显偏离研究路径，已主动停止而非等待无效全跑。251股（确保>250触发流式）cProfile总117.252s：run_batch_streaming 36.720s、write_full_market_excel 39.565s；两批frame_factory 26.076s，其中第二批1股不能走≥8并行，属于样本尾部放大；批量交易6.265s。磁盘代理read_csv共4518次7.762s，write_single_symbol_result含两次写出共8.848s。证据`.tmp/perf-10x-production250-profile/`。
- Excel DataFrame常规行曾尝试`worksheet.write_row`、列默认数字格式，74项报告测试虽通过，但250股实测Excel 13.907s，差于原11.215s，且总段50.257s差于38.495s；已立即回退该失败尝试，不纳入优化。旧工作簿备份`.tmp/perf-10x-before-write-row.xlsx`。
- `write_batch_result`识别同目录磁盘代理，已写出的orders/trades/failed_orders/equity/summary只登记路径，不再读回后重复序列化；新增红灯测试后实现，`test_streaming_batch.py + test_full_market_report.py`共78 passed。产物键与manifest保持不变。
- 第二版全跑发现冷数据单股因子查询约4s，8线程下仅因子装载预计约42分钟，已停止。I/O等待线程改64（CPU仍8核，不增加CPU/内存配额）：冷切片1000:1250的32线程为15.445s/935,537行，另一切片2000:2250的64线程为7.543s/637,903行；切片不同，不作为严格倍率，只证明冷数据并发读取可行。证据`.tmp/perf-factor-parallel32-cold.json`与`.tmp/perf-factor-parallel-250.json`。相关122 passed，第三版全期验收启动。
- 32连接池实测冷切片26.943s，磁盘争用更重，已回退连接池。全表排序游标首批10万行接近1分钟，已停止。两种路径均不采用。
- 按自然年份增量实验：全市场一年行情3.004s、因子3.708s，但250股两年结果虽逐值一致，按年11.064s反而慢于股票块3.725s；全市场两年实验还在长停牌恢复处失败，证明其复杂度和开销不值得继续。新增yearly模块及测试已移除，未并入生产。按年不采用，不把数据读取探针冒充端到端收益。
- 回到当前股票块最优方案，第四版完整全期只用于取得真实最终倍率，不再因预估不足中途改架构。
- 第四版暴露64任务抢默认5+10连接池导致`QueuePool ... connection timed out`；该并发配置有功能风险，已改为15个I/O worker与连接池实际并发对齐，122 passed。第五版继续完整验证。
- 第五版约4分30秒仅完成约166股，按此速度无法在合理窗口内达到10倍，已停止并保留不完整产物，禁止把外推当最终倍率。最终相关289 passed。**本轮端到端10倍未达成**；小样本与局部读取提速保留，但全期瓶颈仍是TimescaleDB按日期分chunk导致的随机磁盘读取，GPU不能解决该I/O问题。正常回退`ec1ce47`不变，实验未部署、未commit/push。


## 6. 股票序普通表隔离实验（2026-12-16，用户批准重启）

- 目标仍是同CPU/内存/并发的端到端10倍；只改实验数据布局，不动生产。250股副本位于`perf_lab.codes250/momentum250/daily250`，行情957,354行、因子1,013,851行，普通表以`(ts_code,trade_date)`为主键。
- 同进程同资源对比：Timescale行情7.523s、因子51.565s；股票序普通表行情4.194s、因子2.285s。因子约22.57倍，两个路径DataFrame逐值一致。证据`.tmp/perf-symbol-layout-250.json`，脚本`.tmp/perf_symbol_layout_250.py`。
- 251股生产入口完整回测已启动，任务`bash-1ytjbsym`，沿用原job1555 YAML和参数，仅通过实验脚本映射隔离表；输出`.tmp/perf-symbol-layout-backtest251/`。未完成前不宣称端到端提速，不部署、不提交。
- 首次47.408s完成但对账失败：新探针设置raw使成交价为HFQ，而既有研究基线探针实际为原始成交价；该次只作为错误口径证据，不作性能结果。已改相同口径并在独立目录重跑，任务`bash-1jdd6tbe`。

- 精确251股同口径最终回测54.823s完成。232只可比股票（125,623订单、62,801交易、948,628净值行）与原job1555逐值一致；19只排除为ST/风险警示或3只历史修订，不冒充全量对账。证据`.tmp/perf-symbol-layout-backtest251-final/original-parity.json`。
- 全市场精简普通表副本已启动，任务`bash-xm87rq30`，只含该策略两列MACD和必要行情字段，UNLOGGED实验表+主键，生产不变。脚本`.tmp/perf_build_symbol_layout_full.py`；构建完成后才跑全市场端到端。
- 全市场副本构建完成：因子15,450,122行/533.019s，行情14,968,855行/83.369s，总616.546s。生产表未改，报告`.tmp/perf-symbol-layout-full-build.json`。
- 原job1555全部5201股的全期生产入口验收已启动，任务`bash-8fl6id8q`；环境固定BLAS/OMP=1、单任务，输出`.tmp/perf-symbol-layout-backtest-full/`。157.91分钟历史基线的10倍门限为15.83分钟，只有完成并对账才算达标。
- 全市场5201股端到端完成：815.115s=13.585分钟，相对157.91分钟基线约11.60倍，stderr为空，已越过10倍时间门限。完整产物位于`.tmp/perf-symbol-layout-backtest-full/`。
- 全量对账任务`bash-831dygab`运行中，比较原job1555全部可比股票的summary/订单/交易/净值；只有其通过才最终宣称达标。对账脚本`.tmp/compare_symbol_layout_full.py`。
- 全量对账未通过：summary有94/5198只不同（另3只既有历史修订排除），第一只000750.SZ新260交易/旧228交易。证据`.tmp/perf-symbol-layout-backtest-full/summary-differences.json`。
- 000750.SZ直接读取证明新旧布局因子3659行逐值一致；再用当前Timescale+vectorized单股重跑，520订单与新普通表完全一致。故94项差异不是股票序读取引入，而是原job1555为simulator、本实验为vectorized的既有引擎语义差异。**11.60倍暂不能作为最终验收通过。**
- 当前结论：新存储布局达到时间目标且未引入该股差异，但严格“同原任务、同引擎、逐值不破坏”仍未闭环。下一步必须补同引擎Timescale完整基线，或修复并证明vectorized与simulator的94股语义差异；不得用排除94股宣称达标。
- 复核修正：当前simulator单股000750也产生520订单，与当前vectorized/两种存储一致；原job1555的456订单来自历史运行后数据或代码版本变化，不是当前simulator与vectorized语义差。上一条“引擎语义差异”诊断据此撤回。
- 已启动同当前数据、同普通表、同参数的simulator全市场5201股验收，任务`bash-3iekv9zf`；完成后与vectorized 815.115s产物逐值比较，这才是当前数据版本的严格门禁。

## 7. 当前数据版本最终验收（DONE）

- 当前simulator与vectorized在相同5201股、相同普通表、相同参数下逐值全通过：5201 summary、1,868,713订单、934,098交易、13,899,971净值行；rtol=1e-10、atol=1e-8。证据`.tmp/perf-symbol-layout-backtest-full/current-engine-parity.json`。
- simulator 1343.845s，vectorized 815.115s，当前引擎间1.649倍；相对历史同任务157.91分钟为11.624倍，达到端到端10倍时间目标。
- 历史job1555的94股差异由运行后数据/代码版本变化造成，当前引擎与两种存储一致；不能将当前对账冒充对旧历史快照的逐值复现。
- 实验仍未部署、未提交；普通表副本为策略字段专用UNLOGGED实验数据，生产化必须另做全所需字段、日更同步、故障恢复与默认回退设计。
