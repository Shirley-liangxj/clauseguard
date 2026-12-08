"""端到端点击走查：模拟真实用户从落地页走完整流程，每步截图 + 断言。

用法：python scripts/clickthrough.py [base_url]   # 默认本地 8011
输出：docs/screenshots/clickthrough/NN-步骤名.png + 控制台断言结果
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "screenshots" / "clickthrough"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8011"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, note: str = "") -> None:
    results.append((name, ok, note))
    print(f"[{'OK ' if ok else 'FAIL'}] {name} {note}")


def shot(page, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=False)


def main() -> int:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:  # noqa: BLE001  服务器/无 Chrome 环境退回 playwright 自带 chromium
            browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 960})
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        # 1. 落地页
        page.goto(BASE + "/", wait_until="networkidle")
        shot(page, "01-landing")
        check("落地页标题", page.locator("h1").count() > 0)

        # 2. 点「用演示账号看看」→ 登录页
        page.click("text=用演示账号看看")
        page.wait_for_load_state("networkidle")
        shot(page, "02-login")
        check("登录页有演示按钮", page.locator("text=演示账号直接进入").count() > 0
              or page.locator("text=用演示账号").count() > 0)

        # 3. 演示账号进入 → 工作台
        page.click("text=演示账号直接进入")
        page.wait_for_url("**/app*", timeout=15000)
        page.wait_for_timeout(1200)
        shot(page, "03-dashboard")
        check("进入工作台", "/app" in page.url)
        check("工作台有统计卡", page.locator(".stat").count() >= 3)

        # 4. 新建审查：向导 → 选样例 → 配置 → 提交
        page.click("text=新建审查")
        page.wait_for_timeout(600)
        shot(page, "04-new")
        page.click("#src-sample")
        page.wait_for_timeout(400)
        page.click("text=Asana 用户条款")
        page.wait_for_selector("#wz-go", timeout=10000)
        shot(page, "04b-config")
        check("配置向导第二步", page.locator("#wz-go").count() == 1)
        page.click("#wz-go")
        # 等结果出现（最多 90s）；失败时打印现场帮助排障
        try:
            page.wait_for_url("**/review/**", timeout=90000)
        except Exception:
            print("[FAIL] 提交后未跳转；当前 URL:", page.url)
            print("[FAIL] 页面可见错误/提示:",
                  page.locator(".toast, .err, .hint, .muted").all_inner_texts()[:5])
            for m in page.context.pages[0].query_selector_all("body"):
                pass
            page.screenshot(path=f"{OUT}/05-fail.png", full_page=True)
            raise
        page.wait_for_timeout(1500)
        shot(page, "05-review")
        check("审查出报告", "/review/" in page.url)
        check("报告有结论卡", page.locator(".verdict, .card, .panel").count() > 0)
        check("条款带市场基准", page.locator(".mkt").count() > 0)
        check("三态操作按钮", page.locator(".acts [data-st]").count() >= 2)

        # 5. tab 切换
        for tab in ["精修对比", "原文"]:
            if page.locator(f"button:has-text('{tab}')").count():
                page.click(f"button:has-text('{tab}')")
                page.wait_for_timeout(400)
        shot(page, "06-review-tabs")

        # 5b. 谈判邮件
        if page.locator("#mail").count():
            page.click("#mail")
            page.wait_for_selector("#mailtext", timeout=8000)
            shot(page, "06b-mail")
            check("谈判邮件已生成", page.locator("#mailtext").count() == 1)
            page.click("#mclose")
            page.wait_for_timeout(300)

        # 6. 导出 Word
        with page.expect_download() as dl:
            page.click("text=导出 Word")
        download = dl.value
        path = OUT / "export-test.docx"
        download.save_as(str(path))
        check("Word 导出", path.exists() and path.stat().st_size > 5000,
              f"{path.stat().st_size // 1024} KB")

        # 7. 规则库 / 评测 / 设置
        for name, expect in [("规则库", 1), ("评测与 Badcase", 1), ("设置", 1)]:
            page.click(f"text={name}")
            page.wait_for_timeout(900)
            shot(page, f"07-{name}")
            check(f"页面可打开：{name}", page.locator("h1").count() > 0)

        # 8. JS 错误汇总
        real_errors = [e for e in errors if "favicon" not in e.lower()]
        check("无 JS 控制台错误", not real_errors, "; ".join(real_errors[:3]))

        browser.close()

    fails = [r for r in results if not r[1]]
    print(f"\n合计 {len(results)} 项，失败 {len(fails)} 项")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
