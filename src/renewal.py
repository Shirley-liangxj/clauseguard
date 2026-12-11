"""续约建议：把「合同画像 + 到期时间」收敛成一句能执行的话。

采购负责人真正要回答的不是「这合同有没有问题」，而是「这周我该拿它怎么办」：
续签、重谈、还是换供应商。这个模块只做这一次收敛，规则全部可解释、可复算。

输入只用得到产品里已有的信号：
  days_left   距今到期天数（负数为已过期，None 为没填到期日）
  verdict     结论码（reject / negotiate / caution / pass / insufficient）
  high        高风险条款数
  risk_score  风险分（0–100）
  status      合同状态（open / negotiating / signed）

强约束（写进产品说明，不许含糊）：
  1. 这只是「要不要开谈判」的排序建议，不是法律意见，也不判断供应商能力；
  2. 我们**没有**价格历史、用量、替代供应商比价——所以永远不说「该换供应商」这种
     需要市场信息的结论，最多说「按现文本不建议续签，先备选方案」；
  3. 没填到期日就是「无法判断」，不许默认成「不急」。
"""
from __future__ import annotations

# 阈值集中在这里，改口径只改这一处，页面上的依据文案也从这里取数
HIGH_LIMIT = 3          # 高风险 ≥3 条视为「文本不过关」
MID_LIMIT = 1           # 高风险 ≥1 条视为「有保留」
NEAR_DAYS = 60          # 临期窗口内才需要做决定


def decide(row: dict, near_days: int = NEAR_DAYS) -> dict:
    """返回 {code, label, tone, reasons[], action}。

    code: renew / renegotiate / prepare_switch / fill_due / observe
    tone: low / mid / high（前端配色）
    """
    days = row.get("days_left")
    verdict = (row.get("verdict") or "").strip()
    high = int(row.get("high") or 0)
    score = int(row.get("risk_score") or 0)
    status = (row.get("status") or "open")
    reasons: list[str] = []

    if days is None:
        return {
            "code": "fill_due",
            "label": "先补到期日",
            "tone": "mid",
            "action": "没有到期日就无法排期；补上之后才会进入提醒。",
            "reasons": ["合同记录了审查结果，但没有填写到期日"],
        }

    if verdict == "insufficient":
        reasons.append("上传的不是采购主协议，条款画像不能直接用于签约判断")
        if days <= near_days:
            reasons.append(f"距到期 {days} 天" if days >= 0 else f"已过期 {-days} 天")
            return {"code": "renegotiate", "label": "补文档再谈", "tone": "mid",
                    "action": "先拿到 MSA/客户协议与 DPA，再判断能不能续。",
                    "reasons": reasons}
        return {"code": "observe", "label": "先补文档", "tone": "mid",
                "action": "到期还早，先把主协议找齐。", "reasons": reasons}

    if days < 0:
        reasons.append(f"已过期 {-days} 天，服务可能已在自动续订状态下运行")
        if high >= HIGH_LIMIT or verdict == "reject":
            reasons.append(f"{high} 条高风险条款，结论：{_verdict_zh(verdict)}")
            return {"code": "prepare_switch", "label": "备选后再续", "tone": "high",
                    "action": "按现文本不建议直接续；先找 1 家备选报价，再拿备选去谈条款。",
                    "reasons": reasons}
        reasons.append(f"{high} 条高风险 · 风险分 {score}")
        return {"code": "renegotiate", "label": "先谈再续", "tone": "mid",
                "action": "续可以续，但把高风险条款一次性谈掉，别又签一年。",
                "reasons": reasons}

    if days <= near_days:
        reasons.append(f"距到期 {days} 天，进入决策窗口")
        if high >= HIGH_LIMIT or verdict == "reject":
            reasons.append(f"{high} 条高风险条款，结论：{_verdict_zh(verdict)}")
            return {"code": "renegotiate", "label": "重谈后签", "tone": "high",
                    "action": "带着必谈清单去谈；谈不动就按备选方案处理。",
                    "reasons": reasons}
        if high >= MID_LIMIT or verdict in ("negotiate", "caution"):
            reasons.append(f"{high} 条高风险 · 结论：{_verdict_zh(verdict)}")
            return {"code": "renegotiate", "label": "谈完再签", "tone": "mid",
                    "action": "只谈高风险那几条，拿到书面让步就可以签。",
                    "reasons": reasons}
        reasons.append(f"无高风险条款，风险分 {score}")
        if status == "signed":
            reasons.append("合同已归档，走常规续订流程即可")
        return {"code": "renew", "label": "可续签", "tone": "low",
                "action": "按现文本续订，留意涨价与自动续约条款。",
                "reasons": reasons}

    # 不在决策窗口内
    reasons.append(f"距到期还有 {days} 天")
    if high >= HIGH_LIMIT:
        reasons.append(f"{high} 条高风险条款，建议提前准备谈判材料")
        return {"code": "observe", "label": "提前备谈", "tone": "mid",
                "action": "现在不急着谈，但可以把必谈清单先发给供应商预热。",
                "reasons": reasons}
    return {"code": "observe", "label": "观察", "tone": "low",
            "action": "到期前 60 天再处理。", "reasons": reasons}


_ZH = {
    "reject": "不建议按现文本签署",
    "negotiate": "有保留签署",
    "caution": "风险可控",
    "pass": "风险较低",
    "insufficient": "未出签署结论",
}


def _verdict_zh(code: str) -> str:
    return _ZH.get(code, code or "未评级")
