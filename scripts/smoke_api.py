# -*- coding: utf-8 -*-
"""API 冒烟验证：注册→提交样例审查→核对报告→处置→导出。
在服务器上跑：CG_BASE=http://127.0.0.1:8000 python3 /tmp/smoke_api.py
对齐真实接口：审查同步完成；报告在 r['report'] + r['items']；
处置 PUT /api/reviews/{rid}/items/{rule_id}/status；导出 /export.docx；邮件为纯前端生成。
"""
import json
import sys
import time
import urllib.request

import os
BASE = os.environ.get("CG_BASE", "http://127.0.0.1:9000")
MARK = "smoke" + str(int(time.time()))


def req(path, method="GET", body=None, cookie=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    if cookie:
        r.add_header("Cookie", cookie)
    try:
        resp = urllib.request.urlopen(r, timeout=180)
        raw = resp.read()
        ctype = resp.headers.get("Content-Type", "")
        return resp.status, resp.headers.get("Set-Cookie", ""), raw, ctype
    except urllib.error.HTTPError as e:
        return e.code, "", e.read().decode("utf-8", "replace")[:300].encode(), ""


def ok(name, cond, extra=""):
    print(("[OK ] " if cond else "[FAIL] ") + name + (f"  {extra}" if extra else ""))
    if not cond:
        FAILS[0] += 1
    return bool(cond)


FAILS = [0]


def jload(raw):
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return {}


def main():
    email = f"{MARK}@t.cn"
    s, setc, raw, _ = req("/api/auth/register", "POST", {
        "email": email, "password": "Passw0rd!", "name": "冒烟", "company": "测试公司"})
    cookie = setc.split(";")[0] if setc else ""
    ok("注册登录", s == 200 and cookie, f"{s}")

    s, _, raw, _ = req("/api/samples", cookie=cookie)
    samples = jload(raw).get("samples", [])
    ok("样例列表", s == 200 and samples, f"{len(samples)} 个")
    sid = next((x["id"] for x in samples if "asana" in str(x.get("id", ""))), samples[0]["id"] if samples else None)

    # 快速模式
    s, _, raw, _ = req("/api/reviews", "POST", {"source": "sample", "sample_id": sid, "refine": False}, cookie)
    r1 = jload(raw)
    rid1 = r1.get("id") if s == 200 else None
    ok("提交审查(快速)", s == 200 and rid1, f"{s}")

    s, _, raw, _ = req(f"/api/reviews/{rid1}", cookie=cookie)
    r = jload(raw)
    items = r.get("items", [])
    report = r.get("report", {}) or {}
    ok("审查完成(无轮询,同步)", s == 200 and (items or report), f"items={len(items)}")
    ok("命中>0", len(items) > 0, f"{len(items)} 条")
    if items:
        it = items[0]
        ok("含规则ID", bool(it.get("rule_id")), str(it.get("rule_id")))
        ok("含原文引用", bool(it.get("quote")), str(it.get("quote", ""))[:40])
        ok("含分层", bool(it.get("layer")), str(it.get("layer")))
        ok("含建议", bool(it.get("suggestion")), str(it.get("suggestion", ""))[:40])
        # 处置：采纳 → flagged/accepted 验证
        rid0 = it["rule_id"]
        s, _, raw, _ = req(f"/api/reviews/{rid1}/items/{rid0}/status", "PUT", {"status": "accepted"}, cookie)
        ok("处置=采纳", s == 200, f"{s} {raw[:60]!r}")
        s, _, raw, _ = req(f"/api/reviews/{rid1}/items/{rid0}/status", "PUT", {"status": "dismissed"}, cookie)
        ok("处置=标误报(自动沉淀badcase)", s == 200, f"{s}")
        s, _, raw, _ = req("/api/badcases", cookie=cookie)
        bcs = jload(raw).get("badcases", [])
        ok("badcase 已沉淀", any(b.get("rule_id") == rid0 for b in bcs), f"共{len(bcs)}条")
    ok("报告有结论", bool(report.get("verdict") or r.get("verdict")), str(report.get("verdict", r.get("verdict", ""))))
    ok("报告有风险分", isinstance(r.get("risk_score"), (int, float)), str(r.get("risk_score")))

    # 标准模式（模型精修）——修好的核心路径
    s, _, raw, _ = req("/api/reviews", "POST", {"source": "sample", "sample_id": sid, "refine": True}, cookie)
    r2 = jload(raw)
    rid2 = r2.get("id") if s == 200 else None
    ok("提交审查(标准精修)", s == 200 and rid2, f"{s} {r2 if s != 200 else ''}")
    if rid2:
        s, _, raw, _ = req(f"/api/reviews/{rid2}", cookie=cookie)
        rr = jload(raw)
        ok("精修报告出结果", s == 200 and rr.get("items"), f"items={len(rr.get('items', []))}")
        ok("精修模式标记", rr.get("mode") in ("llm", "hybrid", "refine", "standard"), str(rr.get("mode")))

    # 导出 Word
    s, _, raw, ctype = req(f"/api/reviews/{rid1}/export.docx", cookie=cookie)
    ok("导出 Word", s == 200 and "wordprocessingml" in ctype, f"{s} {ctype[:50]} bytes={len(raw)}")

    print("\n结果:", "PASS" if FAILS[0] == 0 else f"{FAILS[0]} FAIL")
    return 0 if FAILS[0] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
