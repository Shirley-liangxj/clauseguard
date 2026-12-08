"""ClauseGuard Web 服务：把审查引擎包成一个能点的界面（FastAPI + 单页前端）。

设计取向（产品经理视角）：
- 首页只做一件事——把合同丢进去，十秒内看到「能不能签 + 先谈哪几条」；
- 界面上必须能看见「两段式」的价值：关键词预筛报了什么、LLM 删了什么、为什么删；
- 所有结论都可解释：规则 ID、命中信号、原文引用、建议方向，一个都不许藏。

启动：
  python -m web.app          # http://127.0.0.1:8000
或：
  uvicorn web.app:app --reload --port 8000
"""
import base64
import json
import sys
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.detector import detect                      # noqa: E402
from src.doc_type import classify                     # noqa: E402
from src.ingest import IngestError, _normalize       # noqa: E402
from src.llm import _load_config, llm_available, refine_detailed  # noqa: E402
from src.report import render_json                    # noqa: E402
from src.rules import RULES, SEVERITY_ORDER           # noqa: E402
from src.taxonomy import (                            # noqa: E402
    LAYERS, SUBCLASSES, doc_type_zh, layer_name, subclass_name,
)
from src.verdict import MUST_TALK, summarize          # noqa: E402

RAW_DIR = ROOT / "data" / "contracts" / "raw"
REPORT_DIR = ROOT / "data" / "reports"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="ClauseGuard", docs_url="/api/docs", openapi_url="/api/openapi.json")

# ---------------------------------------------------------------- 样例合同

_SAMPLES = [
    ("zoom-terms", "Zoom 客户协议", "Zoom", "最对口的 B2B 主协议（中文，国际大厂）"),
    ("asana-terms", "Asana 用户条款", "Asana", "终端用户条款——用来演示「缺失文档告警」"),
    ("microsoft-services-agreement", "Microsoft 服务协议", "Microsoft", "另一家国际大厂的消费者条款"),
]


class ReviewRequest(BaseModel):
    text: str | None = None
    sample_id: str | None = None
    refine: bool = True


class UploadRequest(BaseModel):
    filename: str
    data_b64: str
    refine: bool = True


# ---------------------------------------------------------------- 核心：审一份文本

def _review(text: str, refine: bool, source: str = "") -> dict:
    t0 = time.perf_counter()
    doctype = classify(text)
    candidates = detect(text)

    if refine:
        detail = refine_detailed(candidates, doctype.type)
    else:
        detail = {"findings": candidates, "dropped": [], "used_llm": False}

    findings = detail["findings"]
    payload = render_json(text, findings, doctype, source)
    summary = summarize(findings, doctype.type)

    for f in payload["findings"]:
        f["layer_name"] = layer_name(f["layer"])
        f["subclass_name"] = subclass_name(f["subclass"])
        f["severity_order"] = SEVERITY_ORDER[f["severity"]]
        f["is_must_talk"] = f["rule_id"] in MUST_TALK
    payload["findings"].sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["rule_id"]))

    for d in detail["dropped"]:
        d["layer_name"] = layer_name(d["layer"])
        d["subclass_name"] = subclass_name(d.get("subclass", ""))
        d["reason"] = d.get("reason") or "模型判定为误报"

    return {
        **payload,
        "ok": True,
        "source": source,
        "verdict": summary["verdict"],
        "counts": summary["counts"],
        "total": summary["total"],
        "risk_score": summary["risk_score"],
        "by_layer": summary["by_layer"],
        "top3": [f["rule_id"] for f in summary["top3"]],
        "before_count": len(candidates),
        "before_ids": sorted({c["rule_id"] for c in candidates},
                             key=lambda r: [x["id"] for x in RULES].index(r)),
        "dropped": detail["dropped"],
        "used_llm": detail["used_llm"],
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


# ---------------------------------------------------------------- 路由

@app.get("/api/health")
def health():
    cfg = _load_config()
    return {
        "ok": True,
        "llm": llm_available(),
        "model": cfg["model"] if llm_available() else None,
        "rules": len(RULES),
    }


@app.get("/api/samples")
def samples():
    out = []
    for sid, label, vendor, note in _SAMPLES:
        p = RAW_DIR / f"{sid}.txt"
        if not p.exists():
            continue
        text = _normalize(p.read_text(encoding="utf-8", errors="replace"))
        dt = classify(text)
        out.append({
            "id": sid,
            "label": label,
            "vendor": vendor,
            "note": note,
            "chars": len(text),
            "doc_type": dt.type,
            "doc_type_zh": doc_type_zh(dt.type),
        })
    return {"samples": out}


@app.get("/api/sample/{sample_id}")
def sample(sample_id: str):
    p = RAW_DIR / f"{sample_id}.txt"
    if not p.exists():
        raise HTTPException(404, "样例不存在")
    return {"id": sample_id, "text": _normalize(p.read_text(encoding="utf-8", errors="replace"))}


@app.post("/api/review")
def review(req: ReviewRequest):
    text = req.text or ""
    if req.sample_id:
        p = RAW_DIR / f"{req.sample_id}.txt"
        if not p.exists():
            raise HTTPException(404, "样例不存在")
        text = p.read_text(encoding="utf-8", errors="replace")
    text = _normalize(text)
    if len(text.strip()) < 100:
        raise HTTPException(400, "合同正文太短（< 100 字），请粘贴更完整的内容，或上传合同文件。")
    return JSONResponse(_review(text, req.refine, req.sample_id or "粘贴的文本"))


@app.post("/api/review_upload")
def review_upload(req: UploadRequest):
    suffix = Path(req.filename).suffix.lower()
    if suffix not in {".txt", ".md", ".docx", ".pdf", ".text"}:
        raise HTTPException(400, f"不支持 {suffix or '该'} 格式，请上传 .txt/.md/.docx/.pdf")

    tmp = REPORT_DIR / f"_upload_{int(time.time() * 1000)}{suffix}"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmp.write_bytes(base64.b64decode(req.data_b64))
        from src.ingest import extract_text
        text = extract_text(tmp)
    except IngestError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(400, f"文件解析失败：{e}") from e
    finally:
        tmp.unlink(missing_ok=True)

    return JSONResponse(_review(text, req.refine, req.filename))


@app.get("/api/eval")
def eval_report():
    p = REPORT_DIR / "eval-report.json"
    if not p.exists():
        return {"available": False, "message": "还没有评测结果，先运行 python scripts/eval.py"}
    rows = json.loads(p.read_text(encoding="utf-8"))

    def micro(stage):
        tp = sum(len(r[stage]["tp"]) for r in rows)
        fp = sum(len(r[stage]["fp"]) for r in rows)
        fn = sum(len(r[stage]["fn"]) for r in rows)
        p_ = tp / (tp + fp) if (tp + fp) else 0.0
        r_ = tp / (tp + fn) if (tp + fn) else 0.0
        return {
            "tp": tp, "fp": fp, "fn": fn,
            "precision": p_, "recall": r_,
            "f1": (2 * p_ * r_ / (p_ + r_)) if (p_ + r_) else 0.0,
        }

    return {
        "available": True,
        "before": micro("before"),
        "after": micro("after"),
        "contracts": [
            {
                "id": r["contract_id"],
                "doc_type": r.get("doc_type"),
                "gt": len(r["ground_truth"]),
                "before": {
                    "reported": len(r["before"]["tp"]) + len(r["before"]["fp"]),
                    "tp": len(r["before"]["tp"]),
                    "fp": r["before"]["fp"],
                    "fn": r["before"]["fn"],
                    "precision": r["before"]["precision"],
                    "recall": r["before"]["recall"],
                },
                "after": {
                    "reported": len(r["after"]["tp"]) + len(r["after"]["fp"]),
                    "tp": len(r["after"]["tp"]),
                    "fp": r["after"]["fp"],
                    "fn": r["after"]["fn"],
                    "precision": r["after"]["precision"],
                    "recall": r["after"]["recall"],
                },
            }
            for r in rows
        ],
    }


@app.get("/api/rules")
def rules_catalog():
    return {
        "layers": [
            {"code": c, **v} for c, v in sorted(LAYERS.items(), key=lambda kv: kv[1]["order"])
        ],
        "rules": [
            {
                **r,
                "layer_name": layer_name(r["layer"]),
                "subclass_name": subclass_name(r["subclass"]),
                "signal_count": len(r["signals"]),
            }
            for r in sorted(RULES, key=lambda x: (x["layer"], x["id"]))
        ],
        "subclasses": SUBCLASSES,
    }


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def main() -> None:
    import uvicorn

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    print("ClauseGuard 已启动 → http://127.0.0.1:8000  （Ctrl+C 退出）")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
