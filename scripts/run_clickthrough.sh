#!/bin/bash
# 全流程点击走查（需要宽松沙箱：Playwright 要启动 Chrome 子进程）
cd /d/clauseguard || exit 1
python scripts/clickthrough.py 2>&1 | tail -30
