#!/usr/bin/env python3
"""注册canonical因子的固定池训练/时间外研究统一入口。

参数与alpha191_campaign.py一致；--factors接受alpha001…alpha191或完整
canonical（如factors.stock_daily_momentum_close.alpha_125d_000300）。
"""

from alpha191_campaign import main


if __name__ == "__main__":
    raise SystemExit(main())
