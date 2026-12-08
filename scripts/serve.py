"""一条命令起服务：python scripts/serve.py [--port 8000] [--no-reload]

热重载只盯 src/ 和 web/，不盯 data/（报告输出会不停触发重启）。
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-reload", action="store_true")
    args = ap.parse_args()

    import uvicorn

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    print(f"ClauseGuard → http://{args.host}:{args.port}   （Ctrl+C 退出）")
    uvicorn.run(
        "web.app:app",
        host=args.host,
        port=args.port,
        reload=not args.no_reload,
        reload_dirs=[str(ROOT / "src"), str(ROOT / "web" / "static"), str(ROOT / "web")],
        log_level="warning",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
