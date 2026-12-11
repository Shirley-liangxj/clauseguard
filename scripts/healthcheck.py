"""线上库健康巡检（cron 每 10 分钟跑一次，只读）。

- 只 `PRAGMA quick_check`，不写库；
- 结果追加到 `data/health.log`；
- 发现真实坏页时写 `data/DB_BROKEN` 标记文件，人看到就按 docs/12 处理。
用法（服务器上）：`cd /opt/clauseguard && .venv/bin/python scripts/healthcheck.py`
"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "clauseguard.db"
LOG = DB.parent / "health.log"
FLAG = DB.parent / "DB_BROKEN"
LEAK = re.compile(r"Page \d+ is never used")


def main() -> int:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        lines = [ln.strip() for ln in str(conn.execute("PRAGMA quick_check").fetchone()[0]).splitlines() if ln.strip()]
        conn.close()
    except Exception as exc:  # noqa: BLE001
        LOG.open("a", encoding="utf-8").write(f"{now}\tERROR\t{exc}\n")
        return 1
    bad = [ln for ln in lines if ln != "ok" and ln != "*** in database main ***" and not LEAK.match(ln)]
    if bad:
        FLAG.write_text(now + "\n" + "\n".join(bad), encoding="utf-8")
        LOG.open("a", encoding="utf-8").write(f"{now}\tBROKEN\t{bad[0]}\n")
        return 2
    if FLAG.exists():
        FLAG.unlink()
    LOG.open("a", encoding="utf-8").write(f"{now}\tok\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
