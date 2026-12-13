"""需求证据扫描：可复现地收集"这个需求有人在做/有人在喊"的公开信号。

只做三件事，全部走 GitHub 公开 API（无 token，未登录，约 10 次/分钟）：

1. 供给侧：`contract review` 相关仓库数量与头部项目（有多少人在做这件事）
2. 实时痛点：issue 里提到具体痛苦（自动续约、DPA、供应商合同）的条目
3. 竞品线索：法务 skill / agent 类项目的 star 分布

输出 `data/demand/scan-<时间>.json` 与一份可粘贴的 markdown 摘要。
这些数字只能证明"公开可见的活动量"，**不能**推出市场规模、采用率或付费意愿。
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

UA = {"User-Agent": "clauseguard-demand-scan", "Accept": "application/vnd.github+json"}

REPO_QUERIES = [
    "contract review",
    "contract review agent",
    "legal contract analysis",
    "合同审查",
]

ISSUE_QUERIES = [
    "auto-renewal contract review type:issue",
    "DPA vendor agreement review type:issue",
    "procurement contract redline type:issue",
]


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _search(kind: str, q: str, per_page: int = 8) -> dict:
    url = ("https://api.github.com/search/%s?q=%s&sort=stars&per_page=%d"
           % (kind, urllib.parse.quote(q), per_page))
    try:
        return _get(url)
    except Exception as e:  # 网络/限流都要如实记下来，不能静默
        return {"error": "%s: %s" % (type(e).__name__, e)}


def scan() -> dict:
    out = {"scanned_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "repos": [], "issues": []}
    for q in REPO_QUERIES:
        j = _search("repositories", q)
        out["repos"].append({
            "query": q,
            "total": j.get("total_count"),
            "error": j.get("error"),
            "top": [{"name": i["full_name"], "stars": i["stargazers_count"],
                     "lang": i.get("language"), "url": i["html_url"]}
                    for i in (j.get("items") or [])],
        })
        time.sleep(2.5)
    for q in ISSUE_QUERIES:
        j = _search("issues", q, per_page=5)
        out["issues"].append({
            "query": q,
            "total": j.get("total_count"),
            "error": j.get("error"),
            "top": [{"title": i["title"], "url": i["html_url"]}
                    for i in (j.get("items") or [])],
        })
        time.sleep(2.5)
    return out


def to_markdown(data: dict) -> str:
    lines = ["# 需求证据扫描（%s）" % data["scanned_at"], "",
             "> 只证明公开活动量，不证明市场规模/采用率/付费意愿。", "",
             "## 供给侧：有多少仓库在做", ""]
    for r in data["repos"]:
        if r["error"]:
            lines.append("- `%s`：**抓取失败**（%s）" % (r["query"], r["error"]))
            continue
        lines.append("- `%s`：**%s** 个仓库；头部 %s" % (
            r["query"], r["total"],
            "、".join("%s ★%s" % (t["name"], t["stars"]) for t in r["top"][:4])))
    lines += ["", "## 实时痛点：issue 里在喊什么", ""]
    for r in data["issues"]:
        if r["error"]:
            lines.append("- `%s`：**抓取失败**（%s）" % (r["query"], r["error"]))
            continue
        lines.append("- `%s`：**%s** 条" % (r["query"], r["total"]))
        for t in r["top"][:3]:
            lines.append("  - %s" % t["title"])
    return "\n".join(lines) + "\n"


def main() -> int:
    import os
    data = scan()
    os.makedirs("data/demand", exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    path = "data/demand/scan-%s.json" % stamp
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    print(to_markdown(data))
    print("已写入 %s" % path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
