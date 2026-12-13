"""配置 nginx：把 http://<IP>/clauseguard/ 反代到 127.0.0.1:9000。

思路：不新开端口、不动安全组——复用服务器上已有的 80 端口 nginx。
新增一个 snippet 文件，并在现有 server 块里加一行 include（改前先备份）。
"""
import os
import sys

import paramiko

HOST = os.environ.get("CG_HOST", "")
PASS = os.environ.get("CG_PASS", "")

SNIPPET = """# ClauseGuard 公网入口（由 scripts/deploy_nginx.py 生成）
location = /clauseguard { return 301 /clauseguard/; }

# 裸域名直接进产品：之前 / 是 nginx 默认页、/app 是 404，用户拿到的链接一剪就废
location = / { return 302 /clauseguard/; }
location = /app { return 302 /clauseguard/app; }
location = /login.html { return 302 /clauseguard/login.html; }

location /clauseguard/ {
    proxy_pass http://127.0.0.1:9000/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Prefix /clauseguard;
    # 上游（uvicorn）不知道自己在 /clauseguard 下：它发的 307 Location 是 /app，
    # 浏览器拼上域名就成了 /app，直接 404。把落单的根路径重写回前缀。
    proxy_redirect ~^https?://[^/]+/(.*)$ /clauseguard/$1;
    # LLM 精修一份合同约 20 秒，默认 60s 够用，放宽到 180s 防止长文档超时
    proxy_read_timeout 180s;
    proxy_connect_timeout 5s;
    proxy_buffering off;
}
"""


def main():
    if not (HOST and PASS):
        sys.exit("缺少 CG_HOST / CG_PASS")

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, 22, "root", PASS, timeout=20)

    def sh(cmd, timeout=60):
        _, out, err = c.exec_command(cmd, timeout=timeout)
        return out.read().decode("utf-8", "replace") + err.read().decode("utf-8", "replace")

    # 只认 nginx 真正加载的 *.conf（排除 .bak 备份），并按 nginx -T 的顺序取第一个
    conf = sh(
        "grep -l 'listen 80 default_server' /etc/nginx/conf.d/*.conf /etc/nginx/sites-enabled/* 2>/dev/null "
        "| grep -v '\\.bak' | head -1"
    ).strip()
    if not conf:
        sys.exit("没找到监听 80 的 server 块，请人工确认 nginx 配置")
    print(f"[找到入口] {conf}")

    sftp = c.open_sftp()
    with sftp.file("/etc/nginx/snippets/clauseguard.conf", "w") as f:
        f.write(SNIPPET)
    print("[写入] /etc/nginx/snippets/clauseguard.conf")

    if "clauseguard.conf" not in sh(f"cat {conf}"):
        sh(f"cp {conf} {conf}.bak_clauseguard")
        # 在 server 块最后一个 } 之前插入 include
        sh(
            f"python3 - <<'EOF'\n"
            f"p = '{conf}'\n"
            f"s = open(p).read()\n"
            f"i = s.rstrip().rfind('}}')\n"
            f"s = s[:i] + '    include /etc/nginx/snippets/clauseguard.conf;\\n' + s[i:]\n"
            f"open(p, 'w').write(s)\n"
            f"EOF"
        )
        print("[插入] include 指令")

    sftp.close()
    print(sh("nginx -t 2>&1 | tail -3"))
    print(sh("systemctl reload nginx && echo reloaded"))
    print("[验证]", sh("curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1/clauseguard/"))
    c.close()


if __name__ == "__main__":
    main()
