"""浏览器端到端走查（本地、不联网、不调用 LLM）。

用真实浏览器把"选合同 → 快速审查（规则档）→ 看明细 → 采纳/挂起 → 谈判邮件 → 导出 Word"
这条点击链路走一遍，任何一步断了就直接报错，不把 API 通过当成页面可用。

用法：
    python -m uvicorn web.app:app --port 8011        # 另开一个终端
    python scripts/e2e_local.py
"""
from __future__ import annotations

import re
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

try:  # Windows 控制台默认 GBK，直接打 ✓ 会崩
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

BASE = os.environ.get("CG_BASE", "http://127.0.0.1:8011").rstrip("/")

SHOTS = Path("docs/screenshots")
SHOTS.mkdir(parents=True, exist_ok=True)

steps: list[str] = []


def ok(msg: str) -> None:
    steps.append(msg)
    print(f"  ✓ {msg}")


def fail(msg: str) -> None:
    print(f"  ✗ {msg}")
    for s in steps:
        print(f"    已通过：{s}")
    sys.exit(1)


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1500, "height": 1000})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1) 登录
        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.click("#demo")
        page.wait_for_url(re.compile(r"/app"), timeout=15000)
        ok(f"演示账号登录后落到 {page.url}")

        # 2) 新建审查，选样例，选"快速"档（不触发模型精修）
        page.goto(f"{BASE}/app#/new", wait_until="networkidle")
        page.wait_for_selector("#src-sample", timeout=15000)
        page.click("#src-sample")  # 样例默认折叠在「用内置样例」卡片后面
        page.wait_for_selector("#samples [data-sample]", state="visible", timeout=10000)
        page.click("#samples [data-sample] >> nth=0")
        page.wait_for_selector("#wz-go", timeout=10000)
        page.click('#view [data-depth="fast"]')
        depth = page.eval_on_selector_all(
            "#view [data-depth].on", "els => els.map(e => e.dataset.depth)"
        )
        if depth != ["fast"]:
            fail(f"审查深度没有切到 fast（当前 {depth}），可能误触模型精修")
        ok("选中样例并切到「快速 · 关键词规则」档")

        # 3) 点击开始审查 → 必须真的跳到报告页
        page.click("#wz-go")
        page.wait_for_url(re.compile(r"/review/"), timeout=90000)
        page.wait_for_selector("#view [data-st]", timeout=30000)
        ok("点击「开始审查」后跳到报告页并渲染出条款卡")

        # 4) 报告页内容自检
        body = page.inner_text("#view")
        if "不" not in body:
            fail("报告页缺少结论文字")
        n_actions = page.eval_on_selector_all("#view [data-st='accepted']", "e => e.length")
        if n_actions == 0:
            fail("报告页没有任何「采纳建议」按钮")
        ok(f"报告页渲染 {n_actions} 条可处置条款")
        page.screenshot(path=str(SHOTS / "e2e-01-report.png"), full_page=False)

        # 5) 处置：采纳第一条
        page.click("#view [data-st='accepted']")
        page.wait_for_timeout(800)
        tagged = page.eval_on_selector_all(
            "#view [data-st='accepted'].btn-primary", "e => e.length"
        )
        if tagged == 0:
            fail("点了「采纳建议」但按钮没有变成已采纳态")
        ok("处置「采纳建议」生效并持久化到页面状态")

        # 6) 谈判邮件
        page.click("#mail")
        page.wait_for_selector("#mailtext", timeout=15000)
        mail = page.input_value("#mailtext")
        if len(mail) < 100 or "条款" not in mail:
            fail(f"谈判邮件内容异常（长度 {len(mail)}）")
        ok(f"生成谈判邮件成功（{len(mail)} 字）")
        page.screenshot(path=str(SHOTS / "e2e-02-mail.png"), full_page=False)
        page.click("#mclose")  # 弹层只认关闭按钮，Esc 不生效（已记为观察项）
        page.wait_for_timeout(300)

        # 7) 导出 Word
        try:
            with page.expect_download(timeout=20000) as dl:
                page.click("#export")
            path = dl.value.path()
            size = Path(path).stat().st_size if path else 0
            if size < 5000:
                fail(f"导出的 Word 文件过小（{size} 字节）")
            ok(f"导出 Word 成功（{size} 字节）")
        except Exception as exc:  # noqa: BLE001
            fail(f"导出 Word 未触发下载：{exc}")

        if errors:
            fail(f"页面有 JS 报错：{errors[:3]}")
        ok("全程无 JS 运行时错误")

        browser.close()
        print("\nE2E 全部通过：7 个环节、0 个失败")


if __name__ == "__main__":
    main()
