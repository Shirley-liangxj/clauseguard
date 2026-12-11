"""接口级：合同台账（⑫）与到期提醒（⑩）——PUT 到期日、GET 台账、错误输入。

和 test_api_flow 一样用 FastAPI TestClient，不启服务、不联网、不碰真实库。
守三个用户会直接看到的点：
1. 设了到期日以后，台账里排序正确、天数算对；
2. 到期日格式错 / 金额为负 → 400，而不是 500；
3. 台账只能看到自己的合同。
"""
import gc
import pathlib
import sys
import unittest
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import store  # noqa: E402

TEST_DB = ROOT / "data" / "tmp" / "_api_ledger_test.db"

store.DB_PATH = TEST_DB  # 必须在 import web.app 之前替换
store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
store.init_db()

from fastapi.testclient import TestClient  # noqa: E402

import web.app as webapp  # noqa: E402

client = TestClient(webapp.app)

def setUpModule():
    """discover 时多个测试模块会改同一个 store.DB_PATH，按模块顺序互相覆盖；
    这里在真正跑用例前重新指回自己的库，避免"单独跑过、一起跑挂"。"""
    store.DB_PATH = ROOT / "data" / "tmp" / "_api_ledger_test.db"
    store.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    store.init_db()



EMAIL = "ledger@example.com"
PW = "Passw0rd!123"


class LedgerApiTest(unittest.TestCase):
    def setUp(self):
        TEST_DB.parent.mkdir(parents=True, exist_ok=True)
        gc.collect()
        TEST_DB.unlink(missing_ok=True)
        store.init_db()
        r = client.post("/api/auth/register", json={
            "email": EMAIL, "password": PW, "name": "台账测试", "company": "测试公司", "role": "采购",
        })
        self.assertEqual(r.status_code, 200, r.text)
        self.user_id = client.get("/api/me").json()["user"]["id"]

    def tearDown(self):
        client.cookies.clear()
        gc.collect()

    def _review(self, title: str) -> str:
        text = ("甲方应于合同签署后支付首年费用。自动续约：除非任何一方在续约前三十日书面通知，"
                "本协议自动续期一年。供应商可随时终止本协议且不承担违约责任。") * 5
        r = client.post("/api/reviews", json={"text": text, "title": title, "refine": False})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def test_set_due_then_ledger(self):
        rid = self._review("A 供应商合同")
        due = (date.today() + timedelta(days=12)).isoformat()
        r = client.put(f"/api/reviews/{rid}/due", json={"due_date": due, "amount": 8000})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["days_left"], 12)

        body = client.get("/api/ledger?horizon=90").json()
        self.assertEqual(body["stats"]["contracts"], 1)
        self.assertEqual(body["stats"]["expiring"], 1)
        self.assertEqual(body["stats"]["amount_total"], 8000)
        row = body["rows"][0]
        self.assertEqual(row["id"], rid)
        self.assertEqual(row["days_left"], 12)
        self.assertEqual(row["due_date"], due)

    def test_invalid_due_and_negative_amount(self):
        rid = self._review("B 供应商合同")
        r = client.put(f"/api/reviews/{rid}/due", json={"due_date": "2027/01/01"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("YYYY-MM-DD", r.json()["detail"])

        r = client.put(f"/api/reviews/{rid}/due", json={"due_date": "", "amount": -5})
        self.assertEqual(r.status_code, 400)
        self.assertIn("金额", r.json()["detail"])

    def test_ledger_hides_other_users(self):
        rid = self._review("C 供应商合同")
        client.put(f"/api/reviews/{rid}/due", json={"due_date": (date.today() + timedelta(days=3)).isoformat()})
        client.cookies.clear()

        # 另一个用户：看不到上面那份
        r = client.post("/api/auth/register", json={
            "email": "other@example.com", "password": PW, "name": "别人", "company": "别家公司", "role": "法务",
        })
        self.assertEqual(r.status_code, 200, r.text)
        body = client.get("/api/ledger").json()
        self.assertEqual(body["stats"]["contracts"], 0)
        self.assertEqual(body["expiring"], [])

    def test_ledger_requires_login(self):
        client.cookies.clear()
        self.assertEqual(client.get("/api/ledger").status_code, 401)
        self.assertEqual(client.put("/api/reviews/x/due", json={"due_date": ""}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
