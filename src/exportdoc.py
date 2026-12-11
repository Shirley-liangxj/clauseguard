"""把一次审查导出成 Word 报告（法务/采购要"能发出去"的东西）。"""
from __future__ import annotations

import io
from datetime import datetime

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, RGBColor

VERDICT_ZH = {
    # 五个真实 code，不能只写其中四个：漏了 pass/caution 时 Word 结论表显示「—」
    "pass": "可以签署（条款整体可接受）",
    "caution": "可以签署，留意中风险条款",
    "negotiate": "先谈判再签署",
    "reject": "不建议按本文签署",
    "insufficient": "未出签署结论",
}
SEVERITY_ZH = {"high": "高", "medium": "中", "low": "低"}


def _shade(cell, hex_color: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def build_docx(review: dict, user: dict) -> bytes:
    report = review.get("report") or {}
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "微软雅黑"
    style.font.size = Pt(10)
    style.element.rPr.rFonts.set(
        __import__("docx.oxml.ns", fromlist=["qn"]).qn("w:eastAsia"), "微软雅黑"
    )

    doc.add_heading("SaaS 服务协议条款审查报告", level=0)
    p = doc.add_paragraph(
        f"审查对象：{review['title']}　·　审查方：{user['name']}（{user.get('company') or '—'}）"
        f"　·　生成时间：{datetime.now():%Y-%m-%d %H:%M}"
    )
    p.runs[0].font.size = Pt(9)
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)

    # 结论
    verdict = report.get("verdict", {})
    doc.add_heading("一、结论", level=1)
    t = doc.add_table(rows=2, cols=2)
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.cell(0, 0).text = "签署结论"
    # 单一来源：report.verdict.label 由 verdict.py 给（ToS 会和这里不同），
    # 只有老数据没有 label 时才回落到映射表。
    _label = (verdict.get("label") or "").strip() or VERDICT_ZH.get(verdict.get("code", ""), "—")
    t.cell(0, 1).text = _label + f"　（风险分 {review.get('risk_score', 0)}/100）"
    t.cell(1, 0).text = "命中条款"
    t.cell(1, 1).text = (
        f"共 {review.get('total', 0)} 条：高 {review.get('high', 0)} / 中 {review.get('mid', 0)} / 低 {review.get('low', 0)}"
    )
    if verdict.get("headline"):
        doc.add_paragraph(verdict["headline"])
    if verdict.get("reason"):
        doc.add_paragraph(verdict["reason"])
    if report.get("doc_type_warning"):
        warn = doc.add_paragraph("⚠ " + report["doc_type_warning"])
        warn.runs[0].font.color.rgb = RGBColor(0xB3, 0x26, 0x1E)

    # 一页纸决策摘要（P-01）：放在最前面，打印出来第一页就是这一页
    from .summary import build as build_summary

    one = build_summary(report, title=review.get("title", ""))
    doc.add_heading("一页纸结论（先看这页）", level=1)
    lp = doc.add_paragraph(one["headline"])
    lp.runs[0].bold = True
    lp.runs[0].font.size = Pt(12)
    if one["must_fix"]:
        hdr2 = ["定位", "原文（节选）", "建议改法", "依据"]
        t2 = doc.add_table(rows=1, cols=len(hdr2))
        t2.style = "Light Grid Accent 1"
        for i, h in enumerate(hdr2):
            c = t2.rows[0].cells[i]
            c.text = h
            _shade(c, "E8EDF5")
        for it in one["must_fix"]:
            row = t2.add_row().cells
            row[0].text = it["clause"]
            row[1].text = it["quote"]
            row[2].text = it["suggestion"]
            row[3].text = it["why"]
            if it["severity"] == "high":
                _shade(row[0], "FBE3E1")
        if one["must_fix_count"] > one["shown_count"]:
            # 按等级分开数：不能把没展开的高危叫成"中风险"
            parts = []
            if one.get("extra_high"):
                parts.append(f"{one['extra_high']} 条高风险")
            if one.get("extra_medium"):
                parts.append(f"{one['extra_medium']} 条中风险")
            doc.add_paragraph(
                f"（另有 {'、'.join(parts) or '若干条'}未展开，见明细）"
            ).runs[0].font.size = Pt(8)
    else:
        doc.add_paragraph("未发现必须修改的条款。")
    doc.add_paragraph()

    # 条款明细
    doc.add_heading("二、条款明细", level=1)
    items = [f for f in report.get("findings", [])]
    hdr = ["规则", "层级", "等级", "定位", "原文（节选）", "建议方向"]
    # 列数必须跟表头一起走：加一列却忘了改 cols，线上就是 500（12:44 踩过）
    table = doc.add_table(rows=1, cols=len(hdr))
    table.style = "Light Grid Accent 1"
    for i, h in enumerate(hdr):
        cell = table.rows[0].cells[i]
        cell.text = h
        _shade(cell, "E8EDF5")
    for f in items:
        row = table.add_row().cells
        row[0].text = f"{f['rule_id']} {f.get('title', '')}"
        row[1].text = f.get("layer_name", "")
        row[2].text = SEVERITY_ZH.get(f.get("severity", ""), "")
        row[3].text = (f.get("locator") or {}).get("clause") or "—"
        row[4].text = (f.get("quote") or "")[:160]
        row[5].text = f.get("suggestion", "")
        if f.get("severity") == "high":
            _shade(row[2], "FBE3E1")

    # 必谈清单
    must = [f for f in items if f.get("is_must_talk")][:6]
    if must:
        doc.add_heading("三、谈判清单（按优先级）", level=1)
        for i, f in enumerate(must, 1):
            doc.add_paragraph(
                f"{i}. {f['rule_id']} {f.get('title', '')} —— {f.get('suggestion', '')}",
                style="List Number",
            )

    doc.add_paragraph()
    note = doc.add_paragraph(
        "免责声明：本报告由澄雾自动生成，为条款初筛结果，不构成法律意见；"
        "正式签署前请由执业律师复核。"
    )
    note.runs[0].font.size = Pt(8)
    note.runs[0].font.color.rgb = RGBColor(0x8A, 0x90, 0x9A)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
