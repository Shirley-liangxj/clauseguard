"""2026-12-11 事故后加：启动体检必须能挡住坏库。

真实事故的样子不是"抛个异常"，而是库还能连上、能读部分表，
但 `PRAGMA quick_check` 不是 ok——所以这里用真实损坏文件构造。
"""
import io
import os
import sqlite3
import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def make_corrupt(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute("create table t(a integer primary key, b text)")
    conn.executemany("insert into t(b) values (?)", [("x" * 200,) for _ in range(400)])
    conn.commit()
    conn.close()
    raw = bytearray(path.read_bytes())
    # 把中间几页写成垃圾：页大小 4096，从第 8 页开始涂
    for page in range(8, 14):
        start = page * 4096 + 100
        raw[start:start + 4000] = b"\xff" * 4000
    path.write_bytes(bytes(raw))


BASE = Path(__file__).resolve().parents[1] / "data" / "tmp"
BASE.mkdir(parents=True, exist_ok=True)


class DbHealthGateTest(unittest.TestCase):
    def setUp(self):
        # 不能用 mkdtemp 子目录：本机沙箱会给新建目录加 ACL，sqlite 打不开
        # （实测 "unable to open database file"）；直接放 data/tmp 下的唯一文件名。
        self._tag = uuid.uuid4().hex[:8]

    def tearDown(self):
        for f in BASE.glob(f"health-{self._tag}*"):
            try:
                f.unlink(missing_ok=True)
            except PermissionError:  # Windows 句柄未释放，留到下次
                pass

    def _run_gate(self, db: Path, allow_corrupt: bool = False, public: bool = False):
        from src import store
        from web.app import _db_health_gate

        old = store.DB_PATH
        old_env = os.environ.get("CLAUSEGUARD_ALLOW_CORRUPT")
        store.DB_PATH = db
        if allow_corrupt:
            os.environ["CLAUSEGUARD_ALLOW_CORRUPT"] = "1"
        else:
            os.environ.pop("CLAUSEGUARD_ALLOW_CORRUPT", None)
        if public:
            os.environ["CLAUSEGUARD_PUBLIC"] = "1"
        else:
            os.environ.pop("CLAUSEGUARD_PUBLIC", None)
        try:
            _db_health_gate()
        finally:
            store.DB_PATH = old
            if old_env is None:
                os.environ.pop("CLAUSEGUARD_ALLOW_CORRUPT", None)
            else:
                os.environ["CLAUSEGUARD_ALLOW_CORRUPT"] = old_env
            os.environ.pop("CLAUSEGUARD_PUBLIC", None)

    def test_corrupt_db_refuses_to_start(self):
        db = BASE / f"health-{self._tag}-bad.db"
        make_corrupt(db)
        with self.assertRaises(RuntimeError) as ctx:
            self._run_gate(db)
        self.assertIn("quick_check FAILED", str(ctx.exception))

    def test_override_allows_rescue_start(self):
        db = BASE / f"health-{self._tag}-bad.db"
        make_corrupt(db)
        self._run_gate(db, allow_corrupt=True)  # 不抛即通过

    def test_override_is_refused_when_public(self):
        # 线上（CLAUSEGUARD_PUBLIC=1）不允许放行坏库，这是 2026-12-11 事故后的硬规则
        db = self._dir / "bad.db" if hasattr(self, "_dir") else BASE / f"health-{self._tag}-bad.db"
        make_corrupt(db)
        with self.assertRaises(RuntimeError) as ctx:
            self._run_gate(db, allow_corrupt=True, public=True)
        self.assertIn("不得对外提供服务", str(ctx.exception))

    def test_only_leaked_pages_classifier(self):
        from web.app import only_leaked_pages
        # 真实事故原文：必须判为坏
        self.assertFalse(only_leaked_pages("*** in database main ***\nPage 90: btreeInitPage() returns error code 11"))
        self.assertFalse(only_leaked_pages("On tree page 108 cell 0: 2nd reference to page 98"))
        self.assertFalse(only_leaked_pages("Page 49: invalid page number 218103808"))
        self.assertFalse(only_leaked_pages("database disk image is malformed"))
        # 线上 15:17 的实际输出：只有泄漏页，应放行
        self.assertTrue(only_leaked_pages("*** in database main ***\nPage 55 is never used"))
        self.assertTrue(only_leaked_pages("Page 7 is never used\nPage 9 is never used"))

    def test_leaked_free_pages_do_not_block_start(self):
        # 2026-12-11 15:17 线上事故：quick_check 只报 "Page N is never used"（泄漏空闲页），
        # integrity_check 仍是 ok。这种库必须能起，否则护栏会把可用服务打死。
        db = BASE / f"health-{self._tag}-leak.db"
        conn = sqlite3.connect(db)
        conn.execute("create table t(a integer primary key, b text)")
        conn.executemany("insert into t(b) values (?)", [("x" * 300,) for _ in range(300)])
        conn.commit()
        conn.execute("delete from t")
        conn.commit()
        conn.close()
        _c = sqlite3.connect(db)
        res = _c.execute("PRAGMA quick_check").fetchone()[0]
        _c.close()
        if res == "ok":
            self.skipTest("本机 sqlite 未产生泄漏页，无法构造该场景")
        self._run_gate(db)  # 不抛即通过

    def test_healthy_db_passes(self):
        db = BASE / f"health-{self._tag}-good.db"
        conn = sqlite3.connect(db)
        conn.execute("create table t(a integer)")
        conn.commit()
        conn.close()
        self._run_gate(db)


if __name__ == "__main__":
    unittest.main()
