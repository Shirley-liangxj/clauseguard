"""通用 SSH 命令执行器：CG_CMD='<cmd>' python scripts/ssh_cmd.py"""
import os
import sys

import paramiko

HOST = os.environ.get("CG_HOST", "")
USER = os.environ.get("CG_USER", "root")
PASS = os.environ.get("CG_PASS", "")


def main():
    cmd = os.environ.get("CG_CMD", "echo no CG_CMD")
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=22, username=USER, password=PASS, timeout=20)
    stdin, stdout, stderr = c.exec_command(cmd, timeout=120)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(out)
    if err.strip():
        print("[stderr]", err)
    c.close()


if __name__ == "__main__":
    main()
