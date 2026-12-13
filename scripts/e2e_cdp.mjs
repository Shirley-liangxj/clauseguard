// 浏览器级 E2E（CDP 版）：不依赖 Playwright，直连已开启的 Edge 调试端口。
//
// 为什么不用 Playwright：本机沙箱禁止创建 duplex 命名管道，
// Playwright 启动 node driver 时会报 `PermissionError: [WinError 5]`（asyncio.windows_utils.pipe）。
// CDP 只走 HTTP + WebSocket，不建子进程，因此在沙箱内可跑。
//
// 用法：
//   node scripts/e2e_cdp.mjs --base http://47.116.143.103/clauseguard --out _shots/e2e-live
// 前置：Edge 以调试端口启动（托盘里的「启动 AI 调试浏览器.bat」，端口 9222）。

import fs from "node:fs";
import path from "node:path";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, cur, i, arr) => {
    if (cur.startsWith("--")) acc.push([cur.slice(2), arr[i + 1]]);
    return acc;
  }, []),
);
const BASE = (args.base || "http://47.116.143.103/clauseguard").replace(/\/$/, "");
const OUT = args.out || "_shots/e2e";
const CDP = args.cdp || "http://127.0.0.1:9222";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function newTarget(url) {
  const r = await fetch(`${CDP}/json/new?${encodeURIComponent(url)}`, { method: "PUT" });
  if (!r.ok) throw new Error(`新建标签页失败 HTTP ${r.status}`);
  return r.json();
}

class Page_ {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    this.events = [];
    ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
      } else if (msg.method) {
        this.events.push(msg);
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
      setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error(`CDP 超时：${method}`));
        }
      }, 45000);
    });
  }
  async eval(expression) {
    const r = await this.send("Runtime.evaluate", {
      expression, returnByValue: true, awaitPromise: true, userGesture: true,
    });
    if (r.exceptionDetails) throw new Error("页面脚本异常：" + JSON.stringify(r.exceptionDetails).slice(0, 300));
    return r.result?.value;
  }
  async waitFor(expression, label, timeout = 60000) {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      try {
        if (await this.eval(expression)) return true;
      } catch { /* 页面切换中，忽略 */ }
      await sleep(150);
    }
    throw new Error(`等待超时：${label}`);
  }
  async shot(file) {
    const r = await this.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, Buffer.from(r.data, "base64"));
    return file;
  }
}

(async () => {
  const target = await newTarget("about:blank");
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.addEventListener("open", res, { once: true });
    ws.addEventListener("error", () => rej(new Error("连不上 CDP WebSocket")), { once: true });
  });
  const page = new Page_(ws);
  await page.send("Page.enable");
  await page.send("Runtime.enable");
  await page.send("Log.enable").catch(() => {});
  const errors = [];
  const onMsg = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error") errors.push(m.params.entry.text);
    if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.text + " " + (m.params.exceptionDetails.exception?.description || ""));
  };
  ws.addEventListener("message", onMsg);

  const steps = [];
  const step = async (name, fn) => {
    const t0 = Date.now();
    await fn();
    steps.push({ name, ms: Date.now() - t0 });
    console.log(`✔ ${name} (${Date.now() - t0}ms)`);
  };

  try {
    await step("打开登录页", async () => {
      await page.send("Page.navigate", { url: `${BASE}/login.html` });
      await page.waitFor(`document.readyState === "complete" && !!document.querySelector("#demo")`, "登录页 #demo");
      await page.shot(path.join(OUT, "1-login.png"));
    });

    await step("演示账号登录 → 进工作台", async () => {
      await page.eval(`document.querySelector("#demo").click(), true`);
      await page.waitFor(`location.pathname.includes("/app")`, "跳转到 app", 30000);
      await page.waitFor(`!!document.querySelector("#view")`, "工作台渲染");
      await page.shot(path.join(OUT, "2-app.png"));
    });

    await step("新建审查 → 选样例", async () => {
      await page.eval(`location.hash = "#/new", true`);
      await page.waitFor(`!!document.querySelector("#wz-go") || !!document.querySelector("#src-sample")`, "新建页");
      await page.eval(`document.querySelector("#src-sample").click(), true`);
      await page.waitFor(`!!document.querySelector("[data-sample]")`, "样例列表");
      await page.eval(`document.querySelector("[data-sample]").click(), true`);
      await page.waitFor(`!!document.querySelector("#wz-go")`, "第 2 步");
      await page.shot(path.join(OUT, "3-new.png"));
    });

    await step("点「开始审查」→ 出报告", async () => {
      await page.eval(`document.querySelector('#wz-go').click(), true`);
      await page.waitFor(`location.hash.startsWith("#/review/")`, "进入报告路由", 120000);
      await page.waitFor(
        `/条款明细|风险分布|必改|结论/.test(document.body.innerText) && !/确认审查配置/.test(document.body.innerText)`,
        "报告内容渲染", 60000,
      );
      await page.shot(path.join(OUT, "4-report.png"));
    });

    await step("报告内容自检", async () => {
      const text = await page.eval(`document.body.innerText.slice(0, 4000)`);
      const need = ["结论", "风险"];
      const missing = need.filter((k) => !text.includes(k));
      if (missing.length) throw new Error("报告缺关键文案：" + missing.join(","));
      fs.mkdirSync(OUT, { recursive: true });
      fs.writeFileSync(path.join(OUT, "report.txt"), text);
    });
  } catch (e) {
    await page.shot(path.join(OUT, "fail.png")).catch(() => {});
    console.error("✘ 失败：", e.message);
    console.error("页面地址：", await page.eval("location.href").catch(() => "?"));
    console.error("页面文本：", (await page.eval("document.body.innerText.slice(0,600)").catch(() => "")) || "");
    console.error("页面报错：", errors.slice(0, 5));
    process.exit(1);
  }

  console.log("\n全部通过：", steps.length, "步；控制台错误", errors.length, "条");
  if (errors.length) console.log("错误样本：", errors.slice(0, 5));
  console.log("截图：", path.resolve(OUT));
  ws.close();
  await fetch(`${CDP}/json/close/${target.id}`).catch(() => {});
})();
