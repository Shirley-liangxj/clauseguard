"""ClauseGuard 审查引擎 CLI 入口。

用法：
  python -m src.main <合同文件> [--out-dir data/reports] [--json-only] [--no-refine]

支持格式：.txt / .md / .docx / 文本型 .pdf
示例：
  python -m src.main data/contracts/raw/asana-terms.txt
  python -m src.main ~/Downloads/供应商合同.docx
"""
import argparse
import json
import sys
from pathlib import Path

from .detector import detect
from .doc_type import classify
from .ingest import IngestError, extract_text
from .llm import llm_available, refine
from .report import render_markdown, render_json


def _utf8_stdout() -> None:
    # Windows 控制台默认 GBK，emoji 会触发 UnicodeEncodeError；统一转 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv: list[str]) -> int:
    _utf8_stdout()

    p = argparse.ArgumentParser(description="SaaS 协议分层条款审查器（采购方视角）")
    p.add_argument("file", help="待审查的合同文件（.txt/.md/.docx/.pdf）")
    p.add_argument("--out-dir", default="data/reports", help="报告输出目录")
    p.add_argument("--json-only", action="store_true", help="只输出 JSON 到 stdout")
    p.add_argument("--no-refine", action="store_true", help="跳过 LLM 精修，只跑关键词预筛")
    args = p.parse_args(argv)

    path = Path(args.file)
    try:
        text = extract_text(path)
    except IngestError as e:
        print(f"[导入失败] {e}", file=sys.stderr)
        return 1

    doctype = classify(text)
    candidates = detect(text)
    if args.no_refine:
        findings = candidates
    else:
        if not llm_available():
            print("[提示] 未配置 LLM API Key，精修已跳过（离线模式）。"
                  "填好 config.local.json 或设置 CLAUSEGUARD_LLM_KEY 即可启用。", file=sys.stderr)
        findings = refine(candidates, doctype.type)

    if args.json_only:
        print(json.dumps(render_json(text, findings, doctype, str(path)),
                         ensure_ascii=False, indent=2))
        return 0

    md = render_markdown(text, findings, doctype, str(path))
    print(md)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_file = out_dir / (path.stem + ".report.md")
    json_file = out_dir / (path.stem + ".report.json")
    md_file.write_text(md, encoding="utf-8")
    json_file.write_text(
        json.dumps(render_json(text, findings, doctype, str(path)),
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n[报告已写入] {md_file}\n             {json_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
