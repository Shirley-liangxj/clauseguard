"""结论引擎：把「一堆命中的条款」收敛成一句能拍板的话。

产品定义里 L1 的输出要求是「一页摘要：能不能签 / 三个风险点 / 必谈条款」。
关键词命中数量本身不是结论——采购负责人要的是「这份合同要不要签、先谈哪几条」。

判定口径（全部公开，面试可解释）：
  风险分 = 15×高 + 6×中 + 2×低（封顶 100，分数越高越危险）
  高 ≥ 3          → 不建议直接签，先谈
  高 1–2          → 有保留签署
  高 0 且 中 ≥ 2  → 可签署，留意中风险
  其余            → 风险较低

分级只是「初筛结论」，不是法律意见——报告和界面都必须写明这一点。
"""
from .rules import SEVERITY_ORDER
from .taxonomy import LAYERS, layer_name

# 与钱、数据直接相关，必须进谈判议程的规则（PM 视角的「不谈就亏」清单）
MUST_TALK = {"R01", "R02", "R03", "R09", "R11", "R15", "R16", "R17"}

_WEIGHT = {"high": 15, "medium": 6, "low": 2}

_VERDICT = {
    "insufficient": {
        "code": "insufficient",
        "label": "无法给出签署结论",
        "advice": "上传的不是采购主协议（客户协议/MSA），先补齐文档再判断能不能签；"
                  "下面的结果是这份文档自身的条款画像。",
    },
    "reject": {
        "code": "reject",
        "label": "不建议按现文本签署",
        "advice": "先就下面的高风险条款书面谈判，谈不动则暂缓采购。",
    },
    "negotiate": {
        "code": "negotiate",
        "label": "有保留签署",
        "advice": "高风险条款需拿到供应商书面让步（补充协议/邮件确认）后再签。",
    },
    "caution": {
        "code": "caution",
        "label": "风险可控，可签署",
        "advice": "无高风险项，建议留存中风险清单，下一轮续约时一并谈。",
    },
    "pass": {
        "code": "pass",
        "label": "风险较低",
        "advice": "常规法务复核即可，无需专门谈判。",
    },
}


def _verdict_by_counts(counts: dict) -> dict:
    """只按风险条数给结论，不关心文档类型。"""
    if counts["high"] >= 3:
        return _VERDICT["reject"]
    if counts["high"] >= 1:
        return _VERDICT["negotiate"]
    if counts["medium"] >= 2:
        return _VERDICT["caution"]
    return _VERDICT["pass"]


def summarize(findings: list[dict], doc_type: str | None = None) -> dict:
    """产出 L1 层需要的全部结论数据。

    分三类处理（2026-12-10 修订，对应线上 P-02）：
    - 明确 `user-tos`：产品主动放弃的场景，结论仍为「信息不足」；
    - 其它已知非主协议（DPA/SLA/Order Form）：信息不足；
    - `unknown`（粘了片段、没有抬头）：**照常按条数给结论**，但不允许出现「可签」
      （pass 上调为 caution），并在报告顶部带黄条提示——不能因为猜不出类型就把结果吞掉。

    传入 classify() 的返回值（DocType）也可以，这里会取出它的 .type；
    传其它类型直接报错——若写成「非 str 一律当作非主协议」，误传 DocType
    会把一份正常 MSA 静默判成「无法给出签署结论」。
    """
    if doc_type is not None and not isinstance(doc_type, str):
        coerced = getattr(doc_type, "type", None)
        if not isinstance(coerced, str):
            raise TypeError(f"doc_type 应为 str 或 DocType，收到 {type(doc_type).__name__}")
        doc_type = coerced
    counts = {"high": 0, "medium": 0, "low": 0}
    for f in findings:
        counts[f["severity"]] += 1

    risk_score = min(100, sum(_WEIGHT[s] * n for s, n in counts.items()))

    if doc_type == "user-tos":
        # 明确识别为终端用户条款：不出签署结论（它不是采购合同），
        # 但仍要把扫到的风险摆出来——"不在采购范围"不等于"没有风险"。
        v = dict(_VERDICT["insufficient"],
                 label="单方条款·只提示风险，不出签署结论",
                 advice="这是对方单方条款，采购方可谈空间有限；本产品只提示风险，不出签署结论。"
                        "若用于采购，请以《客户协议/MSA》与《DPA》为准。")
    elif doc_type == "dpa":
        # P-02：DPA 是第二类可审文档。它本来就没有价格/续期/SLA，
        # 用主协议那套"缺必备条款"去判一定是 insufficient，等于白审。
        # 这里只就数据条款给结论：可以"可签/谈/不签"，但绝不出现"风险较低"
        # （DPA 单看数据条款不足以支撑"整体可签"）。
        v = _verdict_by_counts(counts)
        if v["code"] == "pass":
            v = _VERDICT["caution"]
    elif doc_type == "order-form":
        # P-03：订单表只承载商务要素（价格/数量/期限/续约），
        # 拿主协议那套判它一定"缺必备条款"。所以只就商务条款给结论，
        # 并明确说明"不单独审"——不能既说缺、又不给结论。
        v = dict(_verdict_by_counts(counts))
        # 护栏（Reviewer 13:57）：①价格/数量只说"有没有"，不做高低判断
        # （没有市场基准，说"偏高"就是新造结论）；②期限/续约/通知期是真风险，R01/R02 照常报；
        # ③验收/送达/解除权不在本表判缺失；④永不出 pass。
        v["advice"] = ("订单表只审商务条款：价格/数量只报是否约定（是否偏高需与报价单核对），"
                       "期限/续约/通知期按风险条款报；验收、送达、解除权在主协议里约定，"
                       "本表不判定——主协议请另行审查。" + v["advice"])
        if v["code"] == "pass":
            v = dict(_VERDICT["caution"], advice=v["advice"])
    elif doc_type is not None and doc_type not in ("customer-agreement", "unknown"):
        # 已知的其它非主协议（SLA 等）：仍然"信息不足"
        # （DPA 与订单表已各自走上面的独立分支，不再落到这里）
        v = _VERDICT["insufficient"]
    elif doc_type == "unknown" and findings:
        # 类型未识别（多半是粘了片段、没有抬头）：不能因为猜不出类型就把结果吞掉。
        # 按已发现的条款给结论，但绝不出现"可签"，并且必须带黄条提示。
        v = _verdict_by_counts(counts)
        if v["code"] == "pass":
            v = _VERDICT["caution"]
    elif doc_type == "unknown":
        v = _VERDICT["insufficient"]
    else:
        v = _verdict_by_counts(counts)

    ordered = sorted(findings, key=lambda f: (SEVERITY_ORDER[f["severity"]], f["rule_id"]))
    return {
        "verdict": v,
        "risk_score": risk_score,
        "counts": counts,
        "total": len(findings),
        "top3": ordered[:3],
        "must_talk": [f for f in ordered if f["rule_id"] in MUST_TALK],
        "by_layer": by_layer(findings),
    }


def by_layer(findings: list[dict]) -> list[dict]:
    """按 L1–L4 汇总，界面画分层风险条用。"""
    out = []
    for code in sorted(LAYERS, key=lambda c: LAYERS[c]["order"]):
        group = [f for f in findings if f["layer"] == code]
        sev = {"high": 0, "medium": 0, "low": 0}
        for f in group:
            sev[f["severity"]] += 1
        out.append({
            "layer": code,
            "name": layer_name(code),
            "desc": LAYERS[code]["desc"],
            "counts": sev,
            "total": len(group),
        })
    return out

_RANK = {"pass": 0, "caution": 1, "negotiate": 2, "reject": 3}

_NOTE = ("另：完整性核查发现 {n} 项高风险（必备条款缺失 / 解除权单向 / 金额大小写不一致），"
         "先补齐或书面谈定再签——上面的风险分只统计了 R01–R18 的风险条款，不含这一类。")


def apply_completeness_gate(verdict: dict, high_count: int) -> dict:
    """完整性核查有高风险项时，把「可签」结论压下来。

    为什么不在 summarize 里做：风险分只由 R01–R18 命中决定（不改口径），
    而「该有的条款没有」「金额自相矛盾」不是风险条款，是**能不能签**的问题。
    所以要压的是结论，不是分数。insufficient 不压（本来就不可签）。
    """
    cur = (verdict or {}).get("code")
    if not high_count or cur not in _RANK:
        return verdict
    floor = "reject" if high_count >= 2 else "negotiate"
    raised = _RANK[cur] < _RANK[floor]
    out = dict(_VERDICT[floor]) if raised else dict(verdict)
    # 无论是否抬档，都要在结论里说清「完整性这一关发现了高危」：
    # 否则「1 条高风险条款 + 1 项必备条款缺失」只会显示成普通的「有保留签署」，
    # 用户看不出是两类问题叠加。规则分依然不动。
    if raised:
        out["previous_code"] = cur
        out["gated_by"] = "completeness"
    out["completeness_high"] = high_count
    if _NOTE.format(n=high_count) not in out.get("advice", ""):
        out["advice"] = out.get("advice", "") + _NOTE.format(n=high_count)
    return out
