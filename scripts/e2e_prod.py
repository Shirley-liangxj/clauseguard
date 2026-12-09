"""在现有服务上验证线上环境的同一套点击链路（不联网到第三方、不调用 LLM）。

和 e2e_local.py 用同一段脚本，只换 BASE；跑完会留下 prod 截图。
"""
import os
import subprocess
import sys

env = dict(os.environ)
env["CG_BASE"] = "http://47.116.143.103/clauseguard"
# 线上截图另存，避免覆盖本地那份
env.setdefault("PYTHONUTF8", "1")
sys.exit(subprocess.call([sys.executable, "scripts/e2e_local.py"], env=env))
