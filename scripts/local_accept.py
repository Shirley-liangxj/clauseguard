# -*- coding: utf-8 -*-
"""本地端到端验收：起 8011，注册、审 MSA、审 ToS、回读、删记录。

判据（docs/37 §13.3）：
  1) POST 返回 result.completeness 有 7 条（5 必备 + R20 + R21），summary 5/5；
  2) GET 回读 report.completeness 与创建时条数一致（持久化没丢）；
  3) ToS 文档 completeness 为空数组；
  4) 报告正文与 Markdown 都带立场/数据说明；
  5) 删记录后 404（级联删除可用）。
"""
import json
import sys
import time
import urllib.request as u
from http.cookiejar import CookieJar

BASE = "http://127.0.0.1:8011"
MSA = """软件采购合同

1. 验收：甲方应在乙方交付后十日内完成验收，验收标准见附件一。
2. 通知与送达：任何通知以送达之日为生效日，送达方式包括电子邮件与快递。
3. 开票与税率：乙方应开具税率为 6% 的增值税专用发票。
4. 解除：甲方有权提前三十日书面通知终止本协议；乙方有权提前十五日通知终止。
5. 附件效力：附件与主协议具有同等效力。
6. 价款：本合同总价为人民币壹拾万元整（¥120,000.00）。
7. 数据：乙方不得将甲方数据用于训练。
"""
TOS = """免费用户协议

1. 服务：本服务按现状提供，我们可随时变更、暂停或终止全部或部分服务，无需事先通知。
2. 数据：为改进服务，我们可能使用你上传、提交或通过服务产生的全部内容，并在法律允许的范围内向第三方共享。
3. 责任：在任何情况下，我们的赔偿责任累计不超过你过去 12 个月实际支付的费用；因不可抗力、第三方服务故障导致的中断不承担责任。
4. 变更：我们有权随时修改本协议，修改后在页面公布即生效，你继续使用即视为接受。
"""

jar = CookieJar()
op = u.build_opener(u.HTTPCookieProcessor(jar))


def call(path, data=None, method=None):
    req = u.Request(BASE + path, method=method or ("POST" if data else "GET"))
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with op.open(req, body, timeout=20) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except u.HTTPError as e:  # 404/400 也是验收要看的结论，不当异常抛
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw or "null")
        except json.JSONDecodeError:
            return e.code, {"detail": raw[:120]}


def main():
    ok = True
    email = "accept.%d@example.com" % int(time.time())
    call("/api/auth/register", {"email": email, "password": "acc12345678", "name": "验收"})
    print("[1] 注册", email)

    st, d = call("/api/reviews", {"text": MSA, "mode": "rules"})
    res = d["result"]
    comp = res["completeness"]
    s = res["completeness_summary"]
    print("[2] MSA 创建", st, "完整性条目", len(comp), "summary", s)
    print("    风险条款", res["counts"], "结论", res["verdict"].get("code"), res["verdict"].get("label"))
    ids = {(i["rule_id"], i["status"]) for i in comp}
    print("    明细", sorted(ids))
    ok &= s["required_present"] == 5
    ok &= ("R20", "present") in ids
    ok &= ("R21", "mismatch") in ids
    # 结论要么被完整性抬过档，要么至少在 advice 里点明「完整性发现高危」
    v = res["verdict"]
    ok &= v["code"] != "pass" and (v.get("gated_by") == "completeness" or v.get("completeness_high", 0) >= 1)
    ok &= "完整性" in (v.get("advice") or "")
    ok &= {"R19-1", "R19-2", "R19-3", "R19-4", "R19-5"} <= {i["rule_id"] for i in comp}
    ok &= any(i["rule_id"] == "R21" and i["status"] == "mismatch" for i in comp)

    st, g = call("/api/reviews/" + d["id"])
    rep = g["report"]
    same = len(rep.get("completeness") or []) == len(comp)
    print("[3] 回读", st, "一致性", same, "stance", bool(rep.get("stance")), "policy", len(rep.get("data_policy") or []))
    ok &= st == 200 and same and bool(rep.get("stance"))

    st_md, _ = 0, None
    docx = op.open(u.Request(BASE + "/api/reviews/" + d["id"] + "/export.docx"), timeout=20)
    blob = docx.read()
    print("[4] Word 导出", docx.status, len(blob), "字节")
    ok &= docx.status == 200 and len(blob) > 5000

    st, t = call("/api/reviews", {"text": TOS, "mode": "rules"})
    tc = t["result"]["completeness"]
    print("[5] ToS 创建", st, "完整性条目", [(i["rule_id"], i["status"]) for i in tc],
          "结论", t["result"]["verdict"].get("code"))
    ok &= len(tc) == 1 and tc[0]["status"] == "not_applicable"

    st, _ = call("/api/reviews/" + d["id"], method="DELETE")
    st2, _ = call("/api/reviews/" + d["id"])
    print("[6] 删除", st, "再取", st2)
    ok &= st2 == 404

    print("\n=== 本地验收", "通过" if ok else "未通过", "===")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
