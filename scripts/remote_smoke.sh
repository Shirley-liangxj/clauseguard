#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""上传 smoke_api.py 到服务器执行（不截图）。"""
import os
import sys

import paramiko

HOST = os.environ.get("CG_HOST", "")
USER = os.environ.get("CG_USER", "root")
PASS = os.environ.get("CG_PASS", "")


def main():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=22, username=USER, password=PASS, timeout=20)
    sftp = c.open_sftp()
    sftp.put("scripts/smoke_api.py", "/tmp/smoke_api.py")
    sftp.close()
    stdin, stdout, stderr = c.exec_command(
        "CG_BASE=http://127.0.0.1:9000 python3 /tmp/smoke_api.py", timeout=300)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(stdout.read().decode("utf-8", "replace"))
    err = stderr.read().decode("utf-8", "replace")
    if err.strip():
        print("[stderr]", err[:800])
    c.close()


if __name__ == "__main__":
    main()
