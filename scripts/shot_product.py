"""产品版界面截图（落地页 / 登录 / 工作台 / 规则库 / 评测 / 报告）。

沿用 scripts/screenshot.py 的做法：本机 Chrome headless + 每次全新 profile，
靠 /app?demo=1 的演示直达参数免去登录交互。

用法：
  python -m uvicorn web.app:app --port 8011
  python scripts/shot_product.py            # BASE 环境变量可覆盖
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots" / "product"
BASE = os.environ.get("BASE", "http://127.0.0.1:8011")

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

def latest_review() -> str:
    import sqlite3
    db = ROOT / "data" / "clauseguard.db"
    try:
        c = sqlite3.connect(db)
        row = c.execute("select id from reviews order by created_at desc limit 1").fetchone()
        return row[0] if row else ""
    except Exception:
        return ""


SHOTS = [
    ("01-landing", "/", 3000, 8000),
    ("02-login", "/login", 900, 5000),
    ("03-dashboard", "/app?demo=1", 1150, 8000),
    ("04-new", "/app?demo=1#/new", 1000, 7000),
    ("05-rules", "/app?demo=1#/rules", 1600, 8000),
    ("06-eval", "/app?demo=1#/eval", 1500, 8000),
    ("07-settings", "/app?demo=1#/settings", 900, 6000),
    ("08-review", "/app?demo=1#/review/{rid}", 2400, 9000),
]


def find_browser() -> str:
    for p in CANDIDATES:
        if Path(p).exists():
            return p
    for name in ("chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    raise SystemExit("没找到 Chrome / Edge，无法截图。")


def shoot(browser: str, url: str, out: Path, height: int, budget: int = 8000) -> None:
    prof = tempfile.mkdtemp(prefix="cg-shot-")
    out_abs = str(out.resolve())
    cmd = [
        browser, "--headless=new", "--no-sandbox", "--disable-gpu",
        "--disable-crash-reporter", "--disable-breakpad",
        "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
        "--force-device-scale-factor=1",
        f"--user-data-dir={prof}",
        f"--window-size=1440,{height}",
        f"--virtual-time-budget={budget}",
        f"--screenshot={out_abs}",
        url,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=90)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    if not out.exists():
        raise RuntimeError(f"截图失败 {out.name}\n{r.stderr.decode('utf-8', 'replace')[-800:]}")
    if out.stat().st_size < 20_000:
        raise RuntimeError(f"截图疑似空白 {out.name}（{out.stat().st_size} 字节）")


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    browser = find_browser()
    print("浏览器：", browser)
    OUT.mkdir(parents=True, exist_ok=True)
    rid = latest_review()
    for name, path, height, budget in SHOTS:
        path = path.replace("{rid}", rid)
        t0 = time.time()
        shoot(browser, BASE + path, OUT / f"{name}.png", height, budget)
        kb = (OUT / f"{name}.png").stat().st_size / 1024
        print(f"[ok] {name}.png  {kb:.0f} KB  {time.time() - t0:.1f}s")
    print("输出目录：", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
