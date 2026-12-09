"""T-003 验收检查：把 docs/12 §4 的五条判据变成一条命令。

    python scripts/accept_t003.py

只读检查，不改仓库、不起服务、不联网。每条给出 通过/未过 + 证据原文，
方便「他说做完了」和「真的做完了」之间当场对账。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER_COMMIT = "a39ab6f"          # 下达执行令的那次提交，之后才算今晚的活
MIN_TESTS = 80                    # 判据①：全绿且例数 >= 80
MIN_SHOTS = 3                     # 判据③：今晚新增截图 >= 3 张


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows 控制台默认 GBK


def run(args: list[str]) -> tuple[int, str]:
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}  # 子进程默认 GBK，打印 ✅ 会炸
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def git(*args: str) -> str:
    return run(["git", *args])[1].strip()


def main() -> int:
    rows: list[tuple[str, bool, str]] = []

    # ① 全量测试
    code, out = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"])
    m = re.search(r"Ran (\d+) tests?", out)
    n = int(m.group(1)) if m else 0
    rows.append(("① 测试全绿且 >= %d 例" % MIN_TESTS, code == 0 and n >= MIN_TESTS,
                 f"exit={code} ran={n} " + ("OK" if "OK" in out.splitlines()[-1:] else out.strip().splitlines()[-1] if out.strip() else "")))

    # ② 自检
    code, out = run([sys.executable, "scripts/selfcheck.py"])
    last = [ln for ln in out.strip().splitlines() if ln.strip()]
    rows.append(("② selfcheck 退出码 0", code == 0, f"exit={code} | {last[-1] if last else '(无输出)'}"))

    # ③ 今晚新增截图
    shots = sorted(p.name for p in (ROOT / "docs" / "screenshots").glob("e2e-*.png")
                   if git("log", "-1", "--format=%H", "--", f"docs/screenshots/{p.name}") and
                   git("rev-list", "-1", f"{ORDER_COMMIT}..HEAD", "--", f"docs/screenshots/{p.name}"))
    rows.append(("③ 今晚新增 e2e 截图 >= %d 张" % MIN_SHOTS, len(shots) >= MIN_SHOTS,
                 f"新增 {len(shots)} 张: {', '.join(shots) or '(无)'}"))

    # ④ 今晚提交数与工作树
    count = int(git("rev-list", "--count", f"{ORDER_COMMIT}..HEAD") or 0)
    dirty = git("status", "--porcelain")
    rows.append(("④ 今晚 >= 4 条提交且工作树干净", count >= 4 and not dirty,
                 f"提交 {count} 条；未提交 {len(dirty.splitlines())} 项"))

    # ④b 界面是否真的有 diff（防"文档冒充实现"）
    web = git("diff", "--stat", f"{ORDER_COMMIT}..HEAD", "--", "web/", "src/store.py")
    rows.append(("④b web/ 与 src/store.py 有改动", bool(web), web.splitlines()[-1] if web else "(无 diff，疑似只用文档交差)"))

    # ⑤ 实现文档与实际一致：M1/M2/M4 的可见载体是否都在
    app_js = (ROOT / "web/static/js/app.js").read_text(encoding="utf-8", errors="replace") if (ROOT / "web/static/js/app.js").exists() else ""
    app_py = (ROOT / "web/app.py").read_text(encoding="utf-8", errors="replace") if (ROOT / "web/app.py").exists() else ""
    store = (ROOT / "src/store.py").read_text(encoding="utf-8", errors="replace") if (ROOT / "src/store.py").exists() else ""
    marks = {
        "M1 已签署状态": "signed" in store,
        "M1 工作台搜索": "搜索" in app_js or "search" in app_js.lower(),
        "M2 分享路由": "/share" in app_py,
        "M2 导出 PDF": "print(" in app_js or "window.print" in app_js,
        "M4 两版对比": "上一版" in app_js,
    }
    rows.append(("⑤ 实现载体齐全（文档没吹牛）", all(marks.values()),
                 " ".join(f"{k}{'✓' if v else '✗'}" for k, v in marks.items())))

    ok = all(r[1] for r in rows)
    print(f"T-003 验收（基线 {ORDER_COMMIT}）\n" + "-" * 60)
    for name, passed, ev in rows:
        print(f"{'通过' if passed else '未过'}  {name}\n      证据: {ev}")
    print("-" * 60)
    print("总判定：" + ("全部通过，可以按 T-003 的承诺对外说。" if ok else "未通过——不能对外说这四项已完成。"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
