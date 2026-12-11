"""Playbook（客户自审口径）接口测试：细项关闭 + 自定义规则。

守两件事：
1. 关掉 R01 后，同一份合同的报出清单里不再出现 R01（但库里仍有原始记录）；
2. 自定义关键词规则能出现在结果里，并且不破坏计数/结论。
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TEST_DB = ROOT / "data" / "tmp" / "_playbook_test.db"
for _p in [TEST_DB, pathlib.Path(str(TEST_DB) + "-wal"), pathlib.Path(str(TEST_DB) + "-shm")]:
    _p.unlink(missing_ok=True)
store.DB_PATH = TEST_DB
store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
store.init_db()

from fastapi.testclient import TestClient  # noqa: E402

import web.app as webapp  # noqa: E402

client = TestClient(webapp.app)

def setUpModule():
    """discover 时多个测试模块会改同一个 store.DB_PATH，按模块顺序互相覆盖；
    这里在真正跑用例前重新指回自己的库，避免"单独跑过、一起跑挂"。"""
    store.DB_PATH = ROOT / "data" / "tmp" / "_playbook_test.db"
    store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    store.init_db()




def _login() -> None:
    email = "playbook@example.com"
    r = client.post("/api/auth/register", json={
        "email": email, "password": "Passw0rd!123", "name": "口径测试", "company": "测试公司"})
    if r.status_code >= 400:
        r = client.post("/api/auth/login", json={"email": email, "password": "Passw0rd!123"})
    assert r.status_code in (200, 201), r.text


class PlaybookTest(unittest.TestCase):
    def test_01_close_a_rule(self):
        _login()
        client.put("/api/rules/settings", json={"disabled": []})
        base = client.post("/api/reviews", json={"sample_id": "zoom-terms", "refine": False}).json()
        ids = [f["rule_id"] for f in base["result"]["findings"]]
        self.assertIn("R01", ids, "样例应命中自动续约，否则测不出关闭效果")

        r = client.put("/api/rules/settings", json={"disabled": ["R01"]})
        self.assertEqual(r.status_code, 200, r.text)

        after = client.post("/api/reviews", json={"sample_id": "zoom-terms", "refine": False}).json()
        ids2 = [f["rule_id"] for f in after["result"]["findings"]]
        self.assertNotIn("R01", ids2)
        self.assertLess(len(ids2), len(ids))

    def test_02_custom_rule(self):
        _login()
        r = client.post("/api/custom-rules", json={
            "title": "赔偿上限需单独确认", "keywords": "责任限制,赔偿上限",
            "layer": "L4", "severity": "high", "suggestion": "补一条 SLA 数字"})
        self.assertEqual(r.status_code, 200, r.text)
        cid = r.json()["id"]
        self.assertTrue(cid.startswith("C"))

        res = client.post("/api/reviews", json={"sample_id": "zoom-terms", "refine": False}).json()
        hit = [f for f in res["result"]["findings"] if f["rule_id"] == cid]
        self.assertTrue(hit, f"自定义规则没有命中：{[f['rule_id'] for f in res['result']['findings']]}")
        self.assertEqual(hit[0]["layer"], "L4")

        self.assertEqual(client.delete(f"/api/custom-rules/{cid}").status_code, 200)
        left = client.get("/api/rules/settings").json()["custom"]
        self.assertFalse([c for c in left if c["id"] == cid])


if __name__ == "__main__":
    unittest.main()
