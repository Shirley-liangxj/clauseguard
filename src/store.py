"""SQLite 持久层：用户、会话、审查历史、条款明细、Badcase。

只用标准库 sqlite3 —— 这个项目的重点是产品闭环，不是选型炫技；
换成 Postgres 只需要替换这一个文件。
"""
from __future__ import annotations

import json
import secrets
import sqlite3
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "clauseguard.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          TEXT PRIMARY KEY,
    email       TEXT UNIQUE NOT NULL,
    name        TEXT NOT NULL,
    company     TEXT,
    role        TEXT,
    pw_hash     TEXT NOT NULL,
    created_at  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    created_at  REAL NOT NULL,
    expires_at  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,
    title       TEXT NOT NULL,
    vendor      TEXT,
    source      TEXT,              -- sample / upload / paste
    doc_type    TEXT,
    chars       INTEGER,
    verdict     TEXT,              -- sign / negotiate / reject / insufficient
    risk_score  INTEGER,
    total       INTEGER,
    high        INTEGER,
    mid         INTEGER,
    low         INTEGER,
    mode        TEXT,              -- llm / keyword
    elapsed_ms  INTEGER,
    status      TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'negotiating', 'signed')),  -- 合同状态机：open → negotiating → signed
    due_date    TEXT,              -- 到期日 YYYY-MM-DD（台账/续约提醒用，可空）
    amount      REAL,              -- 合同金额（台账用，可空；单位由用户自己统一）
    text        TEXT,              -- 原文（便于"重新审查"）
    report      TEXT,              -- 完整 JSON
    created_at  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS review_items (
    id          TEXT PRIMARY KEY,
    review_id   TEXT NOT NULL,
    rule_id     TEXT,
    layer       TEXT,
    severity    TEXT,
    quote       TEXT,
    signals     TEXT,
    suggestion  TEXT,
    kept        INTEGER DEFAULT 1,
    status      TEXT DEFAULT 'open'   -- open / accepted / flagged / dismissed
);

CREATE TABLE IF NOT EXISTS badcases (
    id          TEXT PRIMARY KEY,
    review_id   TEXT,
    rule_id     TEXT,
    kind        TEXT,              -- miss / false_positive
    note        TEXT,
    created_at  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS share_tokens (
    token       TEXT PRIMARY KEY,  -- secrets.token_urlsafe(24)，只用于只读分享
    review_id   TEXT NOT NULL,
    user_id     TEXT,
    created_at  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS user_prefs (
    user_id       TEXT PRIMARY KEY,
    default_mode  TEXT DEFAULT 'fast',   -- fast | refine
    remind_days   INTEGER DEFAULT 60,    -- 到期提醒提前天数
    updated_at    REAL
);

CREATE INDEX IF NOT EXISTS idx_reviews_user ON reviews(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_review ON review_items(review_id);
"""

SCHEMA += """
CREATE TABLE IF NOT EXISTS rule_prefs (
    user_id     TEXT NOT NULL,
    rule_id     TEXT NOT NULL,
    enabled     INTEGER NOT NULL DEFAULT 1,
    updated_at  REAL NOT NULL,
    PRIMARY KEY (user_id, rule_id)
);

CREATE TABLE IF NOT EXISTS custom_rules (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    title       TEXT NOT NULL,
    keywords    TEXT NOT NULL,        -- 逗号分隔，命中任一即报
    layer       TEXT NOT NULL,
    severity    TEXT NOT NULL,
    suggestion  TEXT,
    enabled     INTEGER NOT NULL DEFAULT 1,
    created_at  REAL NOT NULL
);
"""

@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """打开连接并在 with 结束时提交、关闭。

    注意：sqlite3 自带的 `with conn` 只提交不关闭，之前这里直接 return 连接，
    每个调用都会漏一个文件句柄（Windows 上表现为临时库删不掉 WinError 32）。
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    # 护栏 A（用户 2026-12-11 批准）：WAL 下默认 synchronous=NORMAL，
    # 掉电/被 kill 时可能丢最后几个事务；线上出现过"写入后记录消失"，改成 FULL。
    conn.execute("PRAGMA synchronous=FULL")
    # 2026-12-11 线上库损坏（database disk image is malformed，47/55 条审查抢救回来）后加：
    # 多线程写同一库时默认 0 等待会直接抛 "database is locked"，不会自动重试。
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrate_reviews_status(conn: sqlite3.Connection) -> None:
    """旧库的 reviews.status 跟上状态机改名：accepted → negotiating。"""
    rcols = [r[1] for r in conn.execute("PRAGMA table_info(reviews)")]
    if not rcols:
        return
    if "status" not in rcols:
        conn.execute(
            "ALTER TABLE reviews ADD COLUMN status TEXT NOT NULL DEFAULT 'open' "
            "CHECK (status IN ('open', 'negotiating', 'signed'))"
        )
        return
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='reviews'"
    ).fetchone()
    # 旧表 CHECK 里还是 accepted：SQLite 改不了 CHECK，只能按新定义重建表。
    if "'accepted'" not in (row["sql"] or ""):
        return
    conn.executescript("""
    ALTER TABLE reviews RENAME TO reviews_old;
    CREATE TABLE reviews (
        id          TEXT PRIMARY KEY,
        user_id     TEXT,
        title       TEXT NOT NULL,
        vendor      TEXT,
        source      TEXT,
        doc_type    TEXT,
        chars       INTEGER,
        verdict     TEXT,
        risk_score  INTEGER,
        total       INTEGER,
        high        INTEGER,
        mid         INTEGER,
        low         INTEGER,
        mode        TEXT,
        elapsed_ms  INTEGER,
        status      TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'negotiating', 'signed')),
        text        TEXT,
        report      TEXT,
        created_at  REAL NOT NULL
    );
    INSERT INTO reviews (id,user_id,title,vendor,source,doc_type,chars,verdict,
                         risk_score,total,high,mid,low,mode,elapsed_ms,status,
                         text,report,created_at)
    SELECT id,user_id,title,vendor,source,doc_type,chars,verdict,
           risk_score,total,high,mid,low,mode,elapsed_ms,
           CASE status WHEN 'accepted' THEN 'negotiating' ELSE status END,
           text,report,created_at
    FROM reviews_old;
    DROP TABLE reviews_old;
    CREATE INDEX IF NOT EXISTS idx_reviews_user ON reviews(user_id, created_at DESC);
    """)


def _migrate_review_columns(conn: sqlite3.Connection) -> None:
    """给旧库补 due_date / amount（台账与续约提醒）。幂等。"""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(reviews)")]
    if not cols:
        return
    if "due_date" not in cols:
        conn.execute("ALTER TABLE reviews ADD COLUMN due_date TEXT")
    if "amount" not in cols:
        conn.execute("ALTER TABLE reviews ADD COLUMN amount REAL")


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # 旧库迁移：review_items 补 status 列（三态交互用）
        cols = [r[1] for r in conn.execute("PRAGMA table_info(review_items)")]
        if cols and "status" not in cols:
            conn.execute("ALTER TABLE review_items ADD COLUMN status TEXT DEFAULT 'open'")
        _migrate_reviews_status(conn)
        _migrate_review_columns(conn)
        journal = conn.execute("PRAGMA journal_mode").fetchone()[0]
        sync = conn.execute("PRAGMA synchronous").fetchone()[0]
    size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    print(f"[db] {DB_PATH} | {size/1024:.0f} KB | journal={journal} synchronous={sync}", flush=True)


# 合同状态是单向闭环：open → negotiating → signed（signed 为终态）。
# 条款级的 flagged/dismissed 不是合同状态，不能作为 reviews.status 写入。
REVIEW_STATUSES = ("open", "negotiating", "signed")
REVIEW_TRANSITIONS: dict[str, set[str]] = {
    "open": {"negotiating"},
    "negotiating": {"signed"},
    "signed": set(),
}


def set_review_status(review_id: str, status: str, user_id: str | None = None) -> tuple[bool, str]:
    """推进合同状态。返回 (是否成功, 失败原因)。

    只允许 open → negotiating → signed；跳步、回退、未知状态值都拒绝。
    CHECK 约束是第二道闸门：即使有人绕过这里写库，'dismissed' 也进不了 reviews.status。
    """
    if status not in REVIEW_STATUSES:
        return False, "无效的合同状态"
    with connect() as conn:
        row = conn.execute(
            "SELECT status, user_id FROM reviews WHERE id = ?", (review_id,)
        ).fetchone()
        if not row:
            return False, "审查记录不存在"
        if user_id and row["user_id"] not in (None, user_id):
            return False, "审查记录不存在"
        current = row["status"] or "open"
        if status not in REVIEW_TRANSITIONS.get(current, set()):
            return False, f"合同状态只能按 open → negotiating → signed 推进（当前 {current}）"
        conn.execute("UPDATE reviews SET status = ? WHERE id = ?", (status, review_id))
    return True, ""


def set_item_status(review_id: str, rule_id: str, status: str) -> bool:
    """更新某条命中的处理状态：open / accepted / flagged / dismissed。"""
    if status not in {"open", "accepted", "flagged", "dismissed"}:
        return False
    with connect() as conn:
        cur = conn.execute(
            "UPDATE review_items SET status = ? WHERE review_id = ? AND rule_id = ?",
            (status, review_id, rule_id),
        )
    return cur.rowcount > 0


def _uid() -> str:
    return uuid.uuid4().hex[:12]


# ------------------------------------------------------------------ 用户 / 会话

def create_user(email: str, name: str, pw_hash: str, company: str = "", role: str = "") -> dict:
    uid = _uid()
    with connect() as conn:
        conn.execute(
            "INSERT INTO users (id,email,name,company,role,pw_hash,created_at) VALUES (?,?,?,?,?,?,?)",
            (uid, email.lower().strip(), name, company, role, pw_hash, time.time()),
        )
    return get_user(uid)


def get_user_by_email(email: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email.lower().strip(),)).fetchone()
    return dict(row) if row else None


def get_user(uid: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return dict(row) if row else None


def count_users() -> int:
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]


def create_session(user_id: str, days: int = 14) -> str:
    token = uuid.uuid4().hex
    now = time.time()
    with connect() as conn:
        conn.execute(
            "INSERT INTO sessions (token,user_id,created_at,expires_at) VALUES (?,?,?,?)",
            (token, user_id, now, now + days * 86400),
        )
    return token


def user_by_token(token: str) -> dict | None:
    if not token:
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token = ? AND s.expires_at > ?",
            (token, time.time()),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


# ------------------------------------------------------------------ 审查记录

def save_review(user_id: str | None, payload: dict[str, Any]) -> str:
    rid = _uid()
    now = time.time()
    with connect() as conn:
        conn.execute(
            """INSERT INTO reviews
               (id,user_id,title,vendor,source,doc_type,chars,verdict,risk_score,total,high,mid,low,
                mode,elapsed_ms,due_date,amount,text,report,created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                rid, user_id, payload["title"], payload.get("vendor", ""), payload.get("source", ""),
                payload.get("doc_type", ""), payload.get("chars", 0), payload.get("verdict", ""),
                payload.get("risk_score", 0), payload.get("total", 0), payload.get("high", 0),
                payload.get("mid", 0), payload.get("low", 0), payload.get("mode", "keyword"),
                payload.get("elapsed_ms", 0), payload.get("due_date") or None,
                payload.get("amount"), payload.get("text", ""),
                json.dumps(payload.get("report", {}), ensure_ascii=False), now,
            ),
        )
        for it in payload.get("items", []):
            conn.execute(
                """INSERT INTO review_items (id,review_id,rule_id,layer,severity,quote,signals,suggestion,kept)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    _uid(), rid, it.get("rule_id", ""), it.get("layer", ""), it.get("severity", ""),
                    it.get("quote", ""), json.dumps(it.get("signals", []), ensure_ascii=False),
                    it.get("suggestion", ""), 1 if it.get("kept", True) else 0,
                ),
            )
    return rid


def list_reviews(user_id: str, limit: int = 50) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id,title,vendor,source,doc_type,verdict,risk_score,total,high,mode,status,"
            "due_date,amount,created_at "
            "FROM reviews WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def _hydrate_review(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    review = dict(row)
    items = conn.execute(
        "SELECT rule_id,layer,severity,quote,signals,suggestion,kept,status FROM review_items WHERE review_id = ?",
        (row["id"],),
    ).fetchall()
    review["report"] = json.loads(review.get("report") or "{}")
    review["items"] = [
        {**dict(i), "signals": json.loads(i["signals"] or "[]")} for i in items
    ]
    return review


def get_review(rid: str, user_id: str | None = None) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM reviews WHERE id = ?", (rid,)).fetchone()
        if not row:
            return None
        if user_id and row["user_id"] not in (None, user_id):
            return None
        return _hydrate_review(conn, row)


def _kept_rule_ids(review: dict) -> set[str]:
    return {it["rule_id"] for it in review.get("items", []) if it.get("kept")}


def compare_with_previous(rid: str, user_id: str | None = None) -> dict | None:
    """同一 title 的上一版审查对比；没有上一版时 available 为 False。

    对比只看两版都保留（kept）的条款：上一版有、这一版没有的记为 resolved，
    这一版新增的记为 added。风险分与高/中/低条数直接给前后值。
    """
    cur = get_review(rid, user_id)
    if not cur:
        return None
    with connect() as conn:
        row = conn.execute(
            """SELECT * FROM reviews
               WHERE user_id IS ? AND title = ? AND id != ?
                 AND (created_at < ? OR (created_at = ? AND rowid <
                      (SELECT rowid FROM reviews WHERE id = ?)))
               ORDER BY created_at DESC, rowid DESC LIMIT 1""",
            (cur["user_id"], cur["title"], rid, cur["created_at"], cur["created_at"], rid),
        ).fetchone()
        if not row:
            return {"available": False}
        prev = _hydrate_review(conn, row)

    prev_ids, cur_ids = _kept_rule_ids(prev), _kept_rule_ids(cur)
    return {
        "available": True,
        "previous": {
            "id": prev["id"], "created_at": prev["created_at"],
            "verdict": prev["verdict"], "risk_score": prev["risk_score"],
            "high": prev["high"], "mid": prev["mid"], "low": prev["low"],
            "total": prev["total"],
        },
        "current": {
            "id": cur["id"], "created_at": cur["created_at"],
            "verdict": cur["verdict"], "risk_score": cur["risk_score"],
            "high": cur["high"], "mid": cur["mid"], "low": cur["low"],
            "total": cur["total"],
        },
        "resolved": sorted(prev_ids - cur_ids),
        "added": sorted(cur_ids - prev_ids),
    }


# ------------------------------------------------------------------ 只读分享

def create_share_token(review_id: str, user_id: str) -> str | None:
    """为一份审查记录签发只读 token；不是自己的记录返回 None。"""
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM reviews WHERE id = ? AND (user_id = ? OR user_id IS NULL)",
            (review_id, user_id),
        ).fetchone()
        if not row:
            return None
        token = secrets.token_urlsafe(24)
        conn.execute(
            "INSERT INTO share_tokens (token,review_id,user_id,created_at) VALUES (?,?,?,?)",
            (token, review_id, user_id, time.time()),
        )
        return token


def get_review_by_token(token: str) -> dict | None:
    """按分享 token 取报告（不校验登录，只读）。token 不存在返回 None。"""
    with connect() as conn:
        row = conn.execute(
            """SELECT r.* FROM share_tokens s JOIN reviews r ON r.id = s.review_id
               WHERE s.token = ?""",
            (token,),
        ).fetchone()
        if not row:
            return None
        return _hydrate_review(conn, row)


def update_user(uid: str, name: str | None = None, company: str | None = None,
                role: str | None = None) -> dict | None:
    """只允许改这三样；邮箱/密码走单独流程。空字符串按“清空”处理。"""
    fields, vals = [], []
    for col, val in (("name", name), ("company", company), ("role", role)):
        if val is not None:
            fields.append(f"{col} = ?")
            vals.append(val.strip())
    if not fields:
        return get_user(uid)
    vals.append(uid)
    with connect() as conn:
        conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", vals)
    return get_user(uid)


PREFS_DEFAULT = {"default_mode": "fast", "remind_days": 60}


def get_prefs(user_id: str) -> dict:
    with connect() as conn:
        row = conn.execute("SELECT * FROM user_prefs WHERE user_id = ?", (user_id,)).fetchone()
    out = dict(PREFS_DEFAULT)
    if row:
        out["default_mode"] = row["default_mode"] or out["default_mode"]
        out["remind_days"] = int(row["remind_days"] or out["remind_days"])
    return out


def set_prefs(user_id: str, default_mode: str, remind_days: int) -> dict:
    with connect() as conn:
        conn.execute(
            "INSERT INTO user_prefs (user_id, default_mode, remind_days, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET default_mode=excluded.default_mode, "
            "remind_days=excluded.remind_days, updated_at=excluded.updated_at",
            (user_id, default_mode, int(remind_days), time.time()),
        )
    return get_prefs(user_id)


def export_rows(user_id: str) -> list[dict]:
    """按合同汇总导出用：一条合同一行，字段足够在 Excel 里继续加工。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM reviews WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        out = []
        for r in rows:
            items = conn.execute(
                "SELECT rule_id, layer, severity, status FROM review_items WHERE review_id = ?",
                (r["id"],),
            ).fetchall()
            high = sum(1 for i in items if i["severity"] == "high")
            out.append({
                "id": r["id"],
                "name": r["title"],
                "doc_type": r["doc_type"],
                "verdict": r["verdict"],
                "risk_score": r["risk_score"],
                "status": r["status"] if "status" in r.keys() else "",
                "due_date": r["due_date"] if "due_date" in r.keys() else "",
                "amount": r["amount"] if "amount" in r.keys() else "",
                "created_at": r["created_at"],
                "hits": len(items),
                "high_hits": high,
                "accepted": sum(1 for i in items if i["status"] == "accepted"),
                "dismissed": sum(1 for i in items if i["status"] == "dismissed"),
            })
    return out


def purge_user_reviews(user_id: str) -> int:
    """删掉该用户的全部审查记录（含条款、分享令牌）。返回删除的合同数。"""
    with connect() as conn:
        ids = [r["id"] for r in conn.execute(
            "SELECT id FROM reviews WHERE user_id = ?", (user_id,)).fetchall()]
        for rid in ids:
            conn.execute("DELETE FROM review_items WHERE review_id = ?", (rid,))
            conn.execute("DELETE FROM share_tokens WHERE review_id = ?", (rid,))
            conn.execute("DELETE FROM reviews WHERE id = ? AND user_id = ?", (rid, user_id))
    return len(ids)


def delete_review(rid: str, user_id: str) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM reviews WHERE id = ? AND user_id = ?", (rid, user_id))
        conn.execute("DELETE FROM review_items WHERE review_id = ?", (rid,))
    return cur.rowcount > 0


def stats(user_id: str) -> dict:
    with connect() as conn:
        row = conn.execute(
            """SELECT COUNT(*) n, COALESCE(SUM(total),0) hits, COALESCE(SUM(high),0) high,
                      COALESCE(AVG(risk_score),0) avg_score
               FROM reviews WHERE user_id = ?""",
            (user_id,),
        ).fetchone()
        by_verdict = conn.execute(
            "SELECT verdict, COUNT(*) c FROM reviews WHERE user_id = ? GROUP BY verdict", (user_id,)
        ).fetchall()
    return {
        "reviews": row["n"], "hits": row["hits"], "high": row["high"],
        "avg_score": round(row["avg_score"] or 0),
        "by_verdict": {r["verdict"]: r["c"] for r in by_verdict},
    }


# ------------------------------------------------------------------ 台账与续约提醒

def days_left(due_date: str | None) -> int | None:
    """到期日距今还有几天；负数表示已过期；没设或格式错返回 None。"""
    if not due_date:
        return None
    try:
        return (date.fromisoformat(due_date) - date.today()).days
    except (TypeError, ValueError):
        return None


def set_review_due(rid: str, due_date: str, amount: float | None,
                   user_id: str | None = None) -> tuple[bool, str]:
    """设置合同到期日与金额。due_date 为空表示清空；格式必须是 YYYY-MM-DD。"""
    due_date = (due_date or "").strip()
    if due_date:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            return False, "到期日格式应为 YYYY-MM-DD"
    if amount is not None and amount < 0:
        return False, "金额不能为负"
    with connect() as conn:
        cur = conn.execute(
            "UPDATE reviews SET due_date = ?, amount = ? WHERE id = ? AND user_id = ?",
            (due_date or None, amount, rid, user_id),
        )
    return (cur.rowcount > 0, "" if cur.rowcount else "审查记录不存在")


def ledger(user_id: str, horizon: int = 90) -> dict:
    """合同台账：全部合同按到期日排序，并算出统计与临期/已过期清单。

    horizon（天）是"临期"的窗口，默认 90 天——足够覆盖采购/法务提前开工单的周期。
    没有到期日的记录排在最后，单列 no_due 计数，不假装它是"不急"。
    """
    with connect() as conn:
        rows = conn.execute(
            "SELECT id,title,vendor,source,doc_type,verdict,risk_score,total,high,mid,low,"
            "status,due_date,amount,created_at FROM reviews WHERE user_id = ? "
            "ORDER BY (due_date IS NULL), due_date ASC, created_at DESC",
            (user_id,),
        ).fetchall()
    from .renewal import decide as _decide
    out = []
    for r in rows:
        d = dict(r)
        d["days_left"] = days_left(d.get("due_date"))
        d["renewal"] = _decide(d, near_days=horizon)
        out.append(d)
    dated = [r for r in out if r["days_left"] is not None]
    expiring = [r for r in dated if 0 <= r["days_left"] <= horizon]
    overdue = [r for r in dated if r["days_left"] < 0]
    stats = {
        "contracts": len(out),
        "amount_total": round(sum((r.get("amount") or 0) for r in out), 2),
        "amount_dated": round(sum((r.get("amount") or 0) for r in dated), 2),
        "expiring": len(expiring),
        "overdue": len(overdue),
        "unsigned": sum(1 for r in out if (r.get("status") or "open") != "signed"),
        "high_risk": sum(1 for r in out if (r.get("high") or 0) > 0),
        "no_due": len(out) - len(dated),
    }
    return {"stats": stats, "rows": out, "expiring": expiring, "overdue": overdue,
            "horizon": horizon}


# ------------------------------------------------------------------ Badcase

def add_badcase(review_id: str, rule_id: str, kind: str, note: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO badcases (id,review_id,rule_id,kind,note,created_at) VALUES (?,?,?,?,?,?)",
            (_uid(), review_id, rule_id, kind, note, time.time()),
        )


def list_badcases(limit: int = 50) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT b.*, r.title FROM badcases b LEFT JOIN reviews r ON r.id = b.review_id "
            "ORDER BY b.created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


# --------------------------------------------------------------------------
# Playbook：客户自己的审查口径（细项开关 + 自定义规则）
# 设计取舍：这里只做「命中层的取舍」，不改检测信号本身 —— 让客户能改口径，
# 但不能把系统改坏；命中与否仍由 rules.py 决定，配置只决定「报不报」。
# --------------------------------------------------------------------------

def get_rule_prefs(user_id: str) -> dict:
    with connect() as conn:
        rows = conn.execute(
            "SELECT rule_id, enabled FROM rule_prefs WHERE user_id = ?", (user_id,)
        ).fetchall()
    return {r["rule_id"]: bool(r["enabled"]) for r in rows}


def set_rule_prefs(user_id: str, prefs: dict) -> dict:
    now = time.time()
    with connect() as conn:
        for rid, enabled in prefs.items():
            conn.execute(
                "INSERT INTO rule_prefs (user_id, rule_id, enabled, updated_at) VALUES (?,?,?,?) "
                "ON CONFLICT(user_id, rule_id) DO UPDATE SET enabled=excluded.enabled, "
                "updated_at=excluded.updated_at",
                (user_id, rid, 1 if enabled else 0, now),
            )
    return get_rule_prefs(user_id)


def list_custom_rules(user_id: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM custom_rules WHERE user_id = ? ORDER BY created_at", (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def add_custom_rule(user_id: str, title: str, keywords: str, layer: str,
                    severity: str, suggestion: str = "") -> dict:
    cid = "C" + uuid.uuid4().hex[:6]
    with connect() as conn:
        conn.execute(
            "INSERT INTO custom_rules (id,user_id,title,keywords,layer,severity,suggestion,"
            "enabled,created_at) VALUES (?,?,?,?,?,?,?,1,?)",
            (cid, user_id, title, keywords, layer, severity, suggestion, time.time()),
        )
    return {"id": cid, "title": title, "keywords": keywords, "layer": layer,
            "severity": severity, "suggestion": suggestion, "enabled": 1}


def delete_custom_rule(user_id: str, cid: str) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "DELETE FROM custom_rules WHERE id = ? AND user_id = ?", (cid, user_id)
        )
        return cur.rowcount > 0


def update_review_report(review_id: str, report: dict[str, Any], item: dict[str, Any] | None = None) -> bool:
    """把重算后的报告写回，并可补一条被恢复的条款。

    只更新报告相关列（verdict/risk_score/total/high/mid/low/report），不碰文本、
    到期日、状态——恢复一条误删的条款，不应该顺带改掉别的字段。
    """
    verdict = (report.get("verdict") or {}).get("code", "")
    counts = report.get("counts") or {}
    with connect() as conn:
        cur = conn.execute(
            """UPDATE reviews SET verdict=?, risk_score=?, total=?, high=?, mid=?, low=?,
                   report=?, doc_type=?
               WHERE id=?""",
            (
                verdict, report.get("risk_score", 0),
                counts.get("high", 0) + counts.get("mid", 0) + counts.get("low", 0),
                counts.get("high", 0), counts.get("mid", 0), counts.get("low", 0),
                json.dumps(report, ensure_ascii=False), report.get("doc_type", ""), review_id,
            ),
        )
        if cur.rowcount == 0:
            return False
        if item:
            conn.execute(
                """INSERT INTO review_items (id,review_id,rule_id,layer,severity,quote,signals,suggestion,kept)
                   VALUES (?,?,?,?,?,?,?,?,1)""",
                (
                    _uid(), review_id, item.get("rule_id", ""), item.get("layer", ""),
                    item.get("severity", ""), item.get("quote", ""),
                    json.dumps(item.get("matched_signals", []), ensure_ascii=False),
                    item.get("suggestion", ""),
                ),
            )
    return True
