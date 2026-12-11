"""完整性核查：必备条款是否齐全、权利义务是否单向、金额大小写是否自相矛盾。

与 `src/detector.py` 的分工（2026-12-11，Plan A）：

    detector      风险条款扫描：扫到了什么可疑表述（关键词信号 → 候选 → LLM 复核）
    completeness  完整性核查：本该有的条款在不在、责任是否单向、金额是否自相矛盾

后者是"是否存在"的检查，关键词命中器天然做不到——**"缺失"本身没有信号词可命中**，
所以只能单开一条通路：先定义"什么算有"，再报"没有的那几类"。

**不计入 13 条人工标注基线**（那 13 条只覆盖 R01–R18 的风险条款命中）。
报告里单独成节，等人工补齐标注、重算 P/R 之后再决定是否合并口径。
"""
from __future__ import annotations

import re

# ---- R19 必备条款：缺哪类报哪类 ------------------------------------------
# 每类给「命中任一即算有」的正则；`...` 不在这里用，直接写宽松正则。
REQUIRED = [
    {
        "id": "R19-1",
        "name": "缺少验收标准与验收期限",
        "severity": "high",
        "why": "没有验收标准的服务合同，等于对方可以主张「已交付」，你无据可依拒付",
        "advice": "补：验收标准（可用性/功能清单）、验收期限、未通过时的整改与拒付权",
        "patterns": [r"验收标准", r"验收合格", r"验收期", r"验收条件", r"验收通过"],
    },
    {
        "id": "R19-2",
        "name": "缺少通知与送达地址条款",
        "severity": "medium",
        "why": "解约、索赔、涨价通知都以「送达」为生效点，没约定地址就只能扯皮",
        "advice": "补：双方通知邮箱/地址、送达生效规则（发出即送达还是到达生效）",
        "patterns": [r"送达地址", r"通知地址", r"通讯地址", r"送达方式", r"通知方式"],
    },
    {
        "id": "R19-3",
        "name": "缺少开票与税率约定",
        "severity": "medium",
        "why": "不写发票类型与税率，续费时对方可临时加成或只开普票，财务无法入账抵扣",
        "advice": "补：发票类型（增值税专用发票）、税率、开票时点与不合规发票的换开义务",
        "patterns": [r"增值税专用发票", r"发票", r"开票", r"税率"],
    },
    {
        "id": "R19-4",
        "name": "缺少我方（采购方）主动解除权",
        "severity": "high",
        "why": "只给对方终止权、自己只能「到期不续」，等于被锁死；预算变化、项目取消都没有退路",
        "advice": "补：采购方提前 30 日书面通知即可终止，并按未使用期比例退费",
        "patterns": [
            r"客户有权[^。；;\n]{0,24}(?:终止|解除)", r"买方有权[^。；;\n]{0,24}(?:终止|解除)",
            r"采购方有权[^。；;\n]{0,24}(?:终止|解除)", r"甲方有权[^。；;\n]{0,24}(?:终止|解除)",
        ],
    },
    {
        "id": "R19-5",
        "name": "缺少附件/订单与主协议效力关系",
        "severity": "low",
        "why": "订单、SOW、报价单与主协议冲突时以谁为准没写，后面必然各说各话",
        "advice": "补：附件与主协议同等效力；冲突时以主协议为准（或明确优先级顺序）",
        "patterns": [r"附件[^。；;\n]{0,12}同等效力", r"订单[^。；;\n]{0,12}(?:构成|视为)[^。；;\n]{0,12}协议",
                     r"本协议[^。；;\n]{0,10}附件", r"补充协议[^。；;\n]{0,12}同等效力"],
    },
]

# ---- R20 解除权单向：一边有、另一边通篇没有 ------------------------------
_SUPPLIER_TERM = [
    r"供应商有权[^。；;\n]{0,16}(?:终止|解除|暂停)",
    r"我们(?:可|有权)(?:随时|立即)?(?:暂停|终止|解除)",
    r"可随时(?:暂停|终止|解除)(?:本服务|服务|账户)?",
    r"(?:立即|随时)(?:终止|暂停)(?:您|贵司|客户)的?(?:账户|访问|服务)",
]
_BUYER_TERM = [
    r"客户有权[^。；;\n]{0,24}(?:终止|解除)",
    r"买方有权[^。；;\n]{0,24}(?:终止|解除)",
    r"采购方有权[^。；;\n]{0,24}(?:终止|解除)",
    r"(?:甲方|您)有权[^。；;\n]{0,20}(?:终止|解除)",
]

# ---- R21 金额大小写：同一句里大写与小写对不上 ----------------------------
_CN_NUM = {
    "零": 0, "〇": 0, "壹": 1, "贰": 2, "叁": 3, "肆": 4, "伍": 5,
    "陆": 6, "柒": 7, "捌": 8, "玖": 9, "一": 1, "二": 2, "两": 2,
    "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}
_CN_MUL = {"拾": 10, "十": 10, "佰": 100, "百": 100, "仟": 1000, "千": 1000}
_CN_BIG = {"万": 10 ** 4, "亿": 10 ** 8}
_CN_AMOUNT = re.compile(r"([零〇壹贰叁肆伍陆柒捌玖拾佰仟万亿一二三四五六七八九十百千两]{1,24})\s*(?:元|圆)")
# 必须带货币标记，否则「服务期 30 日」「税率 6%」会被当成金额去和大写比
_DIGIT_AMOUNT = re.compile(
    r"(?:¥|￥|RMB|人民币)\s*([0-9][0-9,，]{0,15}(?:\.[0-9]{1,2})?)"
    r"|([0-9][0-9,，]{0,15}(?:\.[0-9]{1,2})?)\s*(?:元|圆)"
)
_SENT_SPLIT = re.compile(r"[。；;!?！？\n]")


def parse_cn_amount(s: str) -> float | None:
    """中文大写金额 → 数字。只处理「元」以内整数（合同金额极少带角分）。"""
    s = s.replace("元", "").replace("圆", "").replace("整", "").replace("正", "")
    total = section = number = 0
    for ch in s:
        if ch in _CN_NUM:
            number = _CN_NUM[ch]
        elif ch in _CN_MUL:
            section += (number or 1) * _CN_MUL[ch]
            number = 0
        elif ch in _CN_BIG:
            section = (section + number) * _CN_BIG[ch]
            total += section
            section = number = 0
        else:
            return None
    return float(total + section + number)


def _money_mismatches(text: str) -> list[dict]:
    out = []
    for sent in _SENT_SPLIT.split(text):
        cn = _CN_AMOUNT.findall(sent)
        dg = [a or b for a, b in _DIGIT_AMOUNT.findall(sent)]
        if not cn or not dg:
            continue
        cns = [v for v in (parse_cn_amount(c) for c in cn) if v]
        dgs = []
        for d in dg:
            try:
                dgs.append(float(d.replace(",", "").replace("，", "")))
            except ValueError:
                pass
        if not cns or not dgs:
            continue
        # 同一句常同时出现「单价/总额/年度」多组金额，任一组差值 > 0.01 才报，
        # 但要求两边数量相等时按位比，否则只报"最大差"（减少误报）
        if len(cns) == len(dgs):
            for c, d in zip(cns, dgs):
                if abs(c - d) > 0.01:
                    out.append({"cn": c, "digit": d, "sentence": sent.strip()[:120]})
                    break
        else:
            for c in cns:
                if all(abs(c - d) > 0.01 for d in dgs):
                    out.append({"cn": c, "digit": max(dgs), "sentence": sent.strip()[:120]})
                    break
    return out


def _present(text: str, patterns) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def check(text: str, doc_type: str = "") -> list[dict]:
    """返回完整性核查明细。

    每条：`{rule_id, name, status, severity, why, advice, evidence}`，
    status ∈ present / missing / asymmetric / mismatch。
    `present` 也返回，界面要显示「五类里过了几类」。
    """
    items: list[dict] = []
    body = text or ""

    for req in REQUIRED:
        ok = _present(body, req["patterns"])
        items.append({
            "rule_id": req["id"],
            "name": req["name"],
            "status": "present" if ok else "missing",
            "severity": req["severity"],
            "why": req["why"],
            "advice": req["advice"],
            "evidence": "" if ok else "全篇未检出该类条款的关键表述",
        })

    sup = _present(body, _SUPPLIER_TERM)
    buy = _present(body, _BUYER_TERM)
    if sup and not buy:
        items.append({
            "rule_id": "R20",
            "name": "解除权单向：对方可终止，我方无对应权利",
            "status": "asymmetric",
            "severity": "high",
            "why": "只给对方留了退出通道，没有给我方留；一旦预算变化只能被动等到期",
            "advice": "补对称条款：我方提前 30 日书面通知可终止，并按未使用期比例退费",
            "evidence": "检出对方单方终止/暂停表述，未检出我方终止权",
        })
    elif sup and buy:
        items.append({
            "rule_id": "R20",
            "name": "解除权双向（已检出我方终止权）",
            "status": "present",
            "severity": "low", "why": "", "advice": "", "evidence": "双方均有终止表述",
        })

    bad = _money_mismatches(body)
    if bad:
        b = bad[0]
        items.append({
            "rule_id": "R21",
            "name": "金额大小写不一致",
            "status": "mismatch",
            "severity": "high",
            "why": "小写与大写对不上，付款/开票时以哪个为准必起争议，且是典型篡改痕迹",
            "advice": "以大写为准并统一两份表述；同时核对付款条款、订单、报价单中的金额",
            "evidence": f"大写 {b['cn']:,.0f} 元 vs 小写 {b['digit']:,.2f} 元 —— {b['sentence']}",
        })

    return items


def summary(items: list[dict]) -> dict:
    """给报告/接口用的汇总：五类必备条款过了几类 + 风险项条数。"""
    req = [i for i in items if i["rule_id"].startswith("R19-")]
    risk = [i for i in items if i["status"] in ("missing", "asymmetric", "mismatch")]
    return {
        "required_total": len(req),
        "required_present": sum(1 for i in req if i["status"] == "present"),
        "risk_count": len(risk),
        "high_risk_count": sum(1 for i in risk if i["severity"] == "high"),
    }
