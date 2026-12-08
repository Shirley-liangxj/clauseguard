"""在阿里云服务器上装 headless chromium 并跑全流程截图（本机沙箱无法启动浏览器）。

用法：
    CG_HOST=47.116.143.103 CG_USER=root CG_PASS='***' python scripts/remote_sshot.py

步骤：
1. paramiko 登录服务器
2. 确认 python3 / pip；pip 安装 playwright + chromium（约 2 分钟，已装则跳过）
3. 上传 scripts/clickthrough.py（远端改 BASE 为 http://127.0.0.1:9000）
4. 服务器上运行 clickthrough.py，截图留在远端 /tmp/cg_clickthrough/
5. 把截图打包下载回本地 docs/screenshots/clickthrough/
6. 输出运行 stdout 全文
"""
from __future__ import annotations

import io
import os
import sys
import tarfile
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[1]
HOST = os.environ.get("CG_HOST", "")
USER = os.environ.get("CG_USER", "root")
PASS = os.environ.get("CG_PASS", "")
OUT = ROOT / "docs" / "screenshots" / "clickthrough"


def sh(client, cmd, timeout=900):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    return code, out, err


def main():
    if not (HOST and PASS):
        raise SystemExit("缺少 CG_HOST / CG_PASS")
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=22, username=USER, password=PASS, timeout=20)
    print("[ok] 登录", HOST)

    # 1. playwright 环境
    code, out, _ = sh(c, "test -x /root/.venv-sshot/bin/python && echo yes || echo no")
    if "no" in out:
        print("[setup] 建 venv + playwright（首次约 3-6 分钟）...")
        sh(c, "python3 -m venv /root/.venv-sshot", timeout=300)
        code, out, err = sh(c, "/root/.venv-sshot/bin/pip -q install -U pip && "
                              "/root/.venv-sshot/bin/pip -q install playwright==1.52.0 && "
                              "/root/.venv-sshot/bin/python -m playwright install --with-deps chromium "
                              "2>&1 | tail -3; echo DONE", timeout=900)
        print(out[-1500:] or err[-1500:])
    else:
        print("[ok] playwright 环境已存在")

    # 2. 上传 clickthrough.py
    sftp = c.open_sftp()
    sftp.put(str(ROOT / "scripts" / "clickthrough.py"), "/tmp/clickthrough.py")
    print("[ok] 上传 clickthrough.py")

    # 3. 运行
    code, out, err = sh(c, "cd /tmp && /root/.venv-sshot/bin/python /tmp/clickthrough.py "
                           "http://127.0.0.1:9000 /tmp/cg_clickthrough 2>&1; echo RC=$?", timeout=600)
    print("=== 走查输出 ===")
    print(out[-4000:])
    if err.strip():
        print("=== stderr ===")
        print(err[-1500:])

    # 4. 下载截图
    code, out, _ = sh(c, "cd /tmp && tar czf /tmp/cg_ct.tgz cg_clickthrough 2>/dev/null && echo packed")
    if "packed" in out:
        sftp.get("/tmp/cg_ct.tgz", str(OUT / ".." / "cg_ct.tgz"))
        t = tarfile.open(OUT.parent / "cg_ct.tgz", "r:gz")
        t.extractall(OUT.parent)
        t.close()
        print("[ok] 截图已下载回 docs/screenshots/clickthrough/")
    else:
        print("[warn] 远端没有截图目录")
    sftp.close()
    c.close()


if __name__ == "__main__":
    sys.exit(main())
