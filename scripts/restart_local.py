"""重启 8011 上的 ClauseGuard 服务（Windows 下不依赖 taskkill）。"""
import ctypes
import os
import subprocess
import sys
import time
import urllib.request

PORT = 8011
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pids_on_port(port: int) -> list[int]:
    out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True).stdout
    pids = set()
    for line in out.splitlines():
        if f":{port} " in line and "LISTENING" in line:
            pids.add(int(line.split()[-1]))
    return list(pids)


def kill(pid: int) -> None:
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(1, False, pid)
    if h:
        k32.TerminateProcess(h, 1)
        k32.CloseHandle(h)


def main() -> None:
    for pid in pids_on_port(PORT):
        kill(pid)
        print(f"已结束进程 {pid}")
    time.sleep(1)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    log = open(os.path.join(ROOT, "data", "server-8011.log"), "ab")
    subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "web.app:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT, stdout=log, stderr=log, env=env,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000008,  # DETACHED_PROCESS
    )
    for _ in range(30):
        time.sleep(0.6)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=2) as r:
                if r.status == 200:
                    print(f"服务已就绪：http://127.0.0.1:{PORT}")
                    return
        except Exception:
            continue
    print("启动超时，请查看 data/server-8011.log")


if __name__ == "__main__":
    main()
