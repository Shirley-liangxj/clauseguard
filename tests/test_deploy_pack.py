"""部署包不能带数据库 sidecar（2026-12-11 事故回归）。

事故机制：`deploy_aliyun.py` 只排除 `data/clauseguard.db`，`-wal`/`-shm` 被 rglob 打进包里，
部署解包后覆盖生产库旁的 sidecar；SQLite 打开时按旧 WAL 回放 → btree 页损坏。
"""
from __future__ import annotations

import io
import sys
import tarfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


class DeployPackTest(unittest.TestCase):
    def test_pack_excludes_db_and_sidecars(self) -> None:
        import deploy_aliyun as d

        names = tarfile.open(fileobj=io.BytesIO(d.pack())).getnames()
        leaked = [
            n
            for n in names
            if n.startswith("data/clauseguard.db")
            or n.startswith("data/backups/")
            or n in ("data/health.log", "data/DB_BROKEN")
        ]
        self.assertEqual(leaked, [], f"部署包带上了数据库文件: {leaked[:5]}")
        self.assertIn("web/app.py", names)


if __name__ == "__main__":
    unittest.main()
