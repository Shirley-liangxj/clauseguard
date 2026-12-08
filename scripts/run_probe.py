"""上传 probe_remote.py 到服务器执行并回显输出。复用 remote_sshot 的连接逻辑。"""
import os
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[1]
HOST = os.environ.get("CG_HOST", "")
USER = os.environ.get("CG_USER", "root")
PASS = os.environ.get("CG_PASS", "")


def sh(client, cmd, timeout=600):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    return code, out, err


def main():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=22, username=USER, password=PASS, timeout=20)
    sftp = c.open_sftp()
    local = ROOT / "scripts" / "probe_remote.py"
    sftp.put(str(local), "/tmp/probe_remote.py")
    sftp.close()
    code, out, err = sh(c, "cd /tmp && /root/.venv-sshot/bin/python /tmp/probe_remote.py 2>&1", timeout=300)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(out)
    if err:
        print("STDERR:", err)
    c.close()


if __name__ == "__main__":
    main()
