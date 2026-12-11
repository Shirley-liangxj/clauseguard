"""澄雾 Clarity Web 应用（产品版）。

页面：/ 落地页 · /login 登录 · /app 工作台（单页应用）
接口：/api/auth/* 、/api/reviews/* 、/api/meta/*
"""
from __future__ import annotations

import base64
import json
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT))

from src import store                                        # noqa: E402
from src.auth import COOKIE, current_user, login, register    # noqa: E402
from src.detector import detect                              # noqa: E402
from src.doc_type import DocType, classify                            # noqa: E402
from src.ingest import _normalize, extract_text               # noqa: E402
from src.llm import _load_config, llm_available, refine_detailed   # noqa: E402
from src.report import render_json                           # noqa: E402
from src.rule_extras import EXTRAS                           # noqa: E402
from src.rules import RULES, RULES_BY_ID, SEVERITY_ORDER      # noqa: E402
from src.taxonomy import (                                   # noqa: E402
    LAYERS, SUBCLASSES, doc_type_zh, layer_name, subclass_name,
)

from src.verdict import MUST_TALK, _VERDICT as VERDICT_LABELS, apply_completeness_gate, summarize  # noqa: E402

RAW_DIR = ROOT / "data" / "contracts" / "raw"
REPORT_DIR = ROOT / "data" / "reports"
STATIC = Path(__file__).resolve().parent / "static"

app = FastAPI(title="澄雾 Clarity", docs_url="/api/docs", openapi_url="/api/openapi.json")

# ---------------------------------------------------------------- 公网演示保护
PUBLIC_DEMO = os.environ.get("CLAUSEGUARD_PUBLIC", "0") == "1"
LLM_DAILY_CAP = int(os.environ.get("CLAUSEGUARD_LLM_DAILY", "200"))
_usage = {"day": "", "total": 0}


def _guard_llm(refine: bool) -> None:
    if not PUBLIC_DEMO or not refine:
        return
    today = time.strftime("%Y-%m-%d")
    if _usage["day"] != today:
        _usage.update(day=today, total=0)
    if _usage["total"] >= LLM_DAILY_CAP:
        raise HTTPException(429, f"今天全站的精修额度（{LLM_DAILY_CAP} 次）用完了，明天再来；纯关键词模式仍然免费不限量。")
    _usage["total"] += 1


_SAMPLES = [
    ("zoom-terms", "Zoom 客户协议", "Zoom", "最对口的 B2B 主协议"),
    ("asana-terms", "Asana 用户条款", "Asana", "终端用户条款（用来演示缺失文档告警）"),
    ("microsoft-services-agreement", "Microsoft 服务协议", "Microsoft", "另一家国际大厂的消费者条款"),
    ("dpa-sample", "数据处理附录（DPA）样例", "示例供应商", "第二类可审文档：只查数据条款六件事"),
]


def _sample_meta() -> list[dict]:
    out = []
    for sid, label, vendor, note in _SAMPLES:
        p = RAW_DIR / f"{sid}.txt"
        if not p.exists():
            continue
        text = _normalize(p.read_text(encoding="utf-8", errors="replace"))
        dt = classify(text)
        out.append({
            "id": sid, "label": label, "vendor": vendor, "note": note,
            "chars": len(text), "doc_type": dt.type, "doc_type_zh": doc_type_zh(dt.type),
        })
    return out


# ---------------------------------------------------------------- 核心：审一份文本

def _review(text: str, refine: bool, source: str = "") -> dict:
    t0 = time.perf_counter()
    doctype = classify(text)
    candidates = detect(text)
    detail = refine_detailed(candidates, doctype.type) if refine else {
        "findings": candidates, "dropped": [], "used_llm": False, "llm_skip": "not_requested",
    }
    findings = detail["findings"]
    payload = render_json(text, findings, doctype, source)
    summary = summarize(findings, doctype.type)

    for f in payload["findings"]:
        f["layer_name"] = layer_name(f["layer"])
        f["subclass_name"] = subclass_name(f["subclass"])
        f["severity_order"] = SEVERITY_ORDER[f["severity"]]
        f["is_must_talk"] = f["rule_id"] in MUST_TALK
        f["market"] = RULES_BY_ID.get(f["rule_id"], {}).get("market", "")
    payload["findings"].sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["rule_id"]))

    for d in detail["dropped"]:
        d["layer_name"] = layer_name(d["layer"])
        d["subclass_name"] = subclass_name(d.get("subclass", ""))
        d["reason"] = d.get("reason") or "模型判定为误报"

    # verdict 用 payload 里那份（已被完整性核查压过），不能再拿 summary 的覆盖：
    # 否则「金额大小写不一致」的合同在这里又被写成「风险较低，可签」。
    return {
        **payload, "ok": True, "source": source,
        "verdict": payload["verdict"], "counts": summary["counts"],
        "total": summary["total"], "risk_score": summary["risk_score"],
        "by_layer": summary["by_layer"], "top3": [f["rule_id"] for f in summary["top3"]],
        "before_count": len(candidates),
        "before_ids": sorted({c["rule_id"] for c in candidates},
                             key=lambda r: [x["id"] for x in RULES].index(r)),
        "dropped": detail["dropped"], "used_llm": detail["used_llm"],
        # 为什么没精修：disabled(欠费/主动停用) / no_key / failed / not_requested
        "llm_skip": detail.get("llm_skip"),
        "chars": len(text), "doc_type": doctype.type, "doc_type_zh": doc_type_zh(doctype.type),
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


def _apply_playbook(result: dict, text: str, user_id: str) -> dict:
    """按客户自己的审查口径裁剪结果。

    两件事：① 客户关掉的细项不再报（不删记录，只从"报给你的清单"里拿掉）；
    ② 客户自己加的关键词规则追加进结果。检测信号本身不动 —— 客户能改口径，
    但改不坏系统；关掉的项仍可在"已排除"里看到，便于复核。
    """
    prefs = store.get_rule_prefs(user_id) if user_id else {}
    disabled = {rid for rid, on in prefs.items() if not on}
    findings = [f for f in result.get("findings", []) if f.get("rule_id") not in disabled]

    customs = [c for c in store.list_custom_rules(user_id) if c.get("enabled")] if user_id else []
    low = text.lower()
    for c in customs:
        kws = [k.strip() for k in str(c["keywords"]).replace("，", ",").split(",") if k.strip()]
        hit = next((k for k in kws if k.lower() in low), None)
        if not hit:
            continue
        i = low.find(hit.lower())
        seg = text[max(0, i - 120): i + len(hit) + 120].strip()
        findings.append({
            "rule_id": c["id"], "name": c["title"], "severity": c["severity"],
            "layer": c["layer"], "subclass": "", "quote": seg,
            "matched_signals": [hit], "signals": [hit],
            "suggestion": c.get("suggestion") or "按贵司口径人工确认",
            "custom": True,
        })

    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["rule_id"]))
    for f in findings:
        f["layer_name"] = layer_name(f["layer"])
        f["subclass_name"] = subclass_name(f.get("subclass", ""))
        f["severity_order"] = SEVERITY_ORDER[f["severity"]]
        f["is_must_talk"] = f["rule_id"] in MUST_TALK
        f["market"] = RULES_BY_ID.get(f["rule_id"], {}).get("market", "")

    summary = summarize(findings, result.get("doc_type", ""))
    # Playbook 裁剪后重算结论，但完整性高危项仍在（它与 R01–R18 是两条判据），
    # 必须重新压一次，否则客户关掉几个细项就把「金额不一致」抹成「可签」。
    gated = apply_completeness_gate(
        summary["verdict"], (result.get("completeness_summary") or {}).get("high_risk_count", 0))
    result.update({
        "findings": findings, "total": summary["total"], "counts": summary["counts"],
        "verdict": gated, "risk_score": summary["risk_score"],
        "by_layer": summary["by_layer"], "top3": [f["rule_id"] for f in summary["top3"]],
        "playbook": {"disabled": len(disabled), "custom": len(customs),
                     "removed": len(result.get("findings", [])) - len(findings) + len(customs)},
    })
    return result


def _persist(user_id: str, title: str, vendor: str, source: str, text: str, result: dict,
             due_date: str = "", amount: float | None = None) -> str:
    items = []
    for f in result["findings"]:
        items.append({
            "rule_id": f["rule_id"], "layer": f["layer"], "severity": f["severity"],
            "quote": f.get("quote", ""), "signals": f.get("signals", []),
            "suggestion": f.get("suggestion", ""), "kept": True,
        })
    for d in result.get("dropped", []):
        items.append({
            "rule_id": d["rule_id"], "layer": d["layer"], "severity": d["severity"],
            "quote": d.get("quote", ""), "signals": d.get("signals", []),
            "suggestion": d.get("suggestion", ""), "kept": False,
        })
    return store.save_review(user_id, {
        "title": title, "vendor": vendor, "source": source,
        "doc_type": result["doc_type"], "chars": result["chars"],
        "verdict": result["verdict"]["code"], "risk_score": result["risk_score"],
        "total": result["total"], "high": result["counts"].get("high", 0),
        "mid": result["counts"].get("medium", 0), "low": result["counts"].get("low", 0),
        "mode": "llm" if result["used_llm"] else "keyword",
        "elapsed_ms": result["elapsed_ms"], "text": text, "report": result, "items": items,
        "due_date": due_date, "amount": amount,
    })


# ---------------------------------------------------------------- 启动：建库 + 演示数据

def _seed_reviews(user_id: str) -> None:
    """给演示账号铺三份样例的审查记录（后台跑，不阻塞启动）。"""
    try:
        for sid, label, vendor, _note in _SAMPLES:
            p = RAW_DIR / f"{sid}.txt"
            if not p.exists():
                continue
            text = _normalize(p.read_text(encoding="utf-8", errors="replace"))
            try:
                result = _review(text, True, "sample")
            except Exception:  # noqa: BLE001  模型不可用时退回关键词
                result = _review(text, False, "sample")
            _persist(user_id, label, vendor, "sample", text, result)
    except Exception as e:  # noqa: BLE001
        print("[seed] 演示数据生成失败:", e)


def _seed() -> None:
    store.init_db()
    user = store.get_user_by_email("demo@clauseguard.cn")
    if not user:
        register("demo@clauseguard.cn", "demo123456", "演示账号", "示例科技有限公司", "采购负责人")
        user = store.get_user_by_email("demo@clauseguard.cn")
    if not user:
        return
    if store.list_reviews(user["id"], limit=1):
        return
    threading.Thread(target=_seed_reviews, args=(user["id"],), daemon=True).start()


@app.on_event("startup")
def _startup() -> None:
    # 2026-12-11 事故后加：启动先体检，坏库不要带病对外。
    # 走 quick_check（只做启动快筛）；失败一律拒启，线上没有"放行"开关。
    # CLAUSEGUARD_ALLOW_CORRUPT=1 只允许在本机抢救场景用（且必须 CLAUSEGUARD_PUBLIC!=1），
    # 放行后应用仍是可读写的——所以它不是"只读导出模式"，导出请用
    # `python scripts/export_db.py --db <备份文件> --out dump.json`（打开方式 mode=ro）。
    _db_health_gate()
    _seed()


_RE_LEAKED_PAGE = __import__("re").compile(r"Page \d+ is never used")


def only_leaked_pages(check_output: str) -> bool:
    """quick_check 输出里是否只包含"泄漏的空闲页"这类无害警告。

    真实坏页长这样（2026-12-11 事故原文）：
      Page 90: btreeInitPage() returns error code 11
      On tree page 108 cell 0: 2nd reference to page 98
      Page 49: invalid page number 218103808
      database disk image is malformed
    这些一律不许放行。
    """
    lines = [ln.strip() for ln in check_output.splitlines() if ln.strip()]
    if not lines:
        return False
    for ln in lines:
        if ln == "*** in database main ***":
            continue
        if _RE_LEAKED_PAGE.match(ln):
            continue
        return False
    return True


def _db_health_gate() -> None:
    import os as _os

    from src import store as _store

    try:
        with _store.connect() as conn:
            res = conn.execute("PRAGMA quick_check").fetchone()[0]
    except Exception as exc:  # noqa: BLE001
        res = f"connect failed: {exc}"
    if res == "ok":
        print("[db] quick_check ok", flush=True)
        return
    # 只有"泄漏的空闲页"不算坏：integrity_check 对这类页通常仍是 ok，
    # 真实事故的坏页长这样：btreeInitPage() returns error code 11 / 2nd reference to page /
    # invalid page number / malformed。2026-12-11 15:17 就是因为把 never used 当坏页，
    # 误拦了一个实际可用的库，线上又停了一次。
    if only_leaked_pages(str(res)):
        print("[db] quick_check 只有泄漏空闲页（无害），继续启动", flush=True)
        return
    msg = f"[db] quick_check FAILED: {str(res)[:300]}"
    print(msg, flush=True)
    if _os.environ.get("CLAUSEGUARD_ALLOW_CORRUPT") == "1" and _os.environ.get("CLAUSEGUARD_PUBLIC") != "1":
        print("[db] CLAUSEGUARD_ALLOW_CORRUPT=1（本机抢救），继续启动；线上禁止这样起", flush=True)
        return
    if _os.environ.get("CLAUSEGUARD_ALLOW_CORRUPT") == "1":
        raise RuntimeError(msg + "；CLAUSEGUARD_PUBLIC=1 时不允许放行，坏库不得对外提供服务")
    raise RuntimeError(msg + "；拒绝启动。抢救流程见 docs/12「线上库损坏」")


# ---------------------------------------------------------------- 页面

def _page(name: str) -> FileResponse:
    return FileResponse(STATIC / name, media_type="text/html; charset=utf-8")


@app.get("/")
def landing(request: Request):
    if current_user(request):
        return RedirectResponse("/app")
    return _page("landing.html")


@app.get("/login")
def login_page():
    return _page("login.html")


@app.get("/app")
def app_page(request: Request):
    if not current_user(request):
        # 演示直达：/app?demo=1 自动以演示账号登录（分享链接、截图、面试演示用）
        if request.query_params.get("demo") == "1":
            user = store.get_user_by_email("demo@clauseguard.cn")
            if user:
                resp = RedirectResponse(request.url.path)
                _set_cookie(resp, store.create_session(user["id"]))
                return resp
        return RedirectResponse("login")
    return _page("app.html")


@app.get("/share/{token}")
def share_page(token: str):
    """只读分享页：同一个 app.html + 同一套报告渲染，未知 token 给失效页。"""
    if not store.get_review_by_token(token):
        return HTMLResponse(
            "<!doctype html><meta charset='utf-8'><title>链接已失效</title>"
            "<div style='font-family:system-ui;max-width:560px;margin:120px auto;text-align:center'>"
            "<h1 style='font-size:22px'>分享链接不存在或已失效</h1>"
            "<p style='color:#66707A'>请让分享者重新生成链接。</p>"
            "<a href='/' style='color:#17415C'>返回首页</a></div>",
            status_code=404,
        )
    return _page("app.html")


@app.get("/static/{path:path}")
def static_file(path: str):
    f = STATIC / path
    if not f.is_file():
        raise HTTPException(404, "not found")
    return FileResponse(f)


# ---------------------------------------------------------------- 认证

class AuthIn(BaseModel):
    email: str
    password: str
    name: str = ""
    company: str = ""
    role: str = ""


def _set_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(COOKIE, token, httponly=True, samesite="lax", max_age=14 * 86400, path="/")


@app.post("/api/auth/register")
def api_register(body: AuthIn):
    # 公网 demo 挂的是真 key，自助注册 + 无限流 = 任何人注册即可烧额度。
    # 部署时设 CG_ALLOW_REGISTER=0 关掉自助注册，账号由管理员开；默认 1，不影响本地开发。
    if os.environ.get("CG_ALLOW_REGISTER", "1").strip() == "0":
        raise HTTPException(403, "本演示不开放自助注册，请联系管理员开通账号。")
    token, err = register(body.email, body.password, body.name, body.company, body.role)
    if not token:
        raise HTTPException(400, err)
    resp = JSONResponse({"ok": True})
    _set_cookie(resp, token)
    return resp


@app.post("/api/auth/login")
def api_login(body: AuthIn):
    token, err = login(body.email, body.password)
    if not token:
        raise HTTPException(400, err)
    resp = JSONResponse({"ok": True})
    _set_cookie(resp, token)
    return resp


@app.post("/api/auth/logout")
def api_logout(request: Request):
    store.delete_session(request.cookies.get(COOKIE, ""))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


@app.get("/api/me")
def api_me(request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "未登录")
    return {"user": {"id": u["id"], "email": u["email"], "name": u["name"],
                     "company": u["company"], "role": u["role"]},
            "llm": llm_available(),
            "model": _load_config()["model"] if llm_available() else None,
            "stats": store.stats(u["id"])}


class ProfileIn(BaseModel):
    name: str | None = None
    company: str | None = None
    role: str | None = None


class PrefsIn(BaseModel):
    default_mode: str = "fast"
    remind_days: int = 60


@app.patch("/api/me")
def api_update_me(body: ProfileIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "未登录")
    if body.name is not None and not body.name.strip():
        raise HTTPException(400, "名字不能为空")
    upd = store.update_user(u["id"], body.name, body.company, body.role)
    return {"user": {"id": upd["id"], "email": upd["email"], "name": upd["name"],
                     "company": upd["company"], "role": upd["role"]}}


@app.get("/api/prefs")
def api_get_prefs(request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "未登录")
    return store.get_prefs(u["id"])


@app.put("/api/prefs")
def api_set_prefs(body: PrefsIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "未登录")
    mode = body.default_mode if body.default_mode in ("fast", "refine") else "fast"
    days = max(7, min(int(body.remind_days), 365))
    return store.set_prefs(u["id"], mode, days)


@app.get("/api/export")
def api_export(request: Request, format: str = "csv"):
    """导出全部审查记录。CSV 给 Excel 继续加工，JSON 给别的系统对接。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "未登录")
    rows = store.export_rows(u["id"])
    stamp = time.strftime("%Y%m%d")
    if format == "json":
        body = json.dumps(rows, ensure_ascii=False, indent=2, default=str)
        return Response(body, media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="clarity-{stamp}.json"'})
    import csv as _csv
    import io as _io
    buf = _io.StringIO()
    cols = ["id", "name", "doc_type", "verdict", "risk_score", "status", "due_date",
            "amount", "created_at", "hits", "high_hits", "accepted", "dismissed"]
    head = ["编号", "合同名", "文档类型", "结论", "风险分", "合同状态", "到期日", "金额",
            "审查时间", "命中数", "高风险数", "已采纳", "已忽略"]
    w = _csv.writer(buf)
    w.writerow(head)
    for r in rows:
        ts = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created_at"])) if r["created_at"] else ""
        w.writerow([r["id"], r["name"], doc_type_zh(r["doc_type"]),
                    VERDICT_LABELS.get(r["verdict"], {}).get("label", r["verdict"]),
                    r["risk_score"], r["status"], r["due_date"], r["amount"], ts,
                    r["hits"], r["high_hits"], r["accepted"], r["dismissed"]])
    # 带 BOM，Excel 直接打开不乱码
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="clarity-{stamp}.csv"'})


@app.post("/api/data/purge")
def api_purge(request: Request):
    """危险操作：清空当前用户的全部审查记录。前端要求输入确认词。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "未登录")
    n = store.purge_user_reviews(u["id"])
    return {"deleted": n}


# ---------------------------------------------------------------- 审查

class ReviewIn(BaseModel):
    sample_id: str | None = None
    text: str | None = None
    filename: str | None = None
    data_b64: str | None = None
    title: str = ""
    refine: bool = True
    due_date: str = ""            # 可选：到期日 YYYY-MM-DD（台账用）
    amount: float | None = None   # 可选：合同金额（台账用）


@app.post("/api/reviews")
def api_create_review(body: ReviewIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")

    vendor, source, title = "", "paste", body.title
    if body.sample_id:
        p = RAW_DIR / f"{body.sample_id}.txt"
        if not p.exists():
            raise HTTPException(404, "样例不存在")
        text = p.read_text(encoding="utf-8", errors="replace")
        source = "sample"
        meta = next((s for s in _sample_meta() if s["id"] == body.sample_id), {})
        title = title or meta.get("label", body.sample_id)
        vendor = meta.get("vendor", "")
    elif body.data_b64 and body.filename:
        suffix = Path(body.filename).suffix.lower()
        if suffix not in {".txt", ".md", ".docx", ".pdf", ".text"}:
            raise HTTPException(400, f"不支持 {suffix or '该'} 格式，请上传 .txt/.md/.docx/.pdf")
        tmp = REPORT_DIR / f"_up_{u['id']}_{int(time.time()*1000)}{suffix}"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(base64.b64decode(body.data_b64))
        try:
            text = extract_text(tmp)
        except Exception as e:  # noqa: BLE001
            tmp.unlink(missing_ok=True)
            raise HTTPException(400, f"解析失败：{e}") from e
        tmp.unlink(missing_ok=True)
        source = "upload"
        title = title or Path(body.filename).stem
    else:
        text = body.text or ""

    text = _normalize(text)
    if len(text.strip()) < 100:
        raise HTTPException(400, "合同正文太短（< 100 字），请上传完整文件或粘贴更多内容。")

    _guard_llm(body.refine)
    result = _review(text, body.refine, source)
    result = _apply_playbook(result, text, u["id"])
    result.setdefault("dropped_count", len(result.get("dropped") or []))
    result.setdefault("total", len(result.get("findings") or []))
    rid = _persist(u["id"], title or "未命名合同", vendor, source, text, result,
                   due_date=body.due_date, amount=body.amount)
    return {"id": rid, "result": result}


@app.get("/api/reviews")
def api_list_reviews(request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    return {"reviews": store.list_reviews(u["id"]), "stats": store.stats(u["id"])}


@app.get("/api/ledger")
def api_ledger(request: Request, horizon: int = 90):
    """合同台账：到期排序 + 临期/过期清单 + 汇总。horizon 是"临期"窗口天数。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    horizon = max(1, min(int(horizon), 365))
    return store.ledger(u["id"], horizon)


def _shape_review(r: dict) -> dict:
    """T-13：统一 GET 与 POST 的形状。

    存储的 report 就是 POST 时 _review() 的完整结果；review_items 表只是索引。
    所以以 report 为准，表里的行只在 report 缺 findings 时兜底。
    同时给 report 补 dropped_count（dropped 的条数），供页面显示「过滤掉 N 条」。
    """
    rep = dict(r.get("report") or {})
    items = r.get("items") or []
    findings = rep.get("findings") or [it for it in items if it.get("kept") is not False]
    dropped = rep.get("dropped")
    if dropped is None:
        dropped = [it for it in items if it.get("kept") is False]
    rep["findings"] = findings
    rep["dropped"] = dropped
    rep["dropped_count"] = len(dropped)
    result = {**rep}
    result.update({
        "doc_type": rep.get("doc_type") or r.get("doc_type"),
        "risk_score": r.get("risk_score") if r.get("risk_score") is not None else rep.get("risk_score"),
        "chars": r.get("chars") or rep.get("chars"),
        "elapsed_ms": rep.get("elapsed_ms") or r.get("elapsed_ms"),
        "counts": rep.get("counts") or {},
        "findings": findings,
        "dropped": dropped,
        "dropped_count": len(dropped),
        "total": len(findings),
        "used_llm": (r.get("mode") == "llm") or bool(rep.get("used_llm")),
    })
    return {**r, "report": rep, "result": result}


@app.get("/api/reviews/{rid}")
def api_get_review(rid: str, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    r = store.get_review(rid, u["id"])
    if not r:
        raise HTTPException(404, "审查记录不存在")
    return _shape_review(r)


@app.get("/api/reviews/{rid}/summary")
def api_review_summary(rid: str, request: Request):
    """一页纸决策摘要（P-01）：结论 / 灯 / ≤5 条必改 / 定位。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    r = store.get_review(rid, u["id"])
    if not r:
        raise HTTPException(404, "审查记录不存在")
    from src.summary import build

    shaped = _shape_review(r)
    body = shaped.get("result") or shaped.get("report") or {}
    return build(body, title=r.get("title") or "")


@app.get("/api/reviews/{rid}/compare")
def api_compare_review(rid: str, request: Request):
    """同一 title 的上一版对比；没有上一版时返回 available=False。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    d = store.compare_with_previous(rid, u["id"])
    if d is None:
        raise HTTPException(404, "审查记录不存在")
    return d


@app.post("/api/reviews/{rid}/share")
def api_create_share(rid: str, request: Request):
    """签发只读分享 token；分享页只能读，不能改状态。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    token = store.create_share_token(rid, u["id"])
    if not token:
        raise HTTPException(404, "审查记录不存在")
    return {"ok": True, "token": token, "url": f"/share/{token}"}


@app.get("/api/share/{token}")
def api_shared_review(token: str):
    """公开只读接口：不校验登录，只返回报告数据。"""
    r = store.get_review_by_token(token)
    if not r:
        raise HTTPException(404, "分享链接不存在或已失效")
    return {**_shape_review(r), "readonly": True}


@app.delete("/api/reviews/{rid}")
def api_delete_review(rid: str, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    if not store.delete_review(rid, u["id"]):
        raise HTTPException(404, "审查记录不存在")
    return {"ok": True}


@app.get("/api/reviews/{rid}/export.docx")
def api_export_docx(rid: str, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    r = store.get_review(rid, u["id"])
    if not r:
        raise HTTPException(404, "审查记录不存在")
    from src.exportdoc import build_docx

    data = build_docx(r, u)
    fn = f"澄雾-{r['title'][:20]}.docx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{__import__('urllib.parse').parse.quote(fn)}"},
    )


class BadcaseIn(BaseModel):
    review_id: str
    rule_id: str = ""
    kind: str = "miss"
    note: str = ""


@app.post("/api/badcases")
def api_add_badcase(body: BadcaseIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    store.add_badcase(body.review_id, body.rule_id, body.kind, body.note)
    return {"ok": True}


@app.get("/api/badcases")
def api_badcases():
    return {"badcases": store.list_badcases()}


class ItemStatusIn(BaseModel):
    status: str  # open / accepted / flagged / dismissed


@app.put("/api/reviews/{rid}/items/{rule_id}/status")
def api_item_status(rid: str, rule_id: str, body: ItemStatusIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    r = store.get_review(rid, u["id"])
    if not r:
        raise HTTPException(404, "审查记录不存在")
    if not store.set_item_status(rid, rule_id, body.status):
        raise HTTPException(400, "无效的状态值")
    if body.status == "dismissed":
        store.add_badcase(rid, rule_id, "false_positive", "用户在报告页标注")
    return {"ok": True, "status": body.status}


class RestoreIn(BaseModel):
    rule_id: str


@app.post("/api/reviews/{rid}/restore")
def api_restore_dropped(rid: str, body: RestoreIn, request: Request):
    """把模型滤掉的一条条款放回来。

    为什么要这个：精修会误删真阳性（2026-12-11 线上观测到 3 条），
    只给「滤除 N 条」的计数等于让人相信自己没漏；这里让用户能一键还原。
    原文里必须还能重新匹配到这一条，不能只信 dropped 里存的旧信息。
    """
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    r = store.get_review(rid, u["id"])
    if not r:
        raise HTTPException(404, "审查记录不存在")
    rep = r.get("report") or {}
    dropped = rep.get("dropped") or []
    if not any(d.get("rule_id") == body.rule_id for d in dropped):
        raise HTTPException(400, "该条不在被滤除列表里")
    found = next((f for f in detect(r.get("text") or "") if f["rule_id"] == body.rule_id), None)
    if not found:
        raise HTTPException(400, "原文里已匹配不到这一条，可能合同内容被改过")

    found["layer_name"] = layer_name(found["layer"])
    found["subclass_name"] = subclass_name(found["subclass"])
    found["severity_order"] = SEVERITY_ORDER[found["severity"]]
    found["is_must_talk"] = found["rule_id"] in MUST_TALK
    found["market"] = RULES_BY_ID.get(found["rule_id"], {}).get("market", "")

    findings = [f for f in rep.get("findings") or [] if f["rule_id"] != body.rule_id] + [found]
    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["rule_id"]))
    doc = DocType(rep.get("doc_type", "unknown"), rep.get("doc_type_warning") or "")
    new_rep = render_json(r.get("text") or "", findings, doc, source=rep.get("source", ""))
    new_rep["dropped"] = [d for d in dropped if d.get("rule_id") != body.rule_id]
    new_rep["dropped_count"] = len(new_rep["dropped"])
    new_rep["restored"] = (rep.get("restored") or []) + [body.rule_id]
    new_rep["used_llm"] = rep.get("used_llm", False)
    new_rep["before_count"] = rep.get("before_count")
    new_rep["before_ids"] = rep.get("before_ids")

    store.update_review_report(rid, new_rep, found)
    return {"ok": True, "report": new_rep}


class ReviewStatusIn(BaseModel):
    status: str  # negotiating / signed（open 是初态，不需要手动写）


@app.put("/api/reviews/{rid}/status")
def api_review_status(rid: str, body: ReviewStatusIn, request: Request):
    """推进合同状态：open → negotiating → signed，跳步会被 400 拒绝。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    ok, why = store.set_review_status(rid, body.status, u["id"])
    if not ok:
        if why == "审查记录不存在":
            raise HTTPException(404, why)
        raise HTTPException(400, why)
    return {"ok": True, "status": body.status}


# ---------------------------------------------------------------- 元信息

class DueIn(BaseModel):
    due_date: str = ""            # YYYY-MM-DD；空串表示清空
    amount: float | None = None


@app.put("/api/reviews/{rid}/due")
def api_set_due(rid: str, body: DueIn, request: Request):
    """设置到期日与金额（台账/续约提醒）。格式错、金额为负都返回 400。"""
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    ok, err = store.set_review_due(rid, body.due_date, body.amount, u["id"])
    if not ok:
        raise HTTPException(400, err)
    return {"ok": True, "days_left": store.days_left(body.due_date)}


@app.get("/api/health")
def health():
    cfg = _load_config()
    return {"ok": True, "llm": llm_available(),
            "model": cfg["model"] if llm_available() else None, "rules": len(RULES)}


@app.get("/api/samples")
def samples():
    return {"samples": _sample_meta()}


@app.get("/api/rules")
def rules_catalog():
    return {
        "layers": [
            {"id": lid, "name": info["name"], "desc": info["desc"],
             "subclasses": [{"id": k, "name": v} for k, v in SUBCLASSES.items() if k.startswith(lid + ".")]}
            for lid, info in LAYERS.items()
        ],
        "rules": [
            {"id": r["id"], "layer": r["layer"], "subclass": r["subclass"], "title": r.get("name", ""),
             "question": r.get("question", ""), "severity": r["severity"], "ideal": r.get("ideal", ""),
             "market": r.get("market", ""),
             "example": EXTRAS.get(r["id"], {}).get("example", ""),
             "counter": EXTRAS.get(r["id"], {}).get("counter", ""),
             "playbook": EXTRAS.get(r["id"], {}).get("playbook", ""),
             "suggestion": r.get("suggestion", ""), "signals": len(r.get("signals", []))}
            for r in RULES
        ],
    }


class RulePrefsIn(BaseModel):
    disabled: list[str] = []


class CustomRuleIn(BaseModel):
    title: str
    keywords: str
    layer: str = "L1"
    severity: str = "medium"
    suggestion: str = ""


@app.get("/api/rules/settings")
def rules_settings(request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    prefs = store.get_rule_prefs(u["id"])
    return {"disabled": sorted([k for k, v in prefs.items() if not v]),
            "custom": store.list_custom_rules(u["id"])}


@app.put("/api/rules/settings")
def save_rules_settings(body: RulePrefsIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    valid = {r["id"] for r in RULES}
    off = [rid for rid in body.disabled if rid in valid]
    prefs = {r["id"]: (r["id"] not in off) for r in RULES}
    store.set_rule_prefs(u["id"], prefs)
    return {"disabled": sorted(off)}


@app.post("/api/custom-rules")
def add_custom_rule(body: CustomRuleIn, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    title = (body.title or "").strip()
    kws = (body.keywords or "").strip()
    if len(title) < 2 or not kws:
        raise HTTPException(400, "规则名至少 2 个字，关键词不能为空")
    if body.layer not in LAYERS:
        raise HTTPException(400, "审查层不存在")
    if body.severity not in ("high", "medium", "low"):
        raise HTTPException(400, "严重度只能是 high/medium/low")
    return store.add_custom_rule(u["id"], title, kws, body.layer, body.severity,
                                 (body.suggestion or "").strip())


@app.delete("/api/custom-rules/{cid}")
def remove_custom_rule(cid: str, request: Request):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "请先登录")
    if not store.delete_custom_rule(u["id"], cid):
        raise HTTPException(404, "规则不存在")
    return {"ok": True}


@app.get("/api/eval")
def eval_report():
    p = REPORT_DIR / "eval-report.json"
    if not p.exists():
        return {"available": False}
    data = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        records = data.get("records", [])
        summary = {k: v for k, v in data.items() if k != "records"}
    else:  # v2 报告：逐合同列表
        records, summary = data, {}

    def micro(stage: str):
        tp = fp = fn = 0
        for rec in records:
            s = rec.get(stage) or {}
            tp += len(s.get("tp", []))
            fp += len(s.get("fp", []))
            fn += len(s.get("fn", []))
        p_ = tp / (tp + fp) if tp + fp else 0
        r_ = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * p_ * r_ / (p_ + r_) if p_ + r_ else 0
        return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p_, 3),
                "recall": round(r_, 3), "f1": round(f1, 3)}

    return {"available": True, "stages": {"keyword": micro("before"), "llm": micro("after")},
            "records": records, "summary": summary}
