"""把项目部署到远端 Linux 服务器（一次装好，重复执行即更新代码）。

用法（密码只在环境变量里，不落盘、不进仓库）：
    CG_HOST=1.2.3.4 CG_USER=root CG_PASS='***' python scripts/deploy_aliyun.py

做四件事：
1. 打包本地代码（排除 .git / 并行实验目录 / 截图）
2. 上传到 /opt/clauseguard 并解包
3. 首次部署时建 venv、装依赖、装 systemd 服务；之后只重启
4. 本机 curl 验证 8000 端口已起来
"""
import io
import os
import tarfile
import time
from pathlib import Path

import re

import paramiko

ROOT = Path(__file__).resolve().parents[1]
HOST = os.environ.get("CG_HOST", "")
USER = os.environ.get("CG_USER", "root")
PASS = os.environ.get("CG_PASS", "")
REMOTE = "/opt/clauseguard"
EXCLUDE = {
    ".git", "__pycache__", "node_modules", "docs/screenshots", "data/contracts_lead",
    "data/reports_lead", "_shots", "raw", "xhs_notes", ".xhs-profile",
    "docs/09-", "docs/12-", "docs/13-",
    # 本地库含 users.pw_hash 与全部合同原文；临时目录是草稿与测试产物
    "data/clauseguard.db", "data/tmp", ".env", "config.local.json",
    # 2026-12-11 事故机制（Reviewer 定位）：旧规则只排 `data/clauseguard.db`，
    # `-wal`/`-shm` 这两个 sidecar 没排，部署时被解包覆盖到生产库旁边；
    # SQLite 下次打开会按旧 WAL 的帧回放 → btree 页损坏。统一用前缀排除。
    "data/backups", "data/health.log", "data/DB_BROKEN",
}
# 抓取脚本与登录态一律不上服务器：它们含浏览器 Cookie，属于本地隐私数据
EXCLUDE_FILE_PREFIX = ("xhs_", "fetch.mjs", "links.mjs", ".xhs-state.json")


def pack() -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for p in ROOT.rglob("*"):
            rel = p.relative_to(ROOT).as_posix()
            if rel.startswith("data/clauseguard.db"):  # 主库及其 -wal/-shm/-journal
                continue
            if any(rel == e or rel.startswith(e + "/") for e in EXCLUDE):
                continue
            if p.name.startswith(EXCLUDE_FILE_PREFIX) or rel in EXCLUDE_FILE_PREFIX:
                continue
            if p.is_file() and p.suffix not in {".pyc", ".log"}:
                tar.add(p, arcname=rel)
    return buf.getvalue()


def sh(client, cmd, timeout=180):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    return code, out.strip(), err.strip()


def main():
    if not (HOST and PASS):
        raise SystemExit("缺少 CG_HOST / CG_PASS 环境变量")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, port=22, username=USER, password=PASS, timeout=20)
    print(f"[ok] 已登录 {USER}@{HOST}")

    code, out, _ = sh(client, "cat /etc/os-release | head -2; python3 -V; nproc; free -m | head -2")
    print("[系统]\n" + out)

    # 2026-12-11 事故后加：部署前先做在线备份 + 完整性体检。
    # 备份用 sqlite3 .backup（在线一致快照），保留最近 7 份。
    backup_cmd = (
        f"cd {REMOTE}/data 2>/dev/null || exit 0; mkdir -p backups; "
        "ts=$(date +%Y%m%d-%H%M%S); "
        'sqlite3 clauseguard.db ".backup backups/pre-deploy-$ts.db"; '
        'sqlite3 backups/pre-deploy-$ts.db "PRAGMA integrity_check;" | head -1; '
        "ls -1t backups/pre-deploy-*.db 2>/dev/null | tail -n +8 | xargs -r rm -f"
    )
    code, out, err = sh(client, backup_cmd)
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    verdict = lines[-1] if lines else ""
    # 只容忍"泄漏的空闲页"（Page N is never used）：integrity_check 对它仍会先打
    # "*** in database main ***" 头，2026-12-11 15:23 就是因为把这个头当成坏库、
    # 部署被自己中止。真实坏页（btreeInitPage / 2nd reference / malformed）一律中止。
    harmless = lines and all(
        ln == "*** in database main ***" or re.match(r"Page \d+ is never used", ln) for ln in lines
    )
    print(f"[backup] pre-deploy → {verdict or err}" + ("（只有泄漏页，放行）" if harmless and verdict != "ok" else ""))
    if verdict != "ok" and not harmless:
        print("[abort] 现有库完整性检查不是 ok，先别部署；按 docs/12「线上库损坏」处理")
        client.close()
        raise SystemExit(2)

    data = pack()
    print(f"[pack] {len(data)/1024/1024:.1f} MB")

    sh(client, f"mkdir -p {REMOTE}")
    sftp = client.open_sftp()
    with sftp.file("/tmp/clauseguard.tar.gz", "wb") as f:
        f.write(data)
    sftp.close()
    print("[ok] 已上传")

    code, out, err = sh(client, f"cd {REMOTE} && tar xzf /tmp/clauseguard.tar.gz && ls | head -20")
    print("[ok] 已解包\n" + out)

    code, out, _ = sh(client, f"test -d {REMOTE}/.venv && echo exists || echo missing")
    if "missing" in out:
        print("[setup] 首次部署：建虚拟环境并安装依赖（约 1 分钟）")
        code, out, err = sh(
            client,
            f"cd {REMOTE} && python3 -m venv .venv && .venv/bin/pip -q install -U pip && "
            f".venv/bin/pip -q install -r requirements.txt 2>&1 | tail -5; echo EXIT=$?",
            timeout=600,
        )
        print(out or err)

    unit = f"""[Unit]
Description=ClauseGuard SaaS clause reviewer
After=network.target

[Service]
WorkingDirectory={REMOTE}
Environment=CLAUSEGUARD_PUBLIC=1
ExecStart={REMOTE}/.venv/bin/python -m uvicorn web.app:app --host 0.0.0.0 --port 9000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
"""
    sftp = client.open_sftp()
    with sftp.file("/etc/systemd/system/clauseguard.service", "w") as f:
        f.write(unit)
    sftp.close()

    code, out, _ = sh(client, "systemctl daemon-reload && systemctl enable -q clauseguard && systemctl restart clauseguard && sleep 3 && systemctl is-active clauseguard")
    print("[service]", out)

    code, out, _ = sh(client, f"cd {REMOTE} && .venv/bin/python -c \"from src import store as s; c=s.connect(); print(c.__enter__().execute('PRAGMA quick_check').fetchone()[0])\" 2>&1 | tail -1")
    print("[verify] 启动后 quick_check →", out)

    code, out, _ = sh(client, "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:9000/")
    print("[verify] 本机访问 9000 →", out)
    if out not in {"200", "307", "302"}:
        print("[warn] 服务没起来或端口不对，请查 journalctl -u clauseguard")

    code, out, _ = sh(client, "python3 -c \"import socket;s=socket.socket();s.bind(('0.0.0.0',9000));print('bind ok')\" 2>&1 | tail -1")
    print("[note]", out or "端口被服务占用（正常）")
    client.close()


if __name__ == "__main__":
    main()
