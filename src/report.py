"""生成审查报告：Markdown（一页摘要 + 分层明细）+ JSON。

对应产品定义的两层输出：
  L1 一页摘要 —— 能不能签 / 风险分 / 三个必谈条款 / 缺失文档告警；
  L2 条款明细 —— 按 L1–L4 分层组织，含原文引用、风险等级、建议改写方向。
"""
from .completeness import check as check_completeness
from .completeness import summary as completeness_summary
from .rules import SEVERITY_ORDER
from .doc_type import DocType
from .taxonomy import LAYERS, layer_name, subclass_name, doc_type_zh
from .verdict import apply_completeness_gate, summarize

_SEV_ZH = {"high": "高", "medium": "中", "low": "低"}
_SEV_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}

# 免责声明只写一份，markdown / JSON / 界面都引用它——三处各写一遍必然漂（报告页曾经就没有）。
DISCLAIMER = "本报告为条款初筛结果，不构成法律意见；签署前请由执业律师复核。"

# 数据处理与立场：对外必须和实际实现一致（改代码同步改这里，见 docs/14 §1.3）
STANCE = "本工具站在采购方（买方）一侧，不中立：结论是「这条对我方不利」。"
DATA_POLICY = [
    "原文保存在部署机 SQLite（明文，未加密），用于你自己的记录与导出。",
    "启用模型复核时只发送命中的候选条款片段（每条≤700 字，通常≤8 条），不发送整份合同。",
    "关闭模型复核或没有 Key 时全程离线，文本不出本机。",
    "删除审查记录会同时删除原文、条款明细与分享链接；无「只删原文留统计」选项。",
    "无等保/SOC2/ISO 27001 资质，未做渗透测试；含商业秘密的合同不建议上传公网实例。",
]


def render_markdown(text, findings: list[dict], doctype: DocType,
                    source: str = "") -> str:
    s = summarize(findings, doctype.type)
    comp, comp_sum = _completeness(text, doctype)
    s["verdict"] = apply_completeness_gate(s["verdict"], comp_sum.get("high_risk_count", 0))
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

    # ---- 订单表的商务要素（P-03）：只报"有没有"，不判高低 ----
    terms = _business_terms(text, doctype)
    if terms:
        lines += ["**商务要素**（只报是否约定，不做高低判断）：", ""]
        lines += ["| 要素 | 是否约定 | 原文 |", "|---|---|---|"]
        for it in terms["items"]:
            mark = "已约定" if it["found"] else "**未约定**"
            val = it["value"] or it["note"]
            lines += [f"| {it['name']} | {mark} | {val} |"]
        lines += [f"", f"> {terms['scope']}", ""]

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

    # ---- 完整性核查（与风险扫描分开：这是「本该有的在不在」） ----
    if comp:
        dpa = doctype.type == "dpa"
        title = "## DPA 数据条款核查" if dpa else "## 完整性核查"
        unit = "数据条款" if dpa else "必备条款"
        lines += [title, "",
                  f"{unit} {comp_sum['required_present']}/{comp_sum['required_total']} 项已覆盖，"
                  f"问题 {comp_sum['risk_count']} 项（其中高 {comp_sum['high_risk_count']} 项）。", ""]
        lines += ["| 状态 | 项目 | 说明 |", "|---|---|---|"]
        for it in comp:
            note = it["why"] if it["status"] != "present" else ""
            ev = f"（{it['evidence']}）" if it.get("evidence") and it["status"] != "present" else ""
            lines += [f"| {_COMP_ICON.get(it['status'], '?')} | {it['rule_id']} {it['name']} | {note}{ev} |"]
        lines += ["", "> 完整性核查不计入上面的风险分与命中数，"
                      "它是另一条判据：风险条款扫到几条，与「合同该有的条款有没有」是两件事。", ""]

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
                f"- **定位**：{f.get('locator', {}).get('clause') or '未编号（字符偏移 %d）' % f.get('locator', {}).get('offset', 0)}",
                f"- **原文引用**：> {f['quote']}",
                f"- **建议方向**：{f['suggestion']}",
                "",
            ]

    lines += ["## 数据处理与立场", "",
              f"- **立场**：{STANCE}",
              "- **数据**：" ]
    lines += [f"  {i}. {t}" for i, t in enumerate(DATA_POLICY, 1)]
    lines += ["", "---", "",
              DISCLAIMER, ""]
    return "\n".join(lines)


_COMP_ICON = {"present": "✓", "missing": "✗", "asymmetric": "⚠", "mismatch": "⚠"}


def _completeness(text: str, doctype: DocType):
    """完整性核查只对采购主协议有意义。

    供应商用户条款（user-tos）里本来就不会有"验收标准/送达地址/我方解除权"，
    对它跑 R19 只会产出一屏噪音——那类文档的结论本来就是 insufficient。
    """
    if not text:
        return [], {}
    # P-02：DPA 有自己的一份清单（数据条款六件事），跑主协议那五类会全判缺失。
    if doctype.type == "dpa":
        items = check_completeness(text, "dpa")
        return items, completeness_summary(items)
    # 只有采购主协议（customer-agreement）才适用这份"五类必备"清单。
    # ToS/订单/没抬头：给一条 not_applicable，不静默跳过——
    # 否则报告上会出现「完整性核查 0/0」这种看不出所以然的空块。
    if doctype.type != "customer-agreement":
        return [{
            "rule_id": "—", "name": "本次不做完整性核查", "status": "not_applicable",
            "severity": "low",
            "why": f"当前文档被判为 {doctype.type}，不是采购主协议；"
                   "必备条款清单（验收/送达/开票/解除权/附件效力）只对采购主协议适用。",
            "advice": "上传《客户协议 / MSA》后再看这一节。",
            "evidence": "",
        }], {"required_total": 0, "required_present": 0, "risk_count": 0,
             "high_risk_count": 0, "applicable": False, "unsupported": ""}
    items = check_completeness(text, doctype.type)
    return items, completeness_summary(items)


def _business_terms(text, doctype) -> dict | None:
    """订单表才给商务要素；别的文档类型不塞，免得看起来像通用能力。"""
    if doctype.type != "order-form":
        return None
    from src.bizterms import extract
    return extract(text)


def render_json(text, findings: list[dict], doctype: DocType,
                source: str = "") -> dict:
    s = summarize(findings, doctype.type)
    comp, comp_sum = _completeness(text, doctype)
    s["verdict"] = apply_completeness_gate(s["verdict"], comp_sum.get("high_risk_count", 0))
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
        "stance": STANCE,
        "data_policy": DATA_POLICY,
        "findings": findings,
        "completeness": comp,
        "completeness_summary": comp_sum,
        "business_terms": _business_terms(text, doctype),
    }
