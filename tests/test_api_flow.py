"""接口级端到端测试：注册 → 审查 → 报告 → 改判 → 导出 Word。

为什么要有这个：`tests/` 里其它文件都是纯函数单测，证明不了"用户点下去真的有东西出来"。
浏览器级 E2E 在这台机器的沙箱里跑不了（Playwright 无法 spawn node driver，WinError 5），
所以退一层用 FastAPI TestClient 把整条接口链路跑通——不启服务、不联网、不碰用户的
`data/clauseguard.db`（测试自己用 `data/tmp/_api_test.db`）。

顺带守一个曾经的静默 bug：Word 导出的风险等级列曾经整列空白（`mid` vs `medium`）。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TEST_DB = ROOT / "data" / "tmp" / "_api_test.db"

store.DB_PATH = TEST_DB  # 必须在 import web.app 之前替换，app 里用的是同一个 store 模块
store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
store.init_db()  # 单独跑本文件时也要建表

from fastapi.testclient import TestClient  # noqa: E402

import web.app as webapp  # noqa: E402

client = TestClient(webapp.app)

def setUpModule():
    """discover 时多个测试模块会改同一个 store.DB_PATH，按模块顺序互相覆盖；
    这里在真正跑用例前重新指回自己的库，避免"单独跑过、一起跑挂"。"""
    store.DB_PATH = ROOT / "data" / "tmp" / "_api_test.db"
    store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    store.init_db()


TOS = "asana-terms"        # 用户条款 → 应该被判"无法给出签署结论"
AGREEMENT = "zoom-terms"   # 客户协议 → 应该给出真实结论


class RegisterSwitchTest(unittest.TestCase):
    """公网 demo 的注册闸门：CG_ALLOW_REGISTER=0 时必须拒绝自助注册。

    背景：线上挂的是真 key，且全站无限流——注册口一开，任何人注册就能烧额度。
    """

    def test_closed_register_returns_403(self):
        import os

        old = os.environ.get("CG_ALLOW_REGISTER")
        os.environ["CG_ALLOW_REGISTER"] = "0"
        try:
            r = client.post("/api/auth/register", json={
                "email": "blocked@example.com", "password": "Passw0rd!123",
                "name": "被挡", "company": "某公司", "role": "采购",
            })
        finally:
            if old is None:
                os.environ.pop("CG_ALLOW_REGISTER", None)
            else:
                os.environ["CG_ALLOW_REGISTER"] = old
        self.assertEqual(r.status_code, 403)
        self.assertIn("不开放自助注册", r.text)

    def test_default_stays_open_for_dev(self):
        """默认不设环境变量时保持开放，否则本地开发和测试全断。"""
        import os

        os.environ.pop("CG_ALLOW_REGISTER", None)
        r = client.post("/api/auth/register", json={
            "email": "dev-open@example.com", "password": "Passw0rd!123",
            "name": "本地", "company": "某公司", "role": "采购",
        })
        self.assertIn(r.status_code, (200, 400))  # 400 = 账号已存在，也算闸门是开的


class ApiFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_DB.parent.mkdir(parents=True, exist_ok=True)
        TEST_DB.unlink(missing_ok=True)
        store.init_db()
        r = client.post("/api/auth/register", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
            "name": "测试PM", "company": "示例公司", "role": "采购",
        })
        assert r.status_code == 200, r.text

    def test_health(self):
        d = client.get("/api/health").json()
        self.assertTrue(d["ok"])
        self.assertEqual(d["rules"], 18)

    def test_samples_available(self):
        ids = [s["id"] for s in client.get("/api/samples").json()["samples"]]
        self.assertIn(AGREEMENT, ids)
        self.assertIn(TOS, ids)

    def test_create_review_fast_mode_then_read_back(self):
        """refine=False 走纯规则档：不联网，也应产出结论、候选与被删清单。"""
        r = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        rid = body["id"]
        res = body["result"]

        self.assertFalse(res["used_llm"])
        self.assertEqual(res["dropped"], [])
        self.assertGreater(len(res["findings"]), 5, "样例合同应命中多条候选")
        self.assertIn(res["verdict"]["code"], {"reject", "negotiate", "caution", "pass"})
        self.assertIn("不构成法律意见", res["disclaimer"], "结论页必须带免责声明")

        # 落库后按 id 取回，数据和接口返回一致
        got = client.get(f"/api/reviews/{rid}").json()
        self.assertEqual(got["id"], rid)
        self.assertEqual(len([i for i in got["items"]]), len(res["findings"]))

    def test_get_returns_same_shape_as_post(self):
        """T-13：GET 与 POST 的 result 形状必须同名同义，且 report 带 dropped_count。"""
        r = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False})
        self.assertEqual(r.status_code, 200, r.text)
        created = r.json()
        rid, posted = created["id"], created["result"]

        got = client.get(f"/api/reviews/{rid}").json()
        self.assertIn("result", got, "GET 必须带 result，避免同一资源两种形状")
        self.assertIn("report", got, "老的 report 字段保留，不能破坏既有前端")

        for key in ("doc_type", "risk_score", "counts", "findings", "dropped", "total", "used_llm"):
            self.assertIn(key, got["result"], f"GET.result 缺 {key}")
        self.assertEqual(len(got["result"]["findings"]), len(posted["findings"]))
        self.assertEqual(got["result"]["risk_score"], posted["risk_score"])

        dropped = [i for i in got["items"] if i.get("kept") is False]
        self.assertEqual(got["report"]["dropped_count"], len(dropped))
        self.assertEqual(len(got["result"]["findings"]), len([i for i in got["items"] if i.get("kept") is not False]))

    def test_verdict_is_insufficient_for_tos(self):
        """文档类型闸门：ToS 不能给签署建议，但条款画像要保留。"""
        r = client.post("/api/reviews", json={"sample_id": TOS, "refine": False})
        self.assertEqual(r.status_code, 200, r.text)
        res = r.json()["result"]
        self.assertEqual(res["verdict"]["code"], "insufficient")
        self.assertGreater(res["total"], 0)

    def test_status_update_persists(self):
        """用户改判（采纳/存疑）必须落库，否则刷新就丢——这是 E2E 最容易假过的地方。"""
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        rule_id = client.get(f"/api/reviews/{rid}").json()["items"][0]["rule_id"]
        r = client.put(f"/api/reviews/{rid}/items/{rule_id}/status", json={"status": "accepted"})
        self.assertEqual(r.status_code, 200, r.text)
        item = next(i for i in client.get(f"/api/reviews/{rid}").json()["items"]
                    if i["rule_id"] == rule_id)
        self.assertEqual(item["status"], "accepted")

    def test_export_docx_has_chinese_severity(self):
        """导出 Word 必须能解析、且风险等级列是中文而不是空白（回归 mid/medium 那个坑）。"""
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        r = client.get(f"/api/reviews/{rid}/export.docx")
        self.assertEqual(r.status_code, 200)
        self.assertIn("wordprocessingml", r.headers["content-type"])
        self.assertEqual(r.content[:2], b"PK", "应是 docx（zip）")

        import io

        from docx import Document

        doc = Document(io.BytesIO(r.content))
        text = "\n".join(p.text for p in doc.paragraphs)
        for t in doc.tables:
            for row in t.rows:
                text += "\n" + " ".join(c.text for c in row.cells)
        self.assertIn("客户协议", text)
        sev_cells = [c.text.strip() for t in doc.tables for row in t.rows for c in row.cells]
        self.assertIn("高", sev_cells + [s for s in sev_cells])
        self.assertIn("中", sev_cells, "中风险等级列不应为空（mid/medium 回归点）")

    def test_requires_login(self):
        anon = TestClient(webapp.app)
        self.assertEqual(anon.get("/api/reviews").status_code, 401)
        self.assertEqual(anon.get(f"/api/reviews/{'x' * 6}/export.docx").status_code, 401)

    def test_rejects_short_text(self):
        r = client.post("/api/reviews", json={"text": "太短了", "refine": False})
        self.assertEqual(r.status_code, 400)

    def test_rejects_unsupported_upload(self):
        import base64
        r = client.post("/api/reviews", json={
            "filename": "a.exe", "data_b64": base64.b64encode(b"MZ").decode(), "refine": False,
        })
        self.assertEqual(r.status_code, 400)


class ReviewStatusApiTest(unittest.TestCase):
    """合同状态接口：open → negotiating → signed，跳步 400；未登录不能改。"""

    @classmethod
    def setUpClass(cls):
        r = client.post("/api/auth/login", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
        })
        assert r.status_code == 200, r.text

    def _new_review(self):
        return client.post("/api/reviews", json={
            "sample_id": AGREEMENT, "refine": False,
        }).json()["id"]

    def test_status_advances_step_by_step(self):
        rid = self._new_review()
        self.assertEqual(client.get(f"/api/reviews/{rid}").json()["status"], "open")

        r = client.put(f"/api/reviews/{rid}/status", json={"status": "signed"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("open → negotiating → signed", r.text)

        self.assertEqual(client.put(f"/api/reviews/{rid}/status",
                                    json={"status": "negotiating"}).status_code, 200)
        self.assertEqual(client.put(f"/api/reviews/{rid}/status",
                                    json={"status": "signed"}).status_code, 200)
        self.assertEqual(client.get(f"/api/reviews/{rid}").json()["status"], "signed")

        # 终态不能再回退
        self.assertEqual(client.put(f"/api/reviews/{rid}/status",
                                    json={"status": "negotiating"}).status_code, 400)

    def test_status_requires_login(self):
        rid = self._new_review()
        anon = TestClient(webapp.app)
        self.assertEqual(anon.put(f"/api/reviews/{rid}/status",
                                  json={"status": "negotiating"}).status_code, 401)


class ShareApiTest(unittest.TestCase):
    """只读分享：签发要登录，打开不要登录，页面里没有写接口可调。"""

    @classmethod
    def setUpClass(cls):
        r = client.post("/api/auth/login", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
        })
        assert r.status_code == 200, r.text

    def _new_review(self):
        return client.post("/api/reviews", json={
            "sample_id": AGREEMENT, "refine": False,
        }).json()["id"]

    def test_share_requires_login_and_reads_without_login(self):
        rid = self._new_review()
        anon = TestClient(webapp.app)
        self.assertEqual(anon.post(f"/api/reviews/{rid}/share").status_code, 401)

        r = client.post(f"/api/reviews/{rid}/share")
        self.assertEqual(r.status_code, 200)
        token = r.json()["token"]
        self.assertGreaterEqual(len(token), 32)
        self.assertEqual(r.json()["url"], f"/share/{token}")

        data = anon.get(f"/api/share/{token}")
        self.assertEqual(data.status_code, 200)
        self.assertTrue(data.json()["readonly"])
        self.assertEqual(data.json()["id"], rid)

        page = anon.get(f"/share/{token}")
        self.assertEqual(page.status_code, 200)
        self.assertIn("text/html", page.headers.get("content-type", ""))
        self.assertIn("澄雾", page.text)
        self.assertEqual(anon.put(f"/api/reviews/{rid}/status",
                                  json={"status": "negotiating"}).status_code, 401)

    def test_invalid_token_is_404(self):
        anon = TestClient(webapp.app)
        self.assertEqual(anon.get("/share/not-a-real-token").status_code, 404)
        self.assertEqual(anon.get("/api/share/not-a-real-token").status_code, 404)


class CompareApiTest(unittest.TestCase):
    """两版对比接口：要登录；没有上一版时返回 available=False 而不是 404。"""

    @classmethod
    def setUpClass(cls):
        r = client.post("/api/auth/login", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
        })
        assert r.status_code == 200, r.text

    def test_compare_requires_login(self):
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        self.assertEqual(TestClient(webapp.app).get(f"/api/reviews/{rid}/compare").status_code, 401)

    def test_compare_returns_previous_version(self):
        first = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        second = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        d = client.get(f"/api/reviews/{second}/compare").json()
        self.assertTrue(d["available"])
        self.assertEqual(d["previous"]["id"], first)
        self.assertIn("resolved", d)


class ReportPageDisclaimerTest(unittest.TestCase):
    """报告页（真正给出"不建议签署"的那个页面）必须自己带免责声明。

    曾经的坑：免责声明只写在 landing/login 和 markdown 渲染里，报告页一句都没有——
    最该说话的页面上最该有的那句话缺席了。
    """

    def test_report_page_renders_disclaimer(self):
        js = (ROOT / "web" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("不构成法律意见", js)
        self.assertIn("rep.disclaimer", js)

    def test_export_has_six_columns(self):
        """加「定位」列时表头和列数必须一致，否则 Word 导出 500（线上 12:44 事故）。"""
        from docx import Document
        import io
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        r = client.get(f"/api/reviews/{rid}/export.docx")
        self.assertEqual(r.status_code, 200)
        doc = Document(io.BytesIO(r.content))
        widths = [len(t.columns) for t in doc.tables]
        self.assertIn(6, widths, f"条款明细表应有 6 列（定位列），实际各表列数={widths}")


if __name__ == "__main__":
    unittest.main()


FRAGMENT = (
    "1. Term. Initial term twelve months, automatically renews unless written notice is given thirty days prior. "
    "2. Fees. Customer shall pay invoices within fifteen days; Supplier may increase fees upon thirty days notice. "
    "3. Data. Supplier may use Customer Data to train machine learning models. "
    "4. Liability. Supplier liability is capped at fees paid in the preceding three months. "
    "5. Termination. Supplier may terminate immediately upon any breach. "
)


class PasteFragmentTest(unittest.TestCase):
    """P-02（2026-12-10 线上实测）：用户粘一段条款、没有合同抬头。

    以前 doc_type=unknown 一律 insufficient，把已经找到的高风险整条吞掉；
    现在要求：照常出结论，并且必须带"未识别类型"的警告；ToS 仍然拒绝。
    """

    @classmethod
    def setUpClass(cls):
        r = client.post("/api/auth/login", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
        })
        assert r.status_code == 200, r.text

    def test_fragment_gets_verdict_and_warning(self):
        r = client.post("/api/reviews", json={"text": FRAGMENT, "refine": False})
        self.assertEqual(r.status_code, 200, r.text)
        res = r.json()["result"]
        self.assertEqual(res["doc_type"], "unknown")
        self.assertNotEqual(res["verdict"]["code"], "insufficient")
        self.assertTrue(res.get("doc_type_warning"), "必须提示未识别文档类型")

    def test_user_tos_still_refused(self):
        r = client.post("/api/reviews", json={"sample_id": TOS, "refine": False})
        self.assertEqual(r.json()["result"]["verdict"]["code"], "insufficient")

    def test_create_and_detail_shapes_agree(self):
        """P-04：创建返回 result、详情返回 items，两处结论不能打架。"""
        created = client.post("/api/reviews", json={"text": FRAGMENT, "refine": False}).json()
        rid, res = created["id"], created["result"]
        detail = client.get(f"/api/reviews/{rid}").json()
        # 创建：verdict 是 dict{code,label,advice}；详情：verdict 是裸字符串 code
        self.assertEqual(res["verdict"]["code"], detail["verdict"])
        self.assertEqual(res["verdict"]["code"], detail["report"]["verdict"]["code"])
        self.assertEqual(len(res["findings"]), len(detail["items"]))
        self.assertEqual(res["risk_score"], detail["risk_score"])


class RestoreDroppedTest(unittest.TestCase):
    """模型误删的条款必须能一键放回（2026-12-11 线上观测到真阳性被删）."""

    @classmethod
    def setUpClass(cls):
        r = client.post("/api/auth/login", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
        })
        assert r.status_code == 200, r.text

    def test_restore_puts_finding_back(self):
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        rep = client.get(f"/api/reviews/{rid}").json()["report"]
        victim = rep["findings"][0]
        rest = [f for f in rep["findings"] if f["rule_id"] != victim["rule_id"]]
        fake = {
            "rule_id": victim["rule_id"], "name": victim["name"], "layer": victim["layer"],
            "severity": victim["severity"], "reason": "模型判定为误报",
        }
        self.assertTrue(store.update_review_report(rid, {**rep, "findings": rest,
                                                         "dropped": [fake], "dropped_count": 1}))
        r = client.post(f"/api/reviews/{rid}/restore", json={"rule_id": victim["rule_id"]})
        self.assertEqual(r.status_code, 200, r.text)
        after = r.json()["report"]
        self.assertIn(victim["rule_id"], [f["rule_id"] for f in after["findings"]])
        self.assertEqual(after["dropped_count"], 0)
        self.assertIn(victim["rule_id"], after["restored"])

    def test_restore_rejects_unknown_rule(self):
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        r = client.post(f"/api/reviews/{rid}/restore", json={"rule_id": "R99"})
        self.assertEqual(r.status_code, 400)


class SharePayloadTest(unittest.TestCase):
    """只读分享页必须带「定位」，且不能出现写操作入口（放回按钮在只读视图里要隐藏）。"""

    @classmethod
    def setUpClass(cls):
        r = client.post("/api/auth/login", json={
            "email": "pm@example.com", "password": "Passw0rd!123",
        })
        assert r.status_code == 200, r.text

    def test_shared_findings_carry_locator(self):
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        token = client.post(f"/api/reviews/{rid}/share").json()["token"]
        rep = client.get(f"/api/share/{token}").json()["report"]
        self.assertTrue(rep["findings"])
        for f in rep["findings"]:
            with self.subTest(rule=f["rule_id"]):
                self.assertIn("locator", f)

    def test_share_page_served(self):
        rid = client.post("/api/reviews", json={"sample_id": AGREEMENT, "refine": False}).json()["id"]
        token = client.post(f"/api/reviews/{rid}/share").json()["token"]
        r = client.get(f"/share/{token}")
        self.assertEqual(r.status_code, 200)

    def test_readonly_hides_restore_button(self):
        js = (ROOT / "web" / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("readonly ? '' : `<button class=\"btn btn-sm\" data-restore", js)
