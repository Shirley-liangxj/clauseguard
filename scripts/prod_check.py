"""面试前 30 秒自检：公网那个地址，是不是和本地代码一个版本。

背景：本地改好了、忘了重新部署，是最容易发生也最难自己发现的一类事故——
本地截图一切正常，面试官打开公网链接看到的却是旧数字（甚至没有免责声明）。

用法：
    python scripts/prod_check.py                       # 默认查配置里的地址
    python scripts/prod_check.py --url http://x.y/z    # 指定地址

只发 GET，不登录、不上传、不写任何东西。退出码 0 = 一致；1 = 有不一致项。
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request

DEFAULT_URL = "http://47.116.143.103/clauseguard"

# 本地改完就必须出现在线上的东西（字符串要和代码/文案保持一致）
REQUIRED_IN_LANDING = [
    "精确率",              # 65% -> 100% 是精确率，不是召回率
    "13 条人工自标注",      # 2 份合同 13 条标注，不是 13 份合同
    "不构成法律意见",        # 页脚免责
]
FORBIDDEN_IN_LANDING = ["13 份人工标注", "精修后条款召回率", "≈19s"]
REQUIRED_IN_APP_JS = ["不构成法律意见"]  # 报告页免责声明（d8ac39c 起）


def get(url: str, timeout: float = 10.0) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "clauseguard-prod-check/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # Windows 管道下打 ❌ 会崩
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--timeout", type=float, default=10.0)
    args = ap.parse_args()
    base = args.url.rstrip("/")

    rows: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        rows.append((name, ok, detail))
        print(f"  {'✅' if ok else '❌'} {name}：{detail}")

    try:
        _, health = get(base + "/api/health", args.timeout)
        ok = '"ok":true' in health.replace(" ", "")
        n = ""
        try:
            n = str(json.loads(health).get("rules"))
        except Exception:
            pass
        add("服务在线", ok, f"rules={n}" if n else health[:60])
        add("规则数 18", n == "18", n or "未取到")
    except Exception as e:  # 连不上就是最严重的不一致
        add("服务在线", False, f"{type(e).__name__}: {e}")
        print("\n结论：公网地址打不开，先别把链接发出去。")
        return 1

    try:
        _, landing = get(base + "/", args.timeout)
        miss = [s for s in REQUIRED_IN_LANDING if s not in landing]
        stale = [s for s in FORBIDDEN_IN_LANDING if s in landing]
        add("落地页是新版本", not miss and not stale,
            ("缺：" + "、".join(miss) if miss else "") + ("；残留旧文案：" + "、".join(stale) if stale else "")
            or "三项新口径都在，旧文案已无")
    except Exception as e:
        add("落地页是新版本", False, f"{type(e).__name__}: {e}")

    try:
        _, appjs = get(base + "/static/js/app.js", args.timeout)
        miss = [s for s in REQUIRED_IN_APP_JS if s not in appjs]
        add("报告页带免责声明", not miss, "缺：" + "、".join(miss) if miss else "已带")
    except Exception as e:
        add("报告页带免责声明", False, f"{type(e).__name__}: {e}")

    failed = [r for r in rows if not r[1]]
    print()
    if failed:
        print(f"结论：有 {len(failed)} 项不一致——本地改了但线上还是旧的，先去重新部署，再把链接发人。")
        print("（部署：python scripts/deploy_aliyun.py，需要 CG_HOST/CG_USER/CG_PASS 三个环境变量）")
        return 1
    print("结论：线上与本地一致，可以发链接。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
