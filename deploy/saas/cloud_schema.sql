-- 云小库 schema（CR-0004 / QRE-SAAS-001）
-- 部署目标：阿里云 ECS 2C2G 本机 PG（或 SQLite 兼容期先用 PG）
-- 只存用户资产：账户、策略、任务、结果元数据。严禁落任何 K线/因子明细。
-- 应用方式：psql -d aguhuice -f cloud_schema.sql（幂等，可重复执行）

BEGIN;

-- 用户：验证码登录（email 或手机号，QRE-SAAS-006）
CREATE TABLE IF NOT EXISTS users (
    id            BIGSERIAL PRIMARY KEY,
    phone         TEXT NOT NULL UNIQUE,
    nickname      TEXT,
    quota_daily   INT NOT NULL DEFAULT 10,        -- 每日回测次数配额
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ
);
-- QRE-SAAS-006 幂等迁移：支持邮箱登录（phone 可空 + email 列 + sessions 表）
ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT;
ALTER TABLE users ALTER COLUMN phone DROP NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users (email) WHERE email IS NOT NULL;

-- 登录 session（无 Redis：直接用 PG，30 天有效，token=secrets.token_urlsafe(32)）
CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT PRIMARY KEY,                  -- bearer token
    user_id    BIGINT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id);

-- 短信/邮箱验证码（5 分钟有效，一次性）
-- phone 列保留原名以避免破坏既有调用，实际存 channel 目标（手机号或邮箱地址）；
-- channel 列区分通道（sms/email）
CREATE TABLE IF NOT EXISTS sms_codes (
    id         BIGSERIAL PRIMARY KEY,
    phone      TEXT NOT NULL,
    code_hash  TEXT NOT NULL,                     -- 只存哈希，不存明文
    expires_at TIMESTAMPTZ NOT NULL,
    used_at    TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE sms_codes ADD COLUMN IF NOT EXISTS channel TEXT NOT NULL DEFAULT 'sms';
ALTER TABLE sms_codes ADD COLUMN IF NOT EXISTS failed_attempts INT NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_sms_codes_phone ON sms_codes (phone, created_at DESC);

CREATE TABLE IF NOT EXISTS sms_rate_limits (
    key          TEXT PRIMARY KEY,
    window_start TIMESTAMPTZ NOT NULL,
    hits         INT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS oidc_states (
    state       TEXT PRIMARY KEY,
    provider    TEXT NOT NULL,
    expires_at  TIMESTAMPTZ NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 策略：NL 原文 + 编译后 YAML（纠错/人工修改后的最终版）
CREATE TABLE IF NOT EXISTS strategies (
    id          BIGSERIAL PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id),
    name        TEXT NOT NULL,
    nl_text     TEXT,                             -- 自然语言原文（可空=向导/YAML 直写）
    yaml        TEXT NOT NULL,                    -- 最终回测 YAML
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_strategies_user ON strategies (user_id, updated_at DESC);

-- CR-2026-10-04 模块一（策略资产化）：创建入口模式 + 向导结构化快照。
-- entry_mode: nl / wizard / yaml；存量推断 nl_text 非空→nl，否则→yaml。
-- 应用层亦懒自愈（先查 information_schema 再 ALTER，ECS 表 owner 为 postgres 须手工 apply）。
ALTER TABLE strategies ADD COLUMN IF NOT EXISTS entry_mode TEXT;
ALTER TABLE strategies ADD COLUMN IF NOT EXISTS wizard_state JSONB;
UPDATE strategies SET entry_mode =
    CASE WHEN nl_text IS NOT NULL AND btrim(nl_text) <> '' THEN 'nl' ELSE 'yaml' END
WHERE entry_mode IS NULL;

-- QRE-SAAS-RESULT-ACTIONS（2026-10-05）：提交回测建行但默认不入库（in_library=false），
-- 显式保存/建 watch 才进策略库；存量行 backfill true（仅列不存在时执行一次，
-- 重复 apply 不得把后来未保存的行翻回 true）。
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name='strategies' AND column_name='in_library') THEN
        ALTER TABLE strategies ADD COLUMN in_library BOOL NOT NULL DEFAULT false;
        UPDATE strategies SET in_library = true;
    END IF;
END $$;

-- 2026-11-21 命名保存股票池：只存可重算定义（condition 或 strategy_yaml），
-- 不落行情/因子明细，不进入回测历史、不占回测次数。快照按交易日唯一。
CREATE TABLE IF NOT EXISTS saved_stock_pools (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    definition_kind TEXT NOT NULL,
    definition      JSONB NOT NULL,
    definition_hash TEXT NOT NULL,
    strategy_id     BIGINT REFERENCES strategies(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, name)
);
CREATE INDEX IF NOT EXISTS idx_saved_pools_user
    ON saved_stock_pools (user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS saved_stock_pool_snapshots (
    id              BIGSERIAL PRIMARY KEY,
    pool_id         BIGINT NOT NULL REFERENCES saved_stock_pools(id) ON DELETE CASCADE,
    trade_date      DATE NOT NULL,
    definition_hash TEXT NOT NULL,
    total_count     INT NOT NULL,
    matched_count   INT NOT NULL,
    indicators      JSONB NOT NULL DEFAULT '[]'::jsonb,
    stocks          JSONB NOT NULL DEFAULT '[]'::jsonb,
    added           JSONB NOT NULL DEFAULT '[]'::jsonb,
    removed         JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (pool_id, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_saved_pool_snapshots_pool
    ON saved_stock_pool_snapshots (pool_id, trade_date DESC);

-- postgres 建表时应用角色不是 owner：表 CRUD 与 BIGSERIAL 序列均须显式授权。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON saved_stock_pools TO aguhuice;
        GRANT SELECT, INSERT, UPDATE, DELETE ON saved_stock_pool_snapshots TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE saved_stock_pools_id_seq TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE saved_stock_pool_snapshots_id_seq TO aguhuice;
    END IF;
END $$;

-- 回测任务：状态机 queued → leased → running → done / failed
-- lease 过期（Worker 宕机）自动回队重试，见 worker_jobs 视图
CREATE TABLE IF NOT EXISTS jobs (
    id            BIGSERIAL PRIMARY KEY,
    user_id       BIGINT NOT NULL REFERENCES users(id),
    strategy_id   BIGINT NOT NULL REFERENCES strategies(id),
    kind          TEXT NOT NULL DEFAULT 'full',   -- smoke=小样本试算 / full=全量回测
    status        TEXT NOT NULL DEFAULT 'queued'
                  CHECK (status IN ('queued','leased','running','done','failed','cancelled')),
    params        JSONB NOT NULL DEFAULT '{}',    -- 回测区间/资金/成本/股票池等覆盖参数
    input_snapshot JSONB,                          -- 原始入口、NL 原文/向导状态与最终 YAML（任务级不可变）
    weight_class  TEXT NOT NULL DEFAULT 'heavy',  -- R2 任务分级：light=小范围 / heavy=全市场
    priority      INT NOT NULL DEFAULT 0,         -- 未来付费用户优先队列预留
    attempts      INT NOT NULL DEFAULT 0,
    max_attempts  INT NOT NULL DEFAULT 2,
    leased_by     TEXT,                           -- Worker 标识
    lease_expires TIMESTAMPTZ,                    -- 心跳租约到期时间
    error         TEXT,                           -- failed 时的原因（用户可读）
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at    TIMESTAMPTZ,
    finished_at   TIMESTAMPTZ
);
-- Worker 认领查询的主路径：按状态+优先级取最旧任务
CREATE INDEX IF NOT EXISTS idx_jobs_pick ON jobs (status, priority DESC, created_at)
    WHERE status = 'queued';
CREATE INDEX IF NOT EXISTS idx_jobs_user ON jobs (user_id, created_at DESC);

-- QRE-JOB-API（A2，2026-09-19）：jobs 表对齐 17_JOB_PROTOCOL.md。
-- 幂等：列存在性检查 + IF NOT EXISTS，可重复执行。
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_name='jobs' AND column_name='lease_expires') THEN
    ALTER TABLE jobs RENAME COLUMN lease_expires TO lease_expires_at;
  END IF;
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_name='jobs' AND column_name='error') THEN
    ALTER TABLE jobs RENAME COLUMN error TO error_message;
  END IF;
END $$;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS heartbeat_at TIMESTAMPTZ;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS progress SMALLINT NOT NULL DEFAULT 0;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS progress_message TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS cancel_requested BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS error_class TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS idempotency_key TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS parent_job_id BIGINT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS upload_token TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS entitlement_order_id TEXT;
-- R2 多租户弹性调度（2026-10-03）：任务轻重分级列（老库自愈；应用启动亦幂等 ALTER）
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS weight_class TEXT NOT NULL DEFAULT 'heavy';
CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_idem
    ON jobs (user_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
-- QRE-SAAS-D1D2（内测三级权限，2026-09-20）：密码登录临时方案 + 游客匿名提交
-- users 加密码哈希与层级；jobs/strategies 的 user_id 可空（游客不落 users 行，
-- 用 jobs.guest_key 归属，每日清理任务删除次日以前的游客记录）。
-- QRE-SAAS-ACCESS-HARDENING-001（2026-10-25）：guest_key 改由随机会话 Cookie 派生
-- （sha256("gsess:"+sid+salt)，HttpOnly/SameSite=Lax，缺失时应用自动签发），不再
-- 按 IP——同 Wi-Fi 游客结果互不可见；历史 sha256(IP+salt) 行在新会话首次创建任务
-- 时一次性迁移到该会话（幂等 UPDATE，无 schema 变更）。
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS tier TEXT NOT NULL DEFAULT 'member'
    CHECK (tier IN ('guest','member','paid'));
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS guest_key TEXT;
ALTER TABLE jobs ALTER COLUMN user_id DROP NOT NULL;
ALTER TABLE strategies ALTER COLUMN user_id DROP NOT NULL;
CREATE INDEX IF NOT EXISTS idx_jobs_guest ON jobs (guest_key, created_at DESC)
    WHERE guest_key IS NOT NULL;

-- 状态枚举对齐协议：done → completed，新增 uploading/expired/canceled
-- 注意顺序：先删旧 CHECK 再 UPDATE（旧 CHECK 不允许 completed）。
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_status_check;
UPDATE jobs SET status = 'completed' WHERE status = 'done';
UPDATE jobs SET status = 'canceled' WHERE status = 'cancelled';
ALTER TABLE jobs ADD CONSTRAINT jobs_status_check
    CHECK (status IN ('queued','leased','running','uploading','completed','failed','expired','canceled'));

-- 缺因子申请（QRE-SAAS-007）：用户不直接增/改因子；缺因子时提交申请，
-- 运营方按需求热度人工审核后离线计算入库（8080 管理台审核界面为后续任务）。
CREATE TABLE IF NOT EXISTS factor_requests (
    id             BIGSERIAL PRIMARY KEY,
    user_id        BIGINT NOT NULL REFERENCES users(id),
    strategy_name  TEXT,                          -- 触发申请的策略名（可空）
    factors        JSONB NOT NULL,                -- 缺失因子名数组 ["rsi_14", ...]
    status         TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','approved','rejected')),
    note           TEXT,                          -- 审核备注（入库说明/拒绝原因）
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at    TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_factor_requests_user ON factor_requests (user_id, created_at DESC);

-- 结果：报告元数据 + 前端图表所需 JSON；大文件（Excel/CSV 明细）放 OSS
CREATE TABLE IF NOT EXISTS results (
    id          BIGSERIAL PRIMARY KEY,
    job_id      BIGINT NOT NULL UNIQUE REFERENCES jobs(id),
    user_id     BIGINT NOT NULL REFERENCES users(id),
    summary     JSONB NOT NULL,                   -- 核心指标：总收益/年化/超额/回撤/胜率/夏普…
    chart_data  JSONB NOT NULL,                   -- 净值曲线/回撤/热力图/归因等前端直接可用
    artifacts   JSONB NOT NULL DEFAULT '[]',      -- [{kind:'excel',oss_key:...,size:...}]
    data_until  DATE,                             -- 数据截止日期（静态快照声明）
    -- QRE-SAAS-RESULT-CONTRACT-001（P0-1B）：结果合同——版本 / data_until /
    -- 两种收益口径（日收益累乘曲线 vs 初始资金加权总收益）/ 验证状态。
    -- 新回传结果由 SaaS 接收层注入；历史行留空，按应用层显式例外表归类
    -- （58/66 verified、74 未验证），禁止按时间猜测。
    result_contract JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_results_user ON results (user_id, created_at DESC);
ALTER TABLE results ALTER COLUMN user_id DROP NOT NULL;  -- QRE-SAAS-D1D2：游客结果行
-- 老库幂等自愈（应用层亦懒 ALTER；ECS 上 results 表 owner 是 postgres，需 DBA apply）
ALTER TABLE results ADD COLUMN IF NOT EXISTS result_contract JSONB;
-- P0-9（CR-2026-11-03 §8.5）：回传完整性元数据——truncated/included/skipped/
-- 预算/symbol_details。worker 超 20 MiB 预算跳文件时显式标记（替代静默跳过）；
-- 旧 worker 不带该字段 → NULL。ECS 老库由 DBA apply（应用层懒 ALTER 兜底）。
ALTER TABLE results ADD COLUMN IF NOT EXISTS result_files JSONB;
-- QRE-SAAS-RESULTS-EXCESS-INDEX：列表排序真实派生列，避免查询期 detoast 大 JSONB。
-- 与 chart_data.metrics.excess_return 同源；旧行由受控迁移回填，缺失/非法值为 NULL。
ALTER TABLE results ADD COLUMN IF NOT EXISTS excess_return DOUBLE PRECISION;
CREATE INDEX IF NOT EXISTS idx_results_user_excess_return
    ON results (user_id, excess_return DESC NULLS FIRST, job_id DESC);

-- QRE-SAAS-ADMIN-E1E3（后台管理，2026-09-27）：
-- users 加管理角色与账号状态（role/status 取值由应用层校验，与 tier CHECK 同表风格
-- 不再加约束，避免历史库升级顺序坑）；workers 表落账 worker 心跳（claim/heartbeat 时
-- upsert，在线判定 = last_heartbeat_at 距今 < 3 分钟，应用层计算）。
ALTER TABLE users ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'user';
ALTER TABLE users ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'active';
CREATE TABLE IF NOT EXISTS workers (
    name              TEXT PRIMARY KEY,           -- worker_id
    capacity          INT,                        -- 并发能力上报（可空，预留）
    first_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_heartbeat_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- R3 切片1（2026-10-03）：worker 实时状态快照（槽位占用/内存水位 JSONB；
-- 旧 worker 不上报则为 NULL，管理台降级；应用层亦懒自愈 ALTER）
ALTER TABLE workers ADD COLUMN IF NOT EXISTS status JSONB;
ALTER TABLE workers ADD COLUMN IF NOT EXISTS status_at TIMESTAMPTZ;

-- R3 切片2（2026-10-04）：worker 期望资源配置（槽位数/内存闸门），管理台编辑、
-- status 响应回带 worker 比对；version 每次修改 +1（worker 侧据此识别新配置）。
CREATE TABLE IF NOT EXISTS worker_configs (
    worker_id                  TEXT PRIMARY KEY,
    desired_light_slots        INT,
    desired_heavy_slots        INT,
    desired_light_min_avail_mb INT,
    desired_heavy_min_avail_mb INT,
    version                    INT NOT NULL DEFAULT 1,
    updated_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by                 TEXT
);

-- CR-2026-10-04 模块二（策略信号监控 + 站内信号中心）：
-- strategy_watches 每用户每策略一行（UNIQUE(strategy_id,user_id)）；
-- signal_events 唯一约束兜底扫描重跑幂等；users.signals_last_read_at 未读红点；
-- tier_policies 加 scan_enabled/max_watches（内测期默认全开/20）。
CREATE TABLE IF NOT EXISTS strategy_watches (
    id            BIGSERIAL PRIMARY KEY,
    strategy_id   BIGINT NOT NULL REFERENCES strategies(id),
    user_id       BIGINT NOT NULL REFERENCES users(id),
    scope_type    TEXT NOT NULL DEFAULT 'last_run_universe',
    scope_payload JSONB,
    enabled       BOOL NOT NULL DEFAULT true,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_watches_strategy_user
    ON strategy_watches (strategy_id, user_id);
CREATE TABLE IF NOT EXISTS signal_events (
    id          BIGSERIAL PRIMARY KEY,
    watch_id    BIGINT NOT NULL REFERENCES strategy_watches(id),
    trade_date  DATE NOT NULL,
    ts_code     TEXT NOT NULL,
    signal_type TEXT NOT NULL,                -- entry / exit
    price       NUMERIC,                      -- 收盘参考价（T+1 参考，非成交价）
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_signals_unique
    ON signal_events (watch_id, trade_date, ts_code, signal_type);
ALTER TABLE users ADD COLUMN IF NOT EXISTS signals_last_read_at TIMESTAMPTZ;

-- QRE-SAAS-FEEDBACK-FACTOR-REQ（2026-09-27）：
-- ① factor_requests 补 formula/purpose（用户主动描述因子定义与用途，辅助人工审核）；
-- ② 新 feedback 表：内测意见反馈，仅登录用户可提交（游客不可，见 06 决策日志），
--    user_id 必填；page 记录提交来源页面路径，contact 为用户自愿留的联系方式。
ALTER TABLE factor_requests ADD COLUMN IF NOT EXISTS formula TEXT;
ALTER TABLE factor_requests ADD COLUMN IF NOT EXISTS purpose TEXT;
CREATE TABLE IF NOT EXISTS feedback (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id),
    content    TEXT NOT NULL,                     -- 反馈/改进建议正文
    page       TEXT,                              -- 提交来源页面路径（可空）
    contact    TEXT,                              -- 用户自愿留的联系方式（可空）
    -- QRE-SAAS-PUBLIC-BETA-OPS（2026-10-26）：分类与处理状态（最小闭环，不建工单系统）。
    -- category=bug/experience/factor/other（提交端 allowlist，缺省 other）；
    -- status=open/doing/done/closed（管理台流转，缺省 open）。
    category   TEXT NOT NULL DEFAULT 'other',
    status     TEXT NOT NULL DEFAULT 'open',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 老库自愈（应用层 ensure 同步；app 账号非 owner 的库由 postgres apply 本文件）
ALTER TABLE feedback ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'other';
ALTER TABLE feedback ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'open';
CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback (created_at DESC);
-- postgres 建表时应用角色不是 owner：BIGSERIAL 序列权限必须显式授予。
-- 2026-10-26 生产实测：feedback_id_seq 缺 USAGE → 登录用户提交反馈 500
-- （同 share_links_id_seq 坑；feedback 特性此前未部署过 ECS，首次上线暴露）。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice')
       AND EXISTS (SELECT 1 FROM information_schema.sequences
                   WHERE sequence_schema = 'public' AND sequence_name = 'feedback_id_seq') THEN
        GRANT USAGE, SELECT ON SEQUENCE feedback_id_seq TO aguhuice;
    END IF;
END $$;

-- 经典策略公开白名单与增量日更：纳入权威 schema，避免新库依赖懒建表时序。
CREATE TABLE IF NOT EXISTS showcase (
    job_id     BIGINT PRIMARY KEY REFERENCES jobs(id),
    title      TEXT NOT NULL,
    subtitle   TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    is_active  BOOL NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS showcase_daily (
    job_id       BIGINT NOT NULL REFERENCES jobs(id),
    trade_date   DATE NOT NULL,
    daily_return DOUBLE PRECISION NOT NULL,
    equity       DOUBLE PRECISION,
    n_positions  INT,
    n_entries    INT,
    n_exits      INT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, trade_date)
);

-- QRE-SAAS-READONLY-SHARE（P1，2026-10-26）：登录用户把本人已完成结果分享为
-- 可撤销的只读链接。token 用 secrets.token_urlsafe(32)，库中只存完整
-- SHA-256(token + salt) 哈希（token_hash 64 位十六进制）；无明文/前缀/guest_key/
-- last_used 字段，明文只在创建响应出现一次。job 删除由 CASCADE 清理孤儿分享
-- （游客每日清理 jobs 时自动生效，无需改清理逻辑）。
-- 应用层按 information_schema + 进程 guard 懒自愈建表；生产发布前必须由
-- postgres 幂等 apply 本文件，避免表 owner/权限问题（同 results.result_contract）。
CREATE TABLE IF NOT EXISTS share_links (
    id         BIGSERIAL PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,                -- 完整 sha256(token+salt)，不明文
    job_id     BIGINT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    owner_id   BIGINT NOT NULL REFERENCES users(id),
    expires_at TIMESTAMPTZ,                         -- NULL=永久；仅接受 1/7/30 天或 NULL
    revoked_at TIMESTAMPTZ,                         -- 撤销后立即失效
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_share_links_job ON share_links (job_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_share_links_owner ON share_links (owner_id, created_at DESC);
-- postgres 建表时应用角色不是 owner：CRUD 与 BIGSERIAL 序列权限都必须显式授予。
-- 角色不存在于本地临时库时跳过，保证测试库可重复 apply。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON share_links TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE share_links_id_seq TO aguhuice;
    END IF;
END $$;

-- QRE-SAAS-NL-A2A3（2026-10-26）：持久限频与版本化编译缓存（两表均无序列）。
-- nl_rate_limits：PG 原子计数替代 /tmp 文件计数，跨 worker/重启可靠。
--   scope=guest_daily（游客每日 10 次，原 403/code=guest_nl_limit 不变）/
--   member_minute（会员每分钟 6 次防突发，每日仍不限，超限 429）；admin 不计数。
--   计数语义：单条 INSERT ... ON CONFLICT DO UPDATE ... WHERE hits < limit RETURNING，
--   已达上限不递增，多 worker/并发不突破。
CREATE TABLE IF NOT EXISTS nl_rate_limits (
    scope        TEXT NOT NULL,
    subject_hash TEXT NOT NULL,                  -- 不落原始 IP：guest=sha256(guest:ip:salt) 截断；member=sha256("nl:user:"+uid+salt) 截断
    window_start TIMESTAMPTZ NOT NULL,           -- guest_daily=当日零点；member_minute=当前 UTC 分钟
    hits         INT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, subject_hash, window_start)
);
-- nl_compile_cache：相同输入复用已通过校验的编译结果，命中不调用 LLM 也不占配额。
--   cache_key = sha256(规范化描述 + model + 规范化 base_url + 完整 build_system_prompt
--   哈希 + NL_COMPILER_CACHE_VERSION)，prompt 天然覆盖文案与因子目录变化，后处理
--   变化须手动 bump 版本。只存 ok=true 的完整结果（result JSONB，不写 cache_hit）；
--   失败/not_configured 不缓存；不明文存任何 API key。
CREATE TABLE IF NOT EXISTS nl_compile_cache (
    cache_key     TEXT PRIMARY KEY,
    description   TEXT NOT NULL,                 -- 规范化后的描述（展示/排查用）
    result        JSONB NOT NULL,                -- ok=true 的完整编译结果
    model         TEXT NOT NULL,
    prompt_hash   TEXT NOT NULL,                 -- 完整 system prompt 的 sha256
    cache_version TEXT NOT NULL,                 -- 编译缓存版本（后处理变化手动 bump）
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_hit_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    hit_count     INT NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_nl_compile_cache_last_hit ON nl_compile_cache (last_hit_at);
-- 同 share_links 模式：postgres 建表时应用角色不是 owner，CRUD 必须显式授予；
-- 角色不存在于本地临时库时跳过，保证测试库可重复 apply。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON nl_rate_limits TO aguhuice;
        GRANT SELECT, INSERT, UPDATE, DELETE ON nl_compile_cache TO aguhuice;
    END IF;
END $$;

-- QRE-SAAS-PUBLIC-BETA-OPS（2026-10-26）：NL 编译事件（公测运营指标数据源）。
-- 最小隐私安全事件表：只存结果元数据——成败、是否缓存命中、失败分类、主体类型，
-- 不存策略文本/描述、不存 API key、不存原始 IP。自本表上线起统计，上线前无历史
-- （管理台对应指标显示「—」，不回填、不估算）。
CREATE TABLE IF NOT EXISTS nl_compile_events (
    id          BIGSERIAL PRIMARY KEY,
    ok          BOOLEAN NOT NULL,
    cache_hit   BOOLEAN NOT NULL DEFAULT false,
    error_class TEXT,                             -- llm_error/invalid_yaml/missing_factors/not_configured；成功为 NULL
    scope       TEXT NOT NULL DEFAULT 'guest',    -- guest=游客 / member=会员 / admin=管理员
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_nl_compile_events_created ON nl_compile_events (created_at DESC);
-- postgres 建表时应用角色不是 owner：CRUD 与序列权限显式授予（角色不存在则跳过）。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON nl_compile_events TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE nl_compile_events_id_seq TO aguhuice;
    END IF;
END $$;

-- QRE-AUTH-MEMBERSHIP（A2，2026-09-27，18 号设计文档 §3）：
-- avatar_url 为 OIDC 资料同步字段；member_since/member_expire_at 为会员制预留字段
-- （收费模式未定，只入库不生效）。手机号/邮箱+密码为自建登录通道。
-- 2026-11-04：Authing 已完全移除，authing_id 一并废弃（幂等删除，兼容已建库）。
DROP INDEX IF EXISTS idx_users_authing;
ALTER TABLE users DROP COLUMN IF EXISTS authing_id;
ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS member_since TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS member_expire_at TIMESTAMPTZ;

-- QRE-AUTH-MEMBERSHIP / Casdoor 自建登录（36 号文档 §3，2026-11-04）：
-- OIDC 身份与本地用户的映射，按 (provider, sub) 唯一，是第三方身份的唯一权威；
-- users 表不再存 sub。provider 如 casdoor，sub = id_token.sub。
-- 同一自然人若在不同 provider 下登录，会产生两行 users，需人工关联。
CREATE TABLE IF NOT EXISTS auth_identities (
    id         BIGSERIAL PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider   TEXT NOT NULL,
    sub        TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (provider, sub)
);
CREATE INDEX IF NOT EXISTS idx_auth_identities_user ON auth_identities (user_id);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON auth_identities TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE auth_identities_id_seq TO aguhuice;
    END IF;
END $$;

-- QRE-SAAS-TIER-POLICIES（N1b/N1c，2026-10-03）：角色权限参数化。
-- daily_full_limit=每日全量回测次数（0=不限）；max_codes=标的数上限（0=不限）；
-- max_days=回测区间天数上限（0=不限）。阶梯留空：新增付费等级只需插新行。
CREATE TABLE IF NOT EXISTS tier_policies (
    tier             TEXT PRIMARY KEY,
    daily_full_limit INT NOT NULL,
    max_codes        INT NOT NULL DEFAULT 0,
    max_days         INT NOT NULL DEFAULT 0,
    max_factor_fields INT NOT NULL DEFAULT 20,
    max_factor_tables INT NOT NULL DEFAULT 3,
    max_compare_jobs  INT NOT NULL DEFAULT 0,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- 老库自愈（应用启动时也会幂等执行同样的 ALTER）
ALTER TABLE tier_policies ADD COLUMN IF NOT EXISTS max_factor_fields INT NOT NULL DEFAULT 20;
ALTER TABLE tier_policies ADD COLUMN IF NOT EXISTS max_factor_tables INT NOT NULL DEFAULT 3;
-- CR-2026-10-04 模块二：信号扫描开关与 watch 上限（须在 tier_policies 建表之后）
ALTER TABLE tier_policies ADD COLUMN IF NOT EXISTS scan_enabled BOOL NOT NULL DEFAULT true;
ALTER TABLE tier_policies ADD COLUMN IF NOT EXISTS max_watches INT NOT NULL DEFAULT 20;
ALTER TABLE tier_policies ADD COLUMN IF NOT EXISTS max_compare_jobs INT NOT NULL DEFAULT 0;
INSERT INTO tier_policies (tier, daily_full_limit, max_codes, max_days, max_factor_fields, max_factor_tables) VALUES
    ('guest',  1, 1, 1826, 3, 3),
    ('member', 10, 10, 3653, 3, 3),
    ('paid',   0, 0, 0, 20, 3)
ON CONFLICT (tier) DO NOTHING;
-- 2026-11-16 初版会员迁移：只替换已确认的旧默认行，保留运营自定义值。
UPDATE tier_policies SET daily_full_limit=1,max_codes=1,max_days=1826,max_factor_fields=3,updated_at=now()
WHERE tier='guest' AND daily_full_limit=1 AND max_codes=10 AND max_days=3657 AND max_factor_fields=20;
UPDATE tier_policies SET daily_full_limit=10,max_codes=10,max_days=3653,max_factor_fields=3,updated_at=now()
WHERE tier='member' AND daily_full_limit=0 AND max_codes=0 AND max_days=0 AND max_factor_fields=20;

-- AGENT-API M1（2026-11-02）：第四入口外部 AI Agent 访问令牌。
-- 设计文档 docs/superpowers/specs/2026-11-02-external-agent-api-design.md §6。
-- 明文 token 只在创建响应返回一次；库内只存 sha256("apitok:"+token+salt)，不明文、不存前缀以外的片段。
-- revoke/过期即时失效；scopes 为空数组按「无任何权限」处理（不默认放行）。
-- 该表的存在不等于接口开放：接口仍受 QRE_AGENT_API_ENABLED 开关控制（默认关）。
CREATE TABLE IF NOT EXISTS api_tokens (
    id                BIGSERIAL PRIMARY KEY,
    user_id           BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name              TEXT NOT NULL,
    prefix            TEXT NOT NULL,                  -- 展示用前 12 位，便于人工辨认
    token_hash        TEXT NOT NULL UNIQUE,           -- sha256("apitok:"+token+salt)
    scopes            TEXT[] NOT NULL DEFAULT ARRAY['jobs:submit','jobs:read','results:read','factors:read'],
    allow_full_market BOOL NOT NULL DEFAULT false,    -- 能力开关；授予后仍受会话预算约束
    daily_submit_limit INT NOT NULL DEFAULT 50,
    in_flight_limit    INT NOT NULL DEFAULT 5,
    rate_per_minute    INT NOT NULL DEFAULT 60,
    nightly_only       BOOL NOT NULL DEFAULT true,
    expires_at        TIMESTAMPTZ,                    -- NULL=永久
    revoked_at        TIMESTAMPTZ,                    -- 撤销后立即失效
    last_used_at      TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_api_tokens_user ON api_tokens (user_id, created_at DESC);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON api_tokens TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE api_tokens_id_seq TO aguhuice;
    END IF;
END $$;

-- AGENT-API M1：jobs 增加令牌/研究会话/自定义标签三列（可空，旧行不受影响）。
-- labels 由外部 agent 自定义，QRE 只存不解释（设计文档 §4.3/§6）。
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS token_id BIGINT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS research_run_id BIGINT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS labels JSONB;

-- AGENT-API M2（2026-11-02）：研究会话容器——外部 agent「定边界 → 列清单 → 记账 →
-- 提交结论」的唯一落点。boundary_text / todo / conclusion_* 一律原样存储，
-- QRE 不生成、不改写、不解释（用户边界 3：不做投资建议，只做结果聚合）。
-- status 状态机：planned → running → aggregated → concluded；archived 为 TTL 终态。
-- budget 只接受白名单键，且不得超过 agent_api.AGENT_DEFAULTS 的会话级上限。
CREATE TABLE IF NOT EXISTS research_runs (
    id               BIGSERIAL PRIMARY KEY,
    user_id          BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_id         BIGINT REFERENCES api_tokens(id) ON DELETE SET NULL,
    title            TEXT NOT NULL,
    boundary_text    TEXT,                          -- 用户与 agent 的边界确认原文
    todo             JSONB NOT NULL DEFAULT '[]'::jsonb,
    budget           JSONB NOT NULL DEFAULT '{}'::jsonb,
    status           TEXT NOT NULL DEFAULT 'planned',
    conclusion_text  TEXT,                          -- 只存不解释
    conclusion_table JSONB,                         -- 聚合表格（agent 提供，QRE 不改写）
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    concluded_at     TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_research_runs_user ON research_runs (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_research_runs_status ON research_runs (status, created_at DESC);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON research_runs TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE research_runs_id_seq TO aguhuice;
    END IF;
END $$;

-- AGENT-API M3（2026-11-03）：参数扫描（sweep）清单。grid/params/base_yaml 原样保存，
-- 便于复盘「这次扫描到底跑了什么」；job_ids 为展开后的子 job（串行入队，V1 无并发调度）。
-- 幂等：同 token 同 idempotency_key 只保留一条（部分索引，NULL 不参与）。
CREATE TABLE IF NOT EXISTS agent_sweeps (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_id        BIGINT REFERENCES api_tokens(id) ON DELETE SET NULL,
    research_run_id BIGINT REFERENCES research_runs(id) ON DELETE CASCADE,
    sweep_id_external TEXT,                          -- 展示用（agent-sweep-<id>）
    stage           TEXT NOT NULL DEFAULT 'screen',  -- screen=抽样粗筛 / confirm=短名单全量
    base_yaml       TEXT NOT NULL,
    grid            JSONB NOT NULL,
    params          JSONB NOT NULL,
    labels          JSONB,
    idempotency_key TEXT,
    job_ids         JSONB NOT NULL DEFAULT '[]'::jsonb,
    status          TEXT NOT NULL DEFAULT 'queued',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_agent_sweeps_run ON agent_sweeps (research_run_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_sweeps_token ON agent_sweeps (token_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_sweeps_idem
    ON agent_sweeps (token_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON agent_sweeps TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE agent_sweeps_id_seq TO aguhuice;
    END IF;
END $$;

-- AGENT-API M3：jobs 关联 sweep（可空，旧行不受影响）。
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS sweep_id BIGINT;

-- AGENT-API M4（2026-11-03）：令牌级每分钟限流（PG 原子计数，与 nl_rate_limits 同族）。
-- scope=agent_minute；subject_hash=sha256("agent:tid:"+tid+salt) 截断，不落原始令牌；
-- window_start=当前 UTC 分钟；已达上限不递增，多 worker/并发不突破。
CREATE TABLE IF NOT EXISTS agent_rate_limits (
    scope        TEXT NOT NULL,
    subject_hash TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    hits         INT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, subject_hash, window_start)
);
-- AGENT-API M4：最小审计事件。只记 token_id/endpoint/ok/error_class/created_at，
-- 不记策略文本、不记令牌明文、不记原始 IP（同 nl_compile_events 纪律）。
CREATE TABLE IF NOT EXISTS agent_api_events (
    id         BIGSERIAL PRIMARY KEY,
    token_id   BIGINT,
    endpoint   TEXT NOT NULL,
    ok         BOOL NOT NULL,
    error_class TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_agent_api_events_created ON agent_api_events (created_at DESC);
-- AGENT-API M4：夜间窗口——令牌提交的 job 到点才可认领（NULL=立即可认领，旧行不受影响）。
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS eligible_at TIMESTAMPTZ;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON agent_rate_limits TO aguhuice;
        GRANT SELECT, INSERT, UPDATE, DELETE ON agent_api_events TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE agent_api_events_id_seq TO aguhuice;
    END IF;
END $$;

-- QRE-AUTH-MEMBERSHIP（36 号文档 §5 步骤 4，2026-11-04）：密码登录防爆破。
-- 按 target（小写邮箱 / 手机号）维度计数，不按 IP；只作用于密码路径，验证码路径不受影响。
-- 连续失败 5 次锁 15 分钟；登录成功删除该行。应用侧另有幂等 CREATE，供老库自愈。
CREATE TABLE IF NOT EXISTS login_attempts (
    target         TEXT PRIMARY KEY,
    fail_count     INT NOT NULL DEFAULT 0,
    locked_until   TIMESTAMPTZ,
    last_failed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON login_attempts TO aguhuice;
    END IF;
END $$;

COMMIT;


-- QRE-MEMBERSHIP-SHADOW-METERING（2026-11-16）：只记录 SU，不拦截/不收费。
CREATE TABLE IF NOT EXISTS backtest_usage (
    job_id BIGINT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    user_id BIGINT,
    symbol_count INT NOT NULL,
    years DOUBLE PRECISION NOT NULL,
    factor_fields INT NOT NULL,
    factor_tables INT NOT NULL,
    trades INT NOT NULL,
    estimated_su BIGINT NOT NULL,
    actual_su BIGINT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'shadow',
    cycle_start DATE,
    cycle_end DATE,
    allowance_su BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    settled_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE backtest_usage ADD COLUMN IF NOT EXISTS cycle_start DATE;
ALTER TABLE backtest_usage ADD COLUMN IF NOT EXISTS cycle_end DATE;
ALTER TABLE backtest_usage ADD COLUMN IF NOT EXISTS allowance_su BIGINT NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_backtest_usage_user ON backtest_usage (user_id, created_at DESC);
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
    GRANT SELECT, INSERT, UPDATE, DELETE ON backtest_usage TO aguhuice;
  END IF;
END $$;


-- QRE-PAID-TIER-CYCLE-QUOTA（2026-11-16）：新档仅在管理员/订单授予后生效。
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS quota_pool TEXT;
CREATE INDEX IF NOT EXISTS idx_jobs_quota_pool ON jobs (user_id, quota_pool, created_at);
INSERT INTO tier_policies (tier,daily_full_limit,max_codes,max_days,max_factor_fields,max_factor_tables) VALUES
    ('starter',3,0,0,5,3),('advanced',10,0,0,8,3),('diamond',30,0,0,20,3)
ON CONFLICT (tier) DO NOTHING;

-- 2026-12-22 方案A：净值跟踪槽位（0=无槽位；仅首次加列时写默认值，避免覆盖运营自定义）
DO $$
DECLARE col_existed BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='tier_policies' AND column_name='max_nav_trackings'
    ) INTO col_existed;
    IF NOT col_existed THEN
        ALTER TABLE tier_policies ADD COLUMN max_nav_trackings INT NOT NULL DEFAULT 0;
        UPDATE tier_policies SET max_nav_trackings = CASE tier
            WHEN 'guest' THEN 0 WHEN 'member' THEN 1 WHEN 'paid' THEN 6
            WHEN 'starter' THEN 2 WHEN 'advanced' THEN 6 WHEN 'diamond' THEN 20 ELSE 1 END;
    END IF;
END $$;

-- 2026-12-22 方案A：用户策略净值跟踪（占槽位，不扣回测次数/SU，不进 results）
CREATE TABLE IF NOT EXISTS strategy_nav_trackings (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    strategy_id BIGINT NOT NULL REFERENCES strategies(id),
    base_job_id BIGINT NOT NULL,
    base_run_id TEXT NOT NULL,
    base_params JSONB NOT NULL DEFAULT '{}'::jsonb,
    base_yaml TEXT NOT NULL,
    yaml_sha256 TEXT NOT NULL,
    binding_version INT NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','paused')),
    freeze_date DATE,
    freeze_equity DOUBLE PRECISION,
    base_benchmark_close DOUBLE PRECISION,
    baseline_total_return DOUBLE PRECISION,
    last_trade_date DATE,
    last_equity DOUBLE PRECISION,
    last_job_id BIGINT,
    pause_reason TEXT,
    rebind_cycle_start DATE,
    rebind_count INT NOT NULL DEFAULT 0,
    rebind_limit INT NOT NULL DEFAULT 4,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE strategy_nav_trackings ADD COLUMN IF NOT EXISTS pause_reason TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS uq_nav_tracking_active_strategy
    ON strategy_nav_trackings (user_id, strategy_id) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_nav_trackings_user
    ON strategy_nav_trackings (user_id, updated_at DESC);
-- 2026-12-22 M0 只读 RC 遥测快照（模拟计量、不扣费；RC由服务端重算）
CREATE TABLE IF NOT EXISTS job_resource_metrics (
    job_id BIGINT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    user_id BIGINT,
    state TEXT NOT NULL DEFAULT 'live_estimated',
    seq BIGINT NOT NULL DEFAULT 0,
    attempt INT,
    rc_value BIGINT NOT NULL DEFAULT 0,
    raw_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON job_resource_metrics TO aguhuice;
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS strategy_nav_tracking_daily (
    tracking_id BIGINT NOT NULL REFERENCES strategy_nav_trackings(id) ON DELETE CASCADE,
    binding_version INT NOT NULL,
    trade_date DATE NOT NULL,
    equity DOUBLE PRECISION NOT NULL,
    daily_return DOUBLE PRECISION NOT NULL,
    total_return DOUBLE PRECISION NOT NULL,
    benchmark_close DOUBLE PRECISION,
    excess_return DOUBLE PRECISION,
    cash DOUBLE PRECISION,
    market_value DOUBLE PRECISION,
    n_positions INT NOT NULL DEFAULT 0,
    n_entries INT NOT NULL DEFAULT 0,
    n_exits INT NOT NULL DEFAULT 0,
    detail_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tracking_id, binding_version, trade_date)
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON strategy_nav_trackings TO aguhuice;
        GRANT SELECT, INSERT, UPDATE, DELETE ON strategy_nav_tracking_daily TO aguhuice;
        GRANT USAGE, SELECT ON SEQUENCE strategy_nav_trackings_id_seq TO aguhuice;
    END IF;
END $$;

ALTER TABLE users DROP CONSTRAINT IF EXISTS users_tier_check;
ALTER TABLE users ADD CONSTRAINT users_tier_check
CHECK (tier IN ('guest','member','paid','starter','advanced','diamond'));


-- QRE-MEMBERSHIP-SIMULATED-PAYMENT：订单与事件；真实渠道未接入。
CREATE TABLE IF NOT EXISTS membership_orders (
    id TEXT PRIMARY KEY,user_id BIGINT NOT NULL REFERENCES users(id),
    sku TEXT NOT NULL,price_cents INT NOT NULL,days INT NOT NULL,
    status TEXT NOT NULL,channel TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    paid_at TIMESTAMPTZ,fulfilled_at TIMESTAMPTZ,expires_at TIMESTAMPTZ,closed_at TIMESTAMPTZ
);
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS closed_at TIMESTAMPTZ;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS confirmed_by BIGINT REFERENCES users(id);
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS external_ref TEXT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS paid_amount_cents INT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS note TEXT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS refunded_by BIGINT REFERENCES users(id);
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS refund_note TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS idx_membership_orders_manual_ref
    ON membership_orders(external_ref) WHERE channel='manual' AND external_ref IS NOT NULL;
CREATE TABLE IF NOT EXISTS payment_events (
    id BIGSERIAL PRIMARY KEY,order_id TEXT NOT NULL REFERENCES membership_orders(id),
    event_type TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    channel_event_id TEXT,UNIQUE(order_id,event_type)
);
ALTER TABLE payment_events ADD COLUMN IF NOT EXISTS channel_event_id TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS idx_payment_events_channel_event
    ON payment_events(channel_event_id) WHERE channel_event_id IS NOT NULL;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
    GRANT SELECT,INSERT,UPDATE,DELETE ON membership_orders,payment_events TO aguhuice;
    GRANT USAGE,SELECT ON SEQUENCE payment_events_id_seq TO aguhuice;
  END IF;
END $$;


-- QRE-MEMBERSHIP-ENTITLEMENT-HISTORY：订单带来的权益历史与退款撤销。
CREATE TABLE IF NOT EXISTS payment_reconciliation_issues (
    id BIGSERIAL PRIMARY KEY,order_id TEXT NOT NULL REFERENCES membership_orders(id),
    issue_type TEXT NOT NULL,detail TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,UNIQUE(order_id,issue_type)
);
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
    GRANT SELECT,INSERT,UPDATE,DELETE ON payment_reconciliation_issues TO aguhuice;
    GRANT USAGE,SELECT ON SEQUENCE payment_reconciliation_issues_id_seq TO aguhuice;
  END IF;
END $$;

CREATE TABLE IF NOT EXISTS membership_entitlements (
    id BIGSERIAL PRIMARY KEY,order_id TEXT NOT NULL REFERENCES membership_orders(id),
    user_id BIGINT NOT NULL REFERENCES users(id),tier TEXT NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL,ends_at TIMESTAMPTZ,
    status TEXT NOT NULL,revoked_at TIMESTAMPTZ,revoke_reason TEXT,
    consumed_at TIMESTAMPTZ,consumed_job_id BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),UNIQUE(order_id)
);
ALTER TABLE membership_entitlements ALTER COLUMN ends_at DROP NOT NULL;
ALTER TABLE membership_entitlements ADD COLUMN IF NOT EXISTS consumed_at TIMESTAMPTZ;
ALTER TABLE membership_entitlements ADD COLUMN IF NOT EXISTS consumed_job_id BIGINT;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
    GRANT SELECT,INSERT,UPDATE,DELETE ON membership_entitlements TO aguhuice;
    GRANT USAGE,SELECT ON SEQUENCE membership_entitlements_id_seq TO aguhuice;
  END IF;
END $$;


-- QRE-FREE-USER-LAUNCH-NOTICE：会员上线通知，复用登录账号。
CREATE TABLE IF NOT EXISTS feature_subscriptions (
    id BIGSERIAL PRIMARY KEY,user_id BIGINT NOT NULL REFERENCES users(id),
    feature TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(user_id,feature)
);
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
    GRANT SELECT,INSERT,UPDATE,DELETE ON feature_subscriptions TO aguhuice;
    GRANT USAGE,SELECT ON SEQUENCE feature_subscriptions_id_seq TO aguhuice;
  END IF;
END $$;

-- QRE-PAID-BETA-PURCHASE（2026-12-16）：协议留痕与真实退款，全量退款成功才撤销权益。
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS terms_version TEXT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS accepted_terms_at TIMESTAMPTZ;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS payment_code_url TEXT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS payer_ref TEXT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS payer_note TEXT;
ALTER TABLE membership_orders ADD COLUMN IF NOT EXISTS review_submitted_at TIMESTAMPTZ;
CREATE TABLE IF NOT EXISTS refunds (
    id TEXT PRIMARY KEY,order_id TEXT NOT NULL UNIQUE REFERENCES membership_orders(id),
    channel_refund_id TEXT,amount_cents INT NOT NULL,status TEXT NOT NULL,
    reason TEXT NOT NULL,created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
    GRANT SELECT,INSERT,UPDATE,DELETE ON refunds TO aguhuice;
  END IF;
END $$;

-- QRE-SMOKE-USER-CONFIRMATION（2026-12-16）：保存原策略/完整参数，批准后同源建full。
CREATE TABLE IF NOT EXISTS smoke_reviews (
    job_id BIGINT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'pending',
    strategy_sha256 TEXT NOT NULL,
    full_params JSONB NOT NULL,
    full_job_id BIGINT REFERENCES jobs(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_smoke_reviews_user_status ON smoke_reviews(user_id,status);
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
    GRANT SELECT,INSERT,UPDATE,DELETE ON smoke_reviews TO aguhuice;
  END IF;
END $$;

-- CR-2026-12-23 市场看板轻量快照（本机日更后推送，公网只读；无敏感数据）
CREATE TABLE IF NOT EXISTS market_board_snapshots (
    board         TEXT PRIMARY KEY,
    source_date   TEXT NOT NULL,
    payload       JSONB NOT NULL,
    pushed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE ON market_board_snapshots TO aguhuice;
        GRANT SELECT ON tier_policies TO aguhuice;
    END IF;
END $$;

-- CR-2026-12-24 板块成员明细快照（点击展开/独立详情页只读）
CREATE TABLE IF NOT EXISTS market_board_items (
    item_type   TEXT NOT NULL,
    item_key    TEXT NOT NULL,
    trade_date  TEXT NOT NULL,
    payload     JSONB NOT NULL,
    pushed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (item_type, item_key)
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aguhuice') THEN
        GRANT SELECT, INSERT, UPDATE ON market_board_items TO aguhuice;
    END IF;
END $$;
