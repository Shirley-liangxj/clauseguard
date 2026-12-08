"""给界面截图（简历/作品集素材）。

本机 Playwright 起 chromium 会被环境拒绝（WinError 5），所以直接用本机
Chrome / Edge 的 headless 模式，配合界面自带的深链参数（?sample=&tab=&shot=1）
把每个状态单独渲染成一张图。

用法：
  python -m uvicorn web.app:app --port 8000     # 先起服务
  python scripts/screenshot.py
输出：docs/screenshots/*.png
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
BASE = "http://127.0.0.1:8000"

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# (输出文件名, 查询串, 窗口高)
SHOTS = [
    ("01-空态.png", "", 940),
    ("02-审查结果.png", "?sample=zoom-terms", 1000),
    ("03-条款明细.png", "?sample=zoom-terms&tab=detail&shot=1", 2600),
    ("04-精修对比.png", "?sample=zoom-terms&tab=cmp", 1180),
    ("05-评测看板.png", "?sample=zoom-terms&tab=eval", 1180),
    ("06-规则库.png", "?sample=zoom-terms&tab=rules&shot=1", 2500),
    ("07-缺失文档告警.png", "?sample=asana-terms", 1060),
    ("08-谈判邮件.png", "?sample=zoom-terms&mail=1", 1000),
    ("09-离线模式.png", "?sample=zoom-terms&refine=0", 1000),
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


def shoot(browser: str, url: str, out: Path, height: int) -> None:
    prof = tempfile.mkdtemp(prefix="cg-shot-")
    # Chrome 的工作目录与 shell 不同，输出路径必须是绝对路径
    out_abs = str(out.resolve())
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        "--force-device-scale-factor=2",
        f"--user-data-dir={prof}",
        f"--window-size=1440,{height}",
        "--virtual-time-budget=15000",
        f"--screenshot={out_abs}",
        url,
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=180)
    shutil.rmtree(prof, ignore_errors=True)
    if not out.exists():
        raise RuntimeError(
            f"截图失败 {out.name}\n{r.stderr.decode('utf-8', 'replace')[-800:]}"
        )
    if out.stat().st_size < 12_000:
        raise RuntimeError(f"截图疑似空白 {out.name}（{out.stat().st_size} 字节）")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    browser = find_browser()
    print(f"浏览器：{browser}")
    OUT.mkdir(parents=True, exist_ok=True)

    for name, query, height in SHOTS:
        url = BASE + "/" + query
        t0 = time.time()
        shoot(browser, url, OUT / name, height)
        size = (OUT / name).stat().st_size / 1024
        print(f"[ok] {name}  {size:.0f} KB  {time.time() - t0:.1f}s")

    print(f"\n截图已保存到 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
