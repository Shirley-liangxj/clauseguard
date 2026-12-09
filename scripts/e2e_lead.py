"""T-003 端到端验收（lead 独立跑，不使用执行 AI 的测试）。

起一个临时实例（端口 8012，独立 DB），按用户明早的路径走一遍：
注册 → 用样例审查 → 改状态到已签署 → 生成分享链接 → 未登录读分享 → 未登录尝试改状态（应 401）
→ 两版对比 → 导出 docx。每步打印 通过/未过，退出码非 0 表示有硬伤。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = 8012
BASE = f"http://127.0.0.1:{PORT}"
TMP = ROOT / "data" / "tmp" / "e2e_lead"
results: list[tuple[str, bool, str]] = []


def req(method: str, path: str, body=None, cookie: str | None = None, raw: bool = False):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        r.add_header("Content-Type", "application/json")
    if cookie:
        r.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            payload = resp.read()
            return resp.status, (payload if raw else json.loads(payload or b"{}")), resp.headers
    except urllib.error.HTTPError as e:
        payload = e.read()
        try:
            return e.code, json.loads(payload or b"{}"), e.headers
        except Exception:
            return e.code, payload, e.headers


def check(name: str, ok: bool, ev: str = "") -> None:
    results.append((name, ok, ev))


def main() -> int:
    TMP.mkdir(parents=True, exist_ok=True)
    db = TMP / "e2e.db"
    db.unlink(missing_ok=True)
    env = {**os.environ, "CG_DB_PATH": str(db), "CG_ALLOW_REGISTER": "1",
           "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    boot = (
        "import pathlib, src.store as store, uvicorn;"
        f"store.DB_PATH = pathlib.Path(r'{db}');"
        "store.init_db();"
        "from web.app import app;"
        f"uvicorn.run(app, host='127.0.0.1', port={PORT}, log_level='warning')"
    )
    proc = subprocess.Popen([sys.executable, "-c", boot], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        for _ in range(60):
            try:
                if req("GET", "/api/health")[0] == 200:
                    break
            except Exception:
                time.sleep(0.5)
        else:
            print("服务没起来"); return 2

        st, body, hdrs = req("POST", "/api/auth/register", {"email": f"lead{int(time.time())}@t.dev", "password": "Passw0rd!x", "name": "黎验收", "company": "测试采购部"})
        check("注册并登录", st == 200 and "cg_session" in str(hdrs.get("Set-Cookie")), f"{st} {body}")
        cookie = (hdrs.get("Set-Cookie") or "").split(";")[0]

        st, samples, _ = req("GET", "/api/samples")
        sid = (samples.get("samples") or samples)[0]["id"] if isinstance(samples, (dict, list)) else None
        st, body, _ = req("POST", "/api/reviews", {"sample_id": sid, "refine": False, "title": "验收-张三SaaS采购协议"}, cookie)
        check("用样例生成审查", st == 200 and body.get("id"), f"{st} id={body.get('id')} verdict={(body.get('report') or {}).get('verdict')}")
        rid = body.get("id")

        st, body, _ = req("GET", f"/api/reviews/{rid}", cookie=cookie)
        check("新记录初始状态 open", body.get("status") == "open", f"status={body.get('status')}")

        st, body, _ = req("PUT", f"/api/reviews/{rid}/status", {"status": "signed"}, cookie)
        check("跳步 open→signed 被拒", st == 400, f"{st} {body}")
        st, body, _ = req("PUT", f"/api/reviews/{rid}/status", {"status": "negotiating"}, cookie)
        ok1 = st == 200
        st, body, _ = req("PUT", f"/api/reviews/{rid}/status", {"status": "signed"}, cookie)
        check("推进 open→negotiating→signed", ok1 and st == 200, f"{st} {body}")
        st, body, _ = req("PUT", f"/api/reviews/{rid}/status", {"status": "signed"}, cookie)
        check("signed 是终态，再推进被拒", st == 400, f"{st} {body}")

        st, body, _ = req("POST", f"/api/reviews/{rid}/share", {}, cookie)
        token = body.get("token")
        check("生成分享链接", st == 200 and bool(token), f"{st} token={str(token)[:8]}…")

        st, body, _ = req("GET", f"/api/share/{token}")
        check("未登录可只读分享", st == 200 and body.get("id") == rid, f"{st}")
        st, page, _ = req("GET", f"/share/{token}", raw=True)
        check("分享页 HTML 可打开", st == 200 and b"<html" in page.lower(), f"{st} {len(page)}B")

        st, body, _ = req("PUT", f"/api/reviews/{rid}/status", {"status": "negotiating"})
        check("未登录不能改状态", st == 401, f"{st}")
        st, body, _ = req("PUT", f"/api/reviews/{rid}/items/R01/status", {"status": "flagged"})
        check("未登录不能改条款状态", st == 401, f"{st}")

        st, body, _ = req("GET", f"/api/reviews/{rid}/compare", cookie=cookie)
        check("首版没有上一版，available=False", st == 200 and body.get("available") is False, f"{st} available={body.get('available')}")

        ids = [x["id"] for x in (req("GET", "/api/samples")[1].get("samples") or [])]
        other = ids[1] if len(ids) > 1 else sid
        st, body, _ = req("POST", "/api/reviews", {"sample_id": other, "refine": False, "title": "验收-张三SaaS采购协议"}, cookie)
        rid2 = body.get("id")
        st, body, _ = req("GET", f"/api/reviews/{rid2}/compare", cookie=cookie)
        resolved = body.get("resolved") or body.get("fixed") or []
        check("同 title 第二版能对比出变化", st == 200 and body.get("available") is True,
              f"{st} available={body.get('available')} resolved={len(resolved)} delta={body.get('delta') or body.get('changes')}")
        st, raw, _ = req("GET", f"/api/reviews/{rid}/export.docx", cookie=cookie, raw=True)
        check("导出 Word 可下载", st == 200 and raw[:2] == b"PK", f"{st} {len(raw)}B")
        st, page, _ = req("GET", "/app", cookie=cookie, raw=True)
        check("工作台页面可打开", st == 200 and b"<html" in page.lower(), f"{st}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(TMP, ignore_errors=True)

    print("T-003 端到端验收（独立实例 :8012）\n" + "-" * 64)
    for name, ok, ev in results:
        print(f"{'通过' if ok else '未过'}  {name}\n      证据: {ev}")
    bad = [r for r in results if not r[1]]
    print("-" * 64)
    print(f"总判定：{len(results) - len(bad)}/{len(results)} 通过" + ("，硬伤已清零。" if not bad else "，有硬伤。"))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
