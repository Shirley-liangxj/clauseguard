"""远端探针3：列出 text=新建审查 匹配元素 + 直接改 hash 测路由。"""
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:9000"

with sync_playwright() as p:
    try:
        browser = p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("console", lambda m: errors.append(m.type + ": " + m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    page.goto(BASE + "/", wait_until="load")
    page.wait_for_timeout(2000)
    page.click("text=用演示账号看看")
    page.wait_for_url("**/login*", timeout=15000)
    page.click("text=演示账号直接进入")
    page.wait_for_url("**/app*", timeout=15000)
    page.wait_for_timeout(2000)

    matches = page.evaluate("""() => {
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      const out = [];
      while (walker.nextNode()) {
        const n = walker.currentNode;
        if (n.textContent.includes('新建审查')) {
          const el = n.parentElement;
          const r = el.getBoundingClientRect();
          out.push({tag: el.tagName, cls: el.className, href: el.closest('a') ? el.closest('a').getAttribute('href') : null,
                    visible: r.width > 0 && r.height > 0, rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]});
        }
      }
      return out;
    }""")
    print("匹配'新建审查'的元素:")
    for m in matches:
        print("  ", m)

    # 直接改 hash 测路由
    page.evaluate("() => { location.hash = '#/new'; }")
    page.wait_for_timeout(1200)
    print("after hash change URL:", page.url)
    print("errors:", errors or "(none)")
    info = page.evaluate("() => ({title: document.querySelector('#page-title').textContent, src: document.querySelectorAll('.src').length})")
    print(info)
    browser.close()
