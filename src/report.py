"""生成审查报告：Markdown（一页摘要 + 分层明细）+ JSON。

对应产品定义的两层输出：
  L1 一页摘要 —— 能不能签 / 风险分 / 三个必谈条款 / 缺失文档告警；
  L2 条款明细 —— 按 L1–L4 分层组织，含原文引用、风险等级、建议改写方向。
"""
from .rules import SEVERITY_ORDER
from .doc_type import DocType
from .taxonomy import LAYERS, layer_name, subclass_name, doc_type_zh
from .verdict import summarize

_SEV_ZH = {"high": "高", "medium": "中", "low": "低"}
_SEV_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}

# 免责声明只写一份，markdown / JSON / 界面都引用它——三处各写一遍必然漂（报告页曾经就没有）。
DISCLAIMER = "本报告为条款初筛结果，不构成法律意见；签署前请由执业律师复核。"


def render_markdown(text, findings: list[dict], doctype: DocType,
                    source: str = "") -> str:
    s = summarize(findings, doctype.type)
    lines = ["# 合同审查报告", ""]
    if source:
        lines += [f"**来源文件**：{source}", ""]

    # ---- L1 一页摘要 ----
    lines += ["## 一页摘要", ""]
    lines += [
        f"- **审查结论**：**{s['verdict']['label']}**（风险分 {s['risk_score']}/100）",
        f"- **下一步**：{s['verdict']['advice']}",
        f"- **文档类型**：{doc_type_zh(doctype.type)}（`{doctype.type}`）",
    ]
    if doctype.warning:
        lines += [f"- ⚠️ **缺失文档告警**：{doctype.warning}"]
    lines += [
        f"- **风险统计**：{_SEV_ICON['high']} 高 {s['counts']['high']}　"
        f"{_SEV_ICON['medium']} 中 {s['counts']['medium']}　"
        f"{_SEV_ICON['low']} 低 {s['counts']['low']}　（共 {s['total']} 条命中）",
        "",
    ]

    lines += ["**分层分布**：", ""]
    lines += ["| 层级 | 含义 | 高 | 中 | 低 | 合计 |", "|---|---|---|---|---|---|"]
    for g in s["by_layer"]:
        lines += [
            f"| {g['layer']} {g['name']} | {g['desc']} | {g['counts']['high']} "
            f"| {g['counts']['medium']} | {g['counts']['low']} | {g['total']} |"
        ]
    lines += [""]

    if s["top3"]:
        lines += ["**关键风险（Top 3）**："]
        for f in s["top3"]:
            lines += [f"  1. {_SEV_ICON[f['severity']]} [{_SEV_ZH[f['severity']]}] "
                      f"{f['rule_id']} {f['name']}"]
        lines += [""]
    if s["must_talk"]:
        lines += ["**必谈条款**（与钱或数据直接相关）："]
        lines += ["  " + "、".join(f"{f['rule_id']} {f['name']}"
                                   for f in s["must_talk"]), ""]

    # ---- L2 分层明细 ----
    lines += ["## 条款明细（按层）", ""]
    if not findings:
        lines += ["未命中任何风险规则。", ""]
    for code in sorted(LAYERS, key=lambda c: LAYERS[c]["order"]):
        group = [f for f in findings if f["layer"] == code]
        if not group:
            continue
        lines += [f"### {code} {layer_name(code)}", ""]
        for f in sorted(group, key=lambda x: (SEVERITY_ORDER[x["severity"]], x["rule_id"])):
            lines += [
                f"#### {_SEV_ICON[f['severity']]} [{_SEV_ZH[f['severity']]}] "
                f"{f['rule_id']} {f['name']}",
                "",
                f"- **子类**：{f['subclass']} {subclass_name(f['subclass'])}",
                f"- **命中信号**：{', '.join(f['matched_signals'])}",
                f"- **原文引用**：> {f['quote']}",
                f"- **建议方向**：{f['suggestion']}",
                "",
            ]

    lines += ["---", "",
              DISCLAIMER, ""]
    return "\n".join(lines)


def render_json(text, findings: list[dict], doctype: DocType,
                source: str = "") -> dict:
    s = summarize(findings, doctype.type)
    for f in findings:
        f.setdefault("layer_name", layer_name(f["layer"]))
        f.setdefault("subclass_name", subclass_name(f["subclass"]))
    return {
        "source": source,
        "doc_type": doctype.type,
        "doc_type_zh": doc_type_zh(doctype.type),
        "doc_type_warning": doctype.warning,
        "verdict": s["verdict"],
        "risk_score": s["risk_score"],
        "counts": s["counts"],
        "by_layer": s["by_layer"],
        "top3": [f["rule_id"] for f in s["top3"]],
        "must_talk": [f["rule_id"] for f in s["must_talk"]],
        "disclaimer": DISCLAIMER,
        "findings": findings,
    }
