"""一页纸决策摘要（P-01）。

为什么单独一个模块：4 份访谈里 3 个人说"第一页放目录我就关掉"，
他们要的是「能不能签 / 哪几条必须改 / 改法是什么 / 依据在哪」。
所以这一页不重复明细表，只回答这四件事，且**不新造任何数字**——
红黄绿灯直接映射 verdict，条数直接用 findings/completeness 的原有字段。
"""
from __future__ import annotations

from .rule_text import QUESTIONS

# 真实 verdict 只有五个 code（见 src/verdict.py 的 _VERDICT），
# 早前这里照着"sign/negotiate"写过一版，漏了 pass/caution，导致低风险合同
# 首屏和 Word 都说"材料不足"——把"能不能签"答反了（Reviewer 13:43 抓到）。
VERDICT_LIGHT = {
    "pass": "green",
    "caution": "green",
    "negotiate": "amber",
    "reject": "red",
    "insufficient": "grey",
}
VERDICT_TEXT = {
    "pass": "绿 · 可以签",
    "caution": "绿 · 可以签，但请留意中风险",
    "negotiate": "黄 · 先谈再签",
    "reject": "红 · 不建议按现文本签",
    "insufficient": "灰 · 材料不足",
}
SEV_ZH = {"high": "高", "medium": "中", "low": "低"}
SEV_RANK = {"high": 0, "medium": 1, "low": 2}
MAX_MUST_FIX = 5


def _finding_item(f: dict) -> dict:
    loc = f.get("locator") or {}
    clause = (loc.get("clause") or "").strip()
    sig = (f.get("matched_signals") or [""])[0]
    layer = f.get("layer_name") or f.get("layer") or ""
    why = f"{SEV_ZH.get(f.get('severity'), '')}风险 · {layer}"
    if sig:
        why += f" · 命中「{sig}」"
    return {
        "source": "条款",
        "rule_id": f.get("rule_id", ""),
        "name": f.get("name", ""),
        "severity": f.get("severity", ""),
        "quote": (f.get("quote") or "").strip()[:160],
        "suggestion": (f.get("suggestion") or "").strip(),
        "clause": clause or "未编号",
        "offset": loc.get("offset", 0),
        "why": why,
    }


def _completeness_item(c: dict) -> dict:
    return {
        "source": "必备条款",
        "rule_id": c.get("rule_id", ""),
        "name": c.get("name", ""),
        "severity": c.get("severity", ""),
        "quote": (c.get("evidence") or "全文未找到对应条款").strip()[:160],
        "suggestion": (c.get("advice") or "").strip(),
        "clause": "全文",
        "offset": 0,
        "why": (c.get("why") or "采购方基线要求，缺这条等于没有保护").strip(),
    }


def build(report: dict, title: str = "") -> dict:
    """输入一次审查的 report（render_json 的产物），输出一页纸摘要。"""
    verdict = report.get("verdict") or "insufficient"
    if isinstance(verdict, dict):  # render_json 里是 {code, headline, reason}
        verdict = verdict.get("code") or "insufficient"
    light = VERDICT_LIGHT.get(verdict, "grey")
    counts = report.get("counts") or {}
    comp_sum = report.get("completeness_summary") or {}

    items: list[dict] = []
    for f in report.get("findings") or []:
        if SEV_RANK.get(f.get("severity"), 2) > 1:
            continue  # 低危不进第一页，避免把"必改"稀释掉
        items.append(_finding_item(f))
    for c in report.get("completeness") or []:
        if c.get("status") != "missing":
            continue
        items.append(_completeness_item(c))
    items.sort(key=lambda x: SEV_RANK.get(x["severity"], 2))
    must_fix = items[:MAX_MUST_FIX]

    missing_loc = sum(1 for i in must_fix if i["clause"] == "未编号")
    text = VERDICT_TEXT.get(verdict, "灰 · 材料不足")
    if report.get("doc_type") == "user-tos":
        # 单方条款不是"材料不足"，直说它是什么，别让用户以为上传错了
        text = "灰 · 单方条款，只提示风险"
    if report.get("doc_type") == "user-tos":
        headline = (f"{text}，以下 {len(must_fix)} 条风险供核对"
                    if must_fix else f"{text}，未扫到风险条款")
    elif light == "grey":
        # 材料不足时不能给出"结论"，但仍可以把已经看到的条款列出来
        headline = (f"{text}，以下 {len(must_fix)} 条可先改（补齐材料后再定结论）"
                    if must_fix else f"{text}，没有可判断的条款")
    elif must_fix:
        headline = f"{text}，{len(must_fix)} 条先改"
    else:
        headline = f"{text}，没有必须改的条款"

    return {
        "title": title,
        "light": light,
        "verdict": verdict,
        "light_text": text,
        "headline": headline,
        "must_fix": must_fix,
        "must_fix_count": len(items),
        "shown_count": len(must_fix),
        # 展开条数按等级分开数：不能把没展开的高危一律叫"中风险"（Reviewer 13:43 P1）
        "extra_high": sum(1 for i in items[MAX_MUST_FIX:] if i["severity"] == "high"),
        "extra_medium": sum(1 for i in items[MAX_MUST_FIX:] if i["severity"] == "medium"),
        "high_count": counts.get("high", 0),
        "missing_required": comp_sum.get("missing_count", 0),
        "missing_locator": missing_loc,
        "doc_type": report.get("doc_type", ""),
        "doc_type_zh": report.get("doc_type_zh", ""),
        "disclaimer": report.get("disclaimer", ""),
        "question_hint": QUESTIONS.get(must_fix[0]["rule_id"], "") if must_fix else "",
    }
