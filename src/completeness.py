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
        "derived": "buyer_term",  # 与 R20 共用 _BUYER_TERM，避免两处口径打架
    },
    {
        "id": "R19-5",
        "name": "缺少附件/订单与主协议效力关系",
        "severity": "low",
        "why": "订单、SOW、报价单与主协议冲突时以谁为准没写，后面必然各说各话",
        "advice": "补：附件与主协议同等效力；冲突时以主协议为准（或明确优先级顺序）",
        "patterns": [
            r"(?:订单|订单表|采购订单|SOW|附件|附录)[^。；;\n]{0,40}(?:冲突|不一致|优先|为准|管辖)",
            r"(?:冲突|不一致)[^。；;\n]{0,40}(?:订单|附件|SOW|附录)[^。；;\n]{0,20}(?:为准|优先|管辖)",
            r"(?:订单|附件|SOW)[^。；;\n]{0,12}同等效力",
            r"本协议[^。；;\n]{0,10}附件",
        ],
    },
]

# ---- R20 解除权单向：一边有、另一边通篇没有 ------------------------------
_SUPPLIER_TERM = [
    r"(?:供应商|乙方|服务方|供方)有权[^。；;\n]{0,20}(?:终止|解除|暂停|中止)",
    r"(?:供应商|乙方)(?:可|有权)[^。；;\n]{0,14}(?:停止|中止)(?:向)?(?:甲方|您)?(?:提供)?(?:服务|访问)",
    r"供应商有权[^。；;\n]{0,16}(?:终止|解除|暂停)",
    r"我们(?:可|有权)(?:随时|立即)?(?:暂停|终止|解除)",
    r"可随时(?:暂停|终止|解除)(?:本服务|服务|账户)?",
    r"(?:立即|随时)(?:终止|暂停)(?:您|贵司|客户)的?(?:账户|访问|服务)",
]
_BUYER_TERM = [
    r"(?:甲方|买方|客户|采购方|您)有权[^。；;\n]{0,24}(?:终止|解除|中止)",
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


# ---- DPA 专用核查（P-02）--------------------------------------------------
# 数据处理附录不是"缩水版主协议"：它要回答的是另外六个问题。
# 用同一套 present/missing 机制，但**只对 doc_type=dpa 生效**，
# 否则一份 DPA 会被主协议的 5 类必备条款判成"全缺"，那是误报。
DPA_REQUIRED = [
    {
        "id": "D-1",
        "topic": "子处理者变更的通知与反对权",
        "severity": "high",
        "why": "供应商换云厂商/外包商等于数据多经一手，不通知我方就无法评估风险，也拦不住",
        "advice": "补：新增或变更子处理者需提前 30 日通知，我方有权基于合理理由反对并解除",
        "patterns": [r"子处理(?:者|方)", r"sub-?processor", r"次级处理", r"再委托"],
    },
    {
        "id": "D-2",
        "topic": "跨境传输的合法路径",
        "severity": "medium",
        "why": "数据出境没有约定就等于把合规责任全留给采购方，出了事第一个被问的是你",
        "advice": "补：出境场景清单、标准合同/安全评估等合法路径、境外接收方名单",
        "patterns": [r"跨境", r"出境", r"境外", r"cross-?border", r"standard contractual clauses"],
        "skip_if_absent": [r"跨境", r"出境", r"境外", r"cross-?border"],  # 全文都不提跨境则不适用
    },
    {
        "id": "D-3",
        "topic": "禁止把客户数据用于模型训练",
        "severity": "high",
        "why": "「改进服务」四个字足以把合同文本喂给模型；默认允许就是把商业秘密送出去",
        "advice": "补：明确不得用于训练/微调；如需使用须单独书面同意且可撤回",
        "patterns": [r"训练", r"模型", r"机器学习", r"train", r"machine learning", r"improve"],
        "not_applicable_if": [r"不得[^。；\n]{0,30}(?:训练|模型)", r"不用于[^。；\n]{0,20}训练"],
    },
    {
        "id": "D-4",
        "topic": "删除/返还与删除证明",
        "severity": "high",
        "why": "合同结束数据还留在对方库里，等于关系没断干净；没有删除证明就无法向审计交代",
        "advice": "补：终止后 30 日内返还并删除，出具书面删除证明，备份按周期覆盖",
        "patterns": [r"删除", r"返还", r"销毁", r"delete", r"return", r"销毁证明"],
    },
    {
        "id": "D-5",
        "topic": "审计权",
        "severity": "medium",
        "why": "不能审计就只能信供应商自述；等出事再要记录，通常已经拿不到",
        "advice": "补：每年至少一次审计权，可用第三方报告（SOC2/等保）替代现场审计",
        "patterns": [r"审计", r"审核", r"audit", r"SOC\s*2", r"等保"],
        "skip_if_absent": [r"审计", r"审核", r"audit"],
    },
    {
        "id": "D-6",
        "topic": "安全事件通知时限",
        "severity": "high",
        "why": "泄露发生后 72 小时是监管报告窗口，供应商拖一周才通知，我方连报告都来不及写",
        "advice": "补：发现后 24–72 小时内书面通知，含影响范围、已采取措施、联系人",
        "patterns": [r"泄露", r"安全事件", r"数据事件", r"breach", r"incident", r"小时"],
    },
]

DPA_IDS = {r["id"] for r in DPA_REQUIRED}


def _present(text: str, patterns) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


NON_CONTRACT_TYPES = ("user-tos", "dpa", "sla", "order-form", "privacy-policy", "unknown")


def check(text: str, doc_type: str = "") -> list[dict]:
    """返回完整性核查明细。

    每条：`{rule_id, name, status, severity, why, advice, evidence}`，
    status ∈ present / missing / asymmetric / mismatch / not_applicable / unsupported。

    两个门控（A-1c，Reviewer 2026-12-11 要求）：
    - 文档类型：只对 customer-agreement（客户协议/MSA）给「缺哪类」结论；
      ToS / DPA / SLA / 订单表 本身就不是完整采购合同，报「缺 5 类」是误报。
    - 语言：只支持中文文本（正则与金额大写都是中文规则）；英文 MSA 报「不支持」，
      而不是假装算出来 5/5 缺失。
    """
    body = text or ""
    # 只拦「本来就不是完整采购合同」的几类；sales-agreement / purchase 等一概放行
    if doc_type == "dpa":
        return _check_dpa(body)
    if doc_type in NON_CONTRACT_TYPES:
        if doc_type == "unknown":
            why = "无法识别文档类型（没有抬头/标题），完整性核查不适用；风险规则档仍会照常出结论"
        else:
            why = f"文档类型判定为 {doc_type}，不是完整采购合同；完整性核查只对《客户协议/MSA》生效"
        return [_note("R19-scope", "not_applicable", "medium", why,
                      "请补传《客户协议/MSA》后再看必备条款覆盖情况")]
    if _cn_ratio(body) < 0.2:
        return [_note("R19-lang", "unsupported", "medium",
                      "这份文本不是中文（或中文占比过低），完整性核查目前只支持中文",
                      "英文合同请用风险规则档（R01–R18 支持中英信号）或人工复核")]

    items: list[dict] = []
    sup = _present(body, _SUPPLIER_TERM)
    buy = _present(body, _BUYER_TERM)   # R19-4 与 R20 共用这一处判定

    for req in REQUIRED:
        ok = buy if req.get("derived") == "buyer_term" else _present(body, req["patterns"])
        item = {
            "rule_id": req["id"],
            "name": req["name"],
            "status": "present" if ok else "missing",
            "severity": req["severity"],
            "why": req["why"],
            "advice": req["advice"],
            "evidence": "" if ok else "全篇未检出该类条款的关键表述",
        }
        # MSA 的验收标准通常在 SOW/订单里，不在主协议正文——
        # 直接报 high missing 会让 Zoom 这类正常合同多出一条高风险误报（A-1c 收尾 P1）。
        if req["id"] == "R19-1" and not ok and doc_type in ("customer-agreement", "sales-agreement"):
            item["status"] = "not_applicable"
            item["severity"] = "low"
            item["why"] = "客户协议/MSA 常把验收标准留在 SOW/订单里，正文不写属常见做法"
            item["advice"] = "验收标准请在 SOW/订单中核对；若主协议完全没提，建议补「验收以订单附件为准」"
            item["evidence"] = "主协议正文未检出验收标准；SOW/订单未在本份文本内"
        items.append(item)

    if sup and not buy:
        items.append({
            "rule_id": "R20",
            "name": "解除权单向：对方可终止，我方无对应权利",
            "status": "asymmetric",
            "severity": "high",
            "why": "只给对方留了退出通道，没有给我方留；一旦预算变化只能被动等到期",
            "advice": "补对称条款：我方提前 30 日书面通知可终止，并按未使用期比例退费",
            "evidence": "检出对方单方终止/暂停表述，未检出我方终止权（甲方/客户/买方/采购方均无）",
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


def _note(rule_id: str, status: str, severity: str, name: str, advice: str) -> dict:
    return {"rule_id": rule_id, "name": name, "status": status, "severity": severity,
            "why": "", "advice": advice, "evidence": name}


def _cn_ratio(text: str) -> float:
    """中文占比：用来判断「这份文本到底是不是中文合同」。"""
    compact = re.sub(r"\s", "", text)
    if not compact:
        return 0.0
    han = len(re.findall(r"[\u4e00-\u9fff]", compact))
    return han / len(compact)


def _check_dpa(body: str) -> list[dict]:
    """DPA 专用清单：只问数据条款六件事，不套主协议那 5 类。

    「没有对应条款」分两种：
    - 本来就不适用（全文不提跨境/审计）→ not_applicable，不报"缺失"；
    - 该有却没有 → missing，带采购方为什么在意的理由。
    """
    if _cn_ratio(body) < 0.2 and not re.search(r"[A-Za-z]{20}", body):
        return [_note("D-lang", "unsupported", "medium",
                      "这份文本内容过少，无法按 DPA 清单核查", "请上传完整的数据处理附录")]
    items: list[dict] = []
    for req in DPA_REQUIRED:
        hit = _present(body, req["patterns"])
        if not hit and req.get("not_applicable_if") and _present(body, req["not_applicable_if"]):
            items.append(_note(req["id"], "not_applicable", "low",
                               f"{req['topic']}——本文档已明确排除该情形", req["advice"]))
            continue
        if not hit and req.get("skip_if_absent") and not _present(body, req["skip_if_absent"]):
            items.append(_note(req["id"], "not_applicable", "low",
                               f"{req['topic']}——全文未涉及该场景，本条不适用", req["advice"]))
            continue
        items.append({
            "rule_id": req["id"], "name": req["topic"] if hit else req["topic"] + "（未约定）",
            "status": "present" if hit else "missing",
            "severity": req["severity"], "why": req["why"], "advice": req["advice"],
            "evidence": "" if hit else "全篇未检出该类条款的关键表述",
        })
    return items


def summary(items: list[dict]) -> dict:
    """给报告/接口用的汇总：五类必备条款过了几类 + 风险项条数。"""
    is_dpa = any(i["rule_id"] in DPA_IDS for i in items)
    ids = DPA_IDS if is_dpa else {r["id"] for r in REQUIRED}
    req = [i for i in items if i["rule_id"] in ids]
    risk = [i for i in items if i["status"] in ("missing", "asymmetric", "mismatch")]
    return {
        "unsupported": next((i["rule_id"] for i in items
                             if i["status"] in ("not_applicable", "unsupported")), ""),
        "required_total": len(req),
        "required_present": sum(1 for i in req if i["status"] == "present"),
        "risk_count": len(risk),
        "high_risk_count": sum(1 for i in risk if i["severity"] == "high"),
    }
