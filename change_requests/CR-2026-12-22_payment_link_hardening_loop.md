# CR-2026-12-22：收款链路模拟器隔离与购买→回测回跳闭环（代码推进）

用户指令：「commit and push，收款环节还没搞定，请你先进行代码上的推进」（承接已推送的 `a92b23a`）。仍不开启生产收款开关、不改价格、不发真实支付。

## S1 模拟接口严格渠道隔离与 9090 核对体验
- 现状漏洞：`simulate-pay` / `simulate-refund` 只检查 `SAAS_PAYMENT_SIMULATOR` 标志，不检查订单 `channel`，若模拟器开启，pending 的 `manual` 单可被模拟接口绕过管理员直接履约，已履约 manual 单也可被模拟退款撤销；前端对 manual fulfilled 单也错误地拼 `/simulate-refund`。
- 修复：后端在原有 status 校验（保留过期/关闭单 409 原行为）之后、写库履约/退款之前强制禁止 `channel == 'manual'` 走模拟支付/模拟退款（403；保留原有 expired/closed 409 行为），而 `native` 在 simulator 开启的既有测试约定中允许代付以简化退款测试（生产 `SAAS_PAYMENT_SIMULATOR` 默认 False 已拦死模拟入口）。
- `membership.html`：manual fulfilled 订单退款按钮 `data-order-action='manual-refund-hint'`，点击提示联系管理员并提供订单号，不再调模拟退款；`orderActions` 按 channel 区分（native 走 `/refund`、simulator 走 `/simulate-refund`）。
- `console.html` 9090 待核对队列：`.mr-ref` 预填用户已提交的 `payer_ref`（跨单查重保护仍在，管理员少敲一遍单号），行内突出订单尾 8 位 `reference_hint` 便于核对转账备注。

## S2 配额用尽→购买单次/会员→回跳原页闭环
- `app.py` 配额不足 403 响应增加机器可读 `code`：`quota_exceeded`（次数用尽，含游客与登录）与 `scope_limit`（范围超限，`single_full` 权益可豁免）；`status_code=403` 与 `error` 文案不变。
- `new.html`：`createJob` 抛出的 Error 附 `status/code`；`pipeFailAt(i,msg,purchaseHint)` 新增可选第3参（默认不传输出与旧版完全一致），当 `e.code` 为 `quota_exceeded` 或 `scope_limit` 时在失败框内追加固定安全链接：`购买单次全期全量（9.9元）`（`/saas/membership?sku=single_full&next=/saas/new`）与 `查看会员套餐`（`/saas/membership`）。
- `membership.html`：支持 URL 参数 `?sku=<sku>&next=<path>`。`purchaseReturnUrl` 经 `safePurchaseNext` 白名单过滤（只允许 `/saas/` 开头、非 `//` 且不含反斜杠，否则回退 `/saas/new`，防开放重定向）；`completePaymentOrder()` 把「开始回测」按钮 href 设为该安全路径。加载 products 后仅执行一次 `autoOpenPurchaseFromQuery`：若指定 `sku` 存在且 `can_purchase` 则点击对应购买按钮弹出协议确认框（仍需用户手动勾协议、手动创建，绝不自动建单扣费）；若不可购买只更新状态文案并滚动到套餐表，不弹窗。
