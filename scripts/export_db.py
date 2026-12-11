"""离线导出：从一份数据库文件（通常是备份）只读导出为 JSON。

为什么不用 Web 接口：2026-12-11 库损坏后，Reviewer 要求"抢救导出的东西
不能是线上服务的一部分"。这个脚本只读打开指定文件（`mode=ro`），
不连生产库、不起服务、不写任何东西。

用法：
    python scripts/export_db.py --db data/backups/pre-deploy-2026.db --out dump.json
    python scripts/export_db.py --db ... --tables reviews,users
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path


def dump(db: str, tables: list[str] | None = None) -> dict:
    path = Path(db).resolve()
    if not path.exists():
        raise SystemExit(f"文件不存在：{path}")
    # mode=ro：只读打开；即使文件损坏也不会被写坏
    conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        have = [r[0] for r in conn.execute("select name from sqlite_master where type='table'")]
        want = tables or [t for t in have if not t.startswith("sqlite_")]
        out: dict = {"source": str(path), "tables": {}}
        for t in want:
            if t not in have:
                out["tables"][t] = {"error": "no such table"}
                continue
            rows = [dict(r) for r in conn.execute(f'select * from "{t}"')]
            out["tables"][t] = {"count": len(rows), "rows": rows}
        return out
    finally:
        conn.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="数据库文件（建议用备份，不要指向线上库）")
    ap.add_argument("--out", required=True, help="输出 JSON 路径")
    ap.add_argument("--tables", default="", help="逗号分隔；空=全部业务表")
    args = ap.parse_args()
    tables = [t.strip() for t in args.tables.split(",") if t.strip()] or None
    data = dump(args.db, tables)
    Path(args.out).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    summary = {k: v.get("count", v.get("error")) for k, v in data["tables"].items()}
    print(f"[ok] {args.out} ← {summary}")


if __name__ == "__main__":
    main()
