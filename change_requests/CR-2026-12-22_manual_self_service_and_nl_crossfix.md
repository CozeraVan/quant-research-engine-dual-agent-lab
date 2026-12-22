# CR-2026-12-22：个人收款自助下单→9090核对闭环 + NL注册表唯一跨表自动纠错

用户指令：「批准都做」（对应个人收款 manual 自助下单闭环与 NL macds 类缺列预检）。不发真实支付、不改商品价格、默认配置保持关闭。

## 1. 个人收款 manual 自助闭环
- **默认安全**：`QRE_MANUAL_PAYMENT_ENABLED` 默认 `'0'`（关闭时行为与现有完全一致：无 Native 且 simulator 关闭仍返回 503 `payment_channel_unavailable`）。`QRE_MANUAL_PAYMENT_QR_URL` 配置收款码图片 URL（拒绝空或 `javascript:` 等危险 scheme）。仍受 `QRE_PAYMENT_ENABLED=1` 与 `QRE_PAYMENT_ALLOWED_USER_IDS` 灰度白名单约束。
- **新列（postgres 应用 DDL）**：`membership_orders` 增可空 `payer_ref TEXT`、`payer_note TEXT`、`review_submitted_at TIMESTAMPTZ`。状态仍复用 `pending/paid/fulfilled/expired/closed`，不加新枚举；用 `review_submitted_at` 区分“待扫码支付”与“已提交付款信息待核对”。`ensure_payment_tables` 保持 non-owner 早退逻辑不动（应用角色不 ALTER 表）。
- **下单**：`create_order` 在无 Native 且 manual 开启（或客户端显式 `channel='manual'` 且开关开启）时建 `channel='manual'` 的 pending 单；若 manual 开关开但 QR URL 未配，fail-closed 503 `manual_qr_unconfigured`（不建无法付款的单）。同用户同 sku 已有未过期 pending manual 单时复用，不刷重复待核对单。返回 `manual_pay`（qr_url、金额、订单尾8位参考提示、是否已交凭证、payer_ref/note）。
- **TTL 保护**：`manual-proof`（`POST /api/saas/membership/orders/<id>/manual-proof`，本人订单，payer_ref 4–128 字符必填、payer_note ≤500）置 `review_submitted_at=now()` 并延长 `expires_at` 至至少 72h；`expire_due_orders` 排除 `review_submitted_at IS NOT NULL` 的 manual pending 单（避免管理员隔夜核对前被自动过期）。
- **9090 核对**：`GET /api/saas/console/payments/manual-review`（admin）返回待处理 manual pending 列表与 `config`（manual开关/QR配置/支付总开关布尔，同源展示）。`manual-confirm`（body `paid_amount_cents` 必须严格等于订单金额、`external_ref` 1–128）先查 `external_ref` 未被他单占用（一转账一订单，防撞库重复入账）→ 置 `status='paid'` 写 `confirmed_by/paid_at/paid_amount_cents` → 同事务调现有 `fulfill_order`（幂等发权益）；重单幂等返回，非 pending 不可确认，ValueError 整体回滚返回 409。`manual-reject` 将 pending manual 单置 `closed` 并留事件。
- **前端**：`membership.html` 弹窗增加 `#manual-pay-box`（收款码图、金额、尾号提示、payer_ref/payer_note 输入与提交按钮），轮询复用原 3s 循环自动在 `fulfilled` 时完成权益生效；订单列表状态显示 `待核对到账`/`待扫码支付`；`resumePendingOrder` 支持 manual。`console.html` 人工履约卡新增「待核对队列」子表（payer_ref/note、预填金额的实付分输入、收款参考号输入、确认与驳回按钮）与开关状态徽标（tip-trigger，无灰字备注）。

## 2. NL 注册表唯一跨表自动纠错
- 根因：`correct_factor_fields` 中同表非空但列不在本表时，注册表虽唯一解析到别的标准因子表（如 `trend_close.macds_12_26_9` → `momentum_close.macds_12_26_9`），只放入 `suggestions` 不改写，导致 macds 类仍需人工改。
- 最小修复：当 `registry['column']` 为 None 且 `registry['candidates']` **恰好 1 个**、格式为 `factors.<表>.<列>`，且 `column_lookup(目标表)` 确认包含目标列时，跨表改写为该 canonical，记 `via='registry_cross_table'`（与现有跨表记录结构一致，`factor_existence_issues` 的 `auto_fix` 同步给出正确全限定名）。多候选歧义或目标表查无该列仍不改写。不顺手做泛化模糊跨表猜测。
