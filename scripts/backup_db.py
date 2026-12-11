"""护栏 B（用户 2026-12-11 批准）：每日用 sqlite3 在线备份 API 备份数据库，保留 7 天。

用法：
    python scripts/backup_db.py                  # 备份到 data/backups/
    python scripts/backup_db.py --keep 14        # 保留 14 天
    python scripts/backup_db.py --db path/to.db  # 指定库（测试用）

为什么用 conn.backup() 而不是直接 copy 文件：库是 WAL 模式，直接 copy 可能拿到
一个缺 -wal 的半成品；backup API 会拿一致快照，不需要停服务。

服务器上装 cron（部署后执行一次）：
    crontab -e
    10 3 * * * cd /opt/clauseguard && /usr/bin/python3 scripts/backup_db.py >> data/backups/cron.log 2>&1
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DEFAULT_DB = ROOT / "data" / "clauseguard.db"
DEFAULT_DIR = ROOT / "data" / "backups"


def backup(db: Path, out_dir: Path, keep: int = 7, stamp: str | None = None) -> Path:
    """备份一次，返回备份文件路径；顺手删掉超过 keep 天的旧备份。"""
    if not db.exists():
        raise SystemExit(f"[backup] 找不到数据库：{db}")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = stamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = out_dir / f"clauseguard-{stamp}.db"

    src = sqlite3.connect(db)
    try:
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()

    # 删旧备份：只认本脚本产出的命名，避免误删别人的文件
    cutoff = datetime.now().timestamp() - keep * 86400
    for old in sorted(out_dir.glob("clauseguard-*.db")):
        if old.stat().st_mtime < cutoff:
            old.unlink()

    size = dest.stat().st_size
    print(f"[backup] {dest} | {size/1024:.0f} KB | 保留 {keep} 天", flush=True)
    return dest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--out", type=Path, default=DEFAULT_DIR)
    ap.add_argument("--keep", type=int, default=7)
    a = ap.parse_args()
    dest = backup(a.db, a.out, a.keep)
    # 自检：备份能被打开且表在
    conn = sqlite3.connect(dest)
    try:
        n = conn.execute("SELECT count(*) FROM reviews").fetchone()[0]
    finally:
        conn.close()
    print(f"[backup] 自检通过：reviews={n}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
