# CR-2026-12-24 板块下钻详情、使用说明同步与指标速查库（联动经典策略）

## 背景与用户指令
用户在市场看板/回测对比上线并提出 unslop 优化后，追加：
1. 上述功能里的板块（行业与概念池）做成可点击、可展开，点进去能看板块内详情。
2. 使用说明（`/saas/help`）与新功能同步。
3. 对数据库内数据做标注与说明：建设类似指标词典的详情页面供用户速查，并将已存在的经典策略与相关指标详情双向连接起来。

前情状态：上一批基线已获用户验收并提交推送 `88e2e86`；unslop 两个模板改动已部署 ECS、未 commit，本批在其上继续迭代，本批完成后一并部署验收，未经用户再次确认不 commit/push。

## 1. 板块/行业下钻（页内就地展开 + 独立详情页）
- 数据源与无跨机实时依赖：ECS 仍不直连本机行情库。本机日更后把“当前页面可见板块”的成员明细快照推送到 ECS 新表 `market_board_items`（`item_type` ∈ `industry`/`pool`，PK `(item_type, item_key)`，列 `trade_date`, `payload JSONB`, `pushed_at`；应用自建表故 owner=应用角色，`cloud_schema.sql` 同步 DDL+GRANT）。
- 可见即全覆盖：行业覆盖风险榜全部 105 个行业（取自 `market_risk` 快照 `industries` 的 `name`）；概念池覆盖动量看板实际渲染的 `speed_top(50) ∪ accel_top(50) ∪ avoid(10)` 全部去重 `pool_key`（约 80~120 个，页面上能点到的每个池必有详情）。
- 成员口径与计算（本机 `scripts/push_market_boards.py`）：
  - 行业成员：`reference.stock_basic.industry` 静态分类（与 barometer 分组同源）。
  - 概念池成员：`cluster.company_tags` 当前标签快照（与 `pool_momentum_members` concept 分支完全同口径；payload 明示含成分快照前视偏差）。
  - 个股指标：取 `public.stock_daily` 最近 51 个交易日 `(close, adj_factor, vwap, vol)` 与统一交易日历，直接复用模块纯函数 `pool_momentum.compute_member_metrics`，保证 `close`（原始收盘价）、`ret_3/20/50`（复权 close×adj_factor 比值收益）、`vol_chg_20`（近 20 日均量/近 50 日均量−1）与 M7 成员表同口径；指标基准日 `trade_date` = 面板最大交易日。
  - 成员排序按 `ret_3` 降序（None 末位）；每项 payload 含 `summary`（成员数、3 日上涨家数、3 日均值、20 日均值等预聚合）与精简字段 `members`。
  - 推送：CLI 加 `--with-items`，在 `--board market_risk` 或 `all` 后顺带把 items 按 **每批 ≤25 项、总包 ≤2MiB** 分批 POST 到新端点 `POST /api/saas/internal/market-boards/items`。本机 barometer drop-in ExecStartPost 命令更新为 `push_market_boards.py --board market_risk --with-items`（barometer 在 stock_daily 全部入库后运行，时间与数据日最一致；概念标签 17:30 已更新）。服务端 `_check_worker_auth` 鉴权、批次大小与字段白名单校验、同事务 upsert 带 `WHERE existing.trade_date <= EXCLUDED.trade_date` 单调保护（同日期允许重推），主动失效对应 item 读缓存。
- 读取与页面：
  - 公开只读 API：`GET /api/saas/boards/item?type=industry|pool&key=...`（type 白名单、key 1~120 字且非控制字符；60s 进程缓存；未找到 404 `ok:false`）。
  - `/saas/market-boards` 三张表（行业排行、动量主表、弱势池表）接入统一事件委托：每行可点击、行首名称旁有展开三角字符提示（CSS 旋转三角，无图片图标），点击行即在该行下方插入单行 `<tr class="...">` 展开面板（同一表内手风琴只展开一行），显示预聚合摘要 + 成员表（最大高度内部滚动、表头 sticky）+ 成员代码/名称过滤框 + 「复制全部代码」「独立板块页」「收起」按钮；接口 404 时面板内显示“该板块明细尚未同步”提示不报错。保持三张表原有 tbody/主键 ID 与默认列数不变。
  - 独立详情页：`GET /saas/board-detail?type=...&key=...`（query 传 key 避开池名含 `/` 的中文/斜杠路由编码问题）。服务端直读快照表并 SSR 渲染完整成员表、汇总数值、口径 `tip-trigger` 与「返回市场看板」「复制全部代码」；未找到返回 HTTP 404 渲染友好提示页。SSR 正文对爬虫直接可见。

## 2. 使用说明同步（`/saas/help`）
- 侧边 `.help-jump` 新增 3 个锚点（`help-nav.js` 按 `a[href^="#"]` 自动匹配滑动胶囊，无需改 JS）：
  - `#boards`「市场看板与板块下钻」：两个 Tab、风向标分位/预警口径、动量 fwd 与 T+1 滞后、概念池前视偏差提示、行点击展开与独立页复制代码用法。
  - `#compare`「回测对比」：入口、可对比范围（本人已完成任务 + 公开经典策略）、完整区间表格 vs 共同重叠曲线归零及重叠三行口径、默认 2/付费 4 上限与 9090 可调。
  - `#factors`「指标速查库」：入口 `/saas/factors`、字段标注（表/列/canonical/中文名/别名/价格口径/参数/单位精度）、多种价格口径同名变体（如 `ema_5` 收盘价与典型价）消歧说明、策略表达式与 NL 用法、与经典策略双向互链。
- 各节正文用 `.tbl` 表格承载（沿用现有 help 版式），解释补充放 `tip-trigger`，不新增 `.opt` 灰字；底部行动卡增加 `/saas/factors` 链接，help description 更新。

## 3. 指标速查库与详情页 + 经典策略双向关联
- 权威元数据：ECS 已部署 `configs/factor_registry.json`（`load_registry()`）与 `deploy/saas/metadata.json`（`_load_saas_metadata`，18 组 907 项 = 900 因子 + 7 行情字段）。纯本地文件读取、零 DB 依赖，mdate/TTL 进程缓存。
- 唯一键与同名消歧：
  - 以 `canonical`（907 个全唯一、无斜杠）作详情 URL：`/saas/factors/<path:key>`。
  - 非 canonical 但等于某 `column` 时：若该 column 全局唯一则 301 到 canonical URL；若同名多价格口径（如 `ema_5` 有 close 与 typical_price 两版）则渲染 SSR 消歧选择页，列出各 `price_basis_zh` 说明与详情链接。都不匹配返回 404 渲染带返回入口的提示页。
- `/saas/factors` 速查列表页（公开 SSR）：
  - H1「指标速查库」+ `?` 口径说明；搜索框（即时匹配中文名/列名/别名/canonical）+ 分类筛选按钮/下拉 + 「仅看常用」开关。
  - 全部 907 项 SSR `<tr>`（中文名链接、列名 code、分类、输入价格口径、别名摘要），默认仅前 60 行可见（其余 `hidden` 保留在 HTML 源码供爬虫索引），提供「展开全部 N 个匹配项」按钮；按 `core`/`common` 优先排序。
- `/saas/factors/<key>` 指标详情页（公开 SSR）：
  - 数据库字段标注表：中文名、物理列名、所在表（含 `public.stock_daily` 与 `factors.*`）、canonical、分类、别名、显示精度与轴类型（display.precision/axis）。
  - 口径标注：`price_basis` 中文（收盘价/典型价/均价/非价格序列）+ 输入序列说明、参数列表（`params` 与族 `default_params`）、口径描述（只写确定的元数据与中文 `zh` 释义，不杜撰公式倍率：行情字段 7 项给精确说明含单位 `vol=手`、`amount=千元`；经典族给输入序列与参数说明；Alpha 类以注册表中文释义为主并注明由因子计算库实现；财务 PIT 类注明报告期/披露对齐属性）。
  - 同名变体互链（若同 `column` 有多个 canonical，列出其它口径链接）与“同分类其他指标”快捷链接（8 个）。
  - 策略引用示例：YAML 表达式代码块引用本 `column` + 说明 NL 可直接说中文名/别名；提供复制列名与复制 canonical 按钮。
  - 「关联经典策略」SSR 列表：链接到 `/saas/jobs/<job_id>` 并展示总收益与超额（若公开 verified showcase 中有引用）；无关联时诚实提示并给去 `/saas/new` 引用该指标的入口。
- 关联解析（单一事实来源，服务端自动双向生成，不手工维护两份清单）：
  - `app.py` `_showcase_items()` SQL 增加 `s.yaml`，对每个公开 verified 策略用正则标识符 token（`[A-Za-z_][A-Za-z0-9_]*`）与目录 token 映射（优先匹配 `close`/非价格默认口径的 canonical）求交集得完整 canonical 列表；返回 item 增量带 `indicators`（前 6 个 `{column,zh,url}`）与 `indicator_count`，并把完整映射写入 `app.extensions["showcase_strategy_canonicals"]` 供详情页反查复用（不重复解析）。
  - `/saas/showcase`：SSR `<tr>` 与 JS `renderShowcase()` 重绘的策略名单元格内同步渲染前 6 个“相关指标”文字链接（`onclick="event.stopPropagation()"` 防行点击跳 job 页），并在页头工具区加公开「指标速查库」入口链接；URL 与表格列数不变。
  - SEO：静态 `sitemap.xml` 加 `/saas/factors`；`seo_sitemap()` 动态追加 907 个 canonical 详情 URL（约 60KB XML，远低于 5 万 URL / 50MB 上限）。页面全部 SSR 正文可直接被抓取。

## 4. 验收与边界
- 新增测试覆盖：items 批量 push 鉴权/批次与类型校验/单调不回滚/读接口缓存失效/详情 SSR 200 与 404；下钻展开 API 权限公开与异常 key 400；指标目录 907 项与 canonical 唯一、重名列消歧与 301、YAML token 精确提取不误配前缀；showcase 返回 `indicators` 且 SSR/JS 模板均含链接；help 新锚点与节一一对应。
- 跑模板 `node --check`、灰字 R-UI-001、静默 catch/TDZ/条件键守卫与既有 showcase/help/sitemap/seo 测试；真实 Chromium 1440 与 375 验证点击展开/折叠、独立详情页、指标搜索过滤、详情与策略双向跳转零 pageerror、零横溢，并人工看图。
- R-DEPLOY-001：先备份部署 ECS、安装更新后的 barometer drop-in 并跑首次 `--with-items` 推送，验证公网后更新 09/10/04/05/11；未经用户确认不 commit/push。

## 追加需求（2026-12-24 用户当日追加：浮窗速查与顶栏四按钮精简）
1. **指标详情悬浮窗**：`/saas/factors` 列表行链接加 `.ind-peek-link`（保留 `href` 独立详情 URL，普通左键 `preventDefault` 打开当前页前置悬浮窗，中键/Ctrl/Alt/Shift 仍按浏览器原生新标签打开）。新增只读接口 `GET /api/saas/indicators/peek?key=`（canonical → `kind=detail` 含 item/refs/related；多口径裸 column → `kind=ambiguous` 变体列表；空 key 400、未知 404）。浮窗支持 ESC、点遮罩空白、点「关闭」关闭，恢复 body 原 overflow 并归还焦点；窗内变体/相关指标点击在浮窗内原地切换不打断筛选，「完整详情页」新标签打开，关联策略链接新标签打开。注意全站 ≤768px `.tbl{display:block}` 会把表首列挤压成逐字竖排，浮窗与独立详情页 `.id-kv-table` 均以高特异性恢复 `display:table` + 固定首列宽。
2. **顶栏四按钮精简**：`base.html` `.mainnav` 可见项严格只留 `新建策略`、`个人中心`、`使用说明`、`更多功能`（顺序一致）。`tt-btn` 按夜间脚本契约留在 `<nav>` 内且 CSS `display:none` 不显示。股票池/经典策略/市场看板/指标速查库/回测对比/我不是股神全部移入 body 外 fixed 定位的 `#more-dropdown`（保留 `<a href="/game" data-nav="game">我不是股神</a>` 原标签字面量契约）；`#profile-dropdown` 移除 `回测对比`，`#nav-login` 移入个人中心下拉顶部（游客可见，登录后隐藏），`#nav-logout` 默认 inline `display:none` 登录后由 JS 置 `flex`。`#nav-profile` 去掉 `display:none` 改为常驻 `display:flex`，两个下拉共用互斥 `controls` 控制器（打开一个关闭另一个、点外部/ESC 关闭）。当前路径属于「更多功能」子路径时给 `#nav-more` 加 `.active`。

