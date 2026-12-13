"""本地 E2E 用的小代理：把静态页挂到 `/`，把 `/api/*` 转给 8011。

为什么需要它：生产上 nginx 把 `/clauseguard/` 映射到 `web/static`，页面里的相对路径
`api/...` 才能落到应用上；本地直接用 uvicorn 只有 `/static/...` 前缀，相对路径会变成
`/static/api/...` → 405。这个脚本只复现 nginx 的路径形态，不改应用代码。

用法：python scripts/e2e_proxy.py 8012 http://127.0.0.1:8011
"""
from __future__ import annotations

import http.server
import socketserver
import sys
import urllib.error
import urllib.request
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "web" / "static"
BACKEND = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8011"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8012


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(STATIC), **kw)

    def log_message(self, *a):  # 静音
        pass

    def _proxy(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(
            BACKEND + self.path, data=body, method=self.command,
            headers={k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length")},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                payload = r.read()
                self.send_response(r.status)
                for k, v in r.headers.items():
                    if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                        self.send_header(k, v)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            self.send_response(exc.code)
            self.send_header("Content-Type", exc.headers.get("Content-Type", "application/json"))
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    def do_GET(self):
        if self.path.startswith("/api"):
            return self._proxy()
        if self.path in ("/", ""):
            self.path = "/index.html"
        # 复现 nginx 的 `try_files $uri $uri.html`：/app → app.html
        # 页面里写的是 `static/css/app.css`，在根路径下会变成 /static/...，
        # 而 STATIC 目录本身就是 web/static —— 去掉这段前缀。
        if self.path.startswith("/static/"):
            self.path = self.path[len("/static"):]
        clean = self.path.split("?")[0]
        if "." not in clean.rsplit("/", 1)[-1]:
            cand = STATIC / (clean.lstrip("/") + ".html")
            if cand.exists():
                self.path = clean + ".html"
        return super().do_GET()

    def do_POST(self):
        return self._proxy()

    def do_PUT(self):
        return self._proxy()

    def do_DELETE(self):
        return self._proxy()


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"proxy on http://127.0.0.1:{PORT} → static={STATIC} api={BACKEND}", flush=True)
        httpd.serve_forever()
