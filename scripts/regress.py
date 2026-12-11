"""埋雷样张回归：3 份人造合同 × 15 条预期命中，一条命令看出有没有退步。

两种模式：
- 本地（默认）：直接跑 src.detector，不联网、不需要 key，改信号词后立刻能跑。
- 线上（--api URL）：走真实接口（登录 → 上传 → 读报告），验证部署后的行为一致。

用法：
    python scripts/regress.py
    python scripts/regress.py --api http://47.116.143.103/clauseguard

退出码：0 = 全部命中；1 = 有退步（缺哪条、哪份合同，逐行打印）。

注意：三份合同是**人造样张**（tests/fixtures_contracts.py），只用于回归，
不是任何厂商的真实协议，不能当证据或准确率样本引用。
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import sys

try:  # Windows 控制台默认 GBK，打印 ✅ 会直接崩，先切 UTF-8
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.fixtures_contracts import CONTRACTS  # noqa: E402


def run_local() -> int:
    from src.detector import detect
    from src.doc_type import classify
    from src.verdict import summarize

    bad = 0
    print(f"{'合同':<16}{'应抓':>4}{'实抓':>6}{'漏':>4}  结论")
    for name, (text, expected) in CONTRACTS.items():
        got = {f["rule_id"] for f in detect(text)}
        missing = expected - got
        # 必须显式传文档类型：summarize 默认 None 会被当成 unknown，
        # 结论会变成「信息不足」，和线上（带抬头的 MSA → reject/negotiate）不一致。
        v = summarize(detect(text), classify(text))
        verdict = (v.get("verdict") or {}).get("code", "-")
        print(f"{name:<16}{len(expected):>4}{len(got & expected):>6}{len(missing):>4}  {verdict}")
        for rid in sorted(missing):
            print(f"    ✗ 漏抓 {rid}")
        bad += len(missing)
    print()
    print("结果：" + ("全部命中 ✅" if not bad else f"漏 {bad} 条 ❌"))
    return 0 if not bad else 1


def _post(url: str, path: str, payload: dict, opener) -> dict:
    req = urllib.request.Request(url + path, method="POST",
                                 data=json.dumps(payload).encode())
    req.add_header("Content-Type", "application/json")
    with opener.open(req, timeout=40) as r:
        return json.loads(r.read() or b"{}")


def run_api(base: str) -> int:
    import http.cookiejar

    base = base.rstrip("/")
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    _post(base, "/api/auth/login",
          {"email": "demo@clauseguard.cn", "password": "demo123456"}, opener)

    bad = 0
    print(f"{'合同':<16}{'应抓':>4}{'实抓':>6}{'漏':>4}  结论")
    for name, (text, expected) in CONTRACTS.items():
        r = _post(base, "/api/reviews", {
            # 显式关掉模型精修：这条脚本验的是「规则该抓的有没有抓到」，
            # 一旦走 LLM，模型超时/限流会让断言随机变红（12:51 就红过一次）。
            "refine": False,
            "title": f"回归-{name}", "filename": f"{name}.txt",
            "data_b64": base64.b64encode(text.encode()).decode(),
        }, opener)
        res = r.get("result") or {}
        got = {f["rule_id"] for f in (res.get("findings") or [])}
        missing = expected - got
        vv = res.get("verdict") or {}
        code = vv.get("code") if isinstance(vv, dict) else str(vv)
        print(f"{name:<16}{len(expected):>4}{len(got & expected):>6}{len(missing):>4}  {code or '-'}")
        for rid in sorted(missing):
            print(f"    ✗ 漏抓 {rid}")
        bad += len(missing)
        if r.get("id"):
            req = urllib.request.Request(f"{base}/api/reviews/{r['id']}", method="DELETE")
            try:
                opener.open(req, timeout=20).read()
            except Exception:  # 清理失败不影响回归结论
                pass
    print()
    print("结果：" + ("全部命中 ✅" if not bad else f"漏 {bad} 条 ❌"))
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="", help="线上地址，例如 http://<host>/clauseguard")
    a = ap.parse_args()
    return run_api(a.api) if a.api else run_local()


if __name__ == "__main__":
    raise SystemExit(main())
