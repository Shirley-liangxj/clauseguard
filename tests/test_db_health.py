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
            f.unlink(missing_ok=True)

    def _run_gate(self, db: Path, allow_corrupt: bool = False):
        from src import store
        from web.app import _db_health_gate

        old = store.DB_PATH
        old_env = os.environ.get("CLAUSEGUARD_ALLOW_CORRUPT")
        store.DB_PATH = db
        if allow_corrupt:
            os.environ["CLAUSEGUARD_ALLOW_CORRUPT"] = "1"
        else:
            os.environ.pop("CLAUSEGUARD_ALLOW_CORRUPT", None)
        try:
            _db_health_gate()
        finally:
            store.DB_PATH = old
            if old_env is None:
                os.environ.pop("CLAUSEGUARD_ALLOW_CORRUPT", None)
            else:
                os.environ["CLAUSEGUARD_ALLOW_CORRUPT"] = old_env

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

    def test_healthy_db_passes(self):
        db = BASE / f"health-{self._tag}-good.db"
        conn = sqlite3.connect(db)
        conn.execute("create table t(a integer)")
        conn.commit()
        conn.close()
        self._run_gate(db)


if __name__ == "__main__":
    unittest.main()
