"""风险规则库：18 条采购方视角规则，含中英双语识别信号。

本文件是 docs/02-条款分类与风险规则库.md 的可执行版本，两者须保持一致。
每条的 `signals` 是「任一命中即触发」的触发短语（英文按大小写不敏感匹配）。
v0.1 用关键词预筛，第 5 步评测后按召回/精确率回改。
"""

RULES = [
    # ---- L1 商务层 ----
    {
        "id": "R01", "layer": "L1", "subclass": "L1.2", "name": "自动续约（默认续订，需主动退订）",
        "severity": "high",
        "signals": [
            "自动续约", "自动续订", "自动延期", "自动展期", "除非提前",
            "auto-renew", "automatic renewal", "automatically renew",
            "auto renew", "renew automatically", "renews automatically",
            "automatic renewal", "auto-renewal",
        ],
        "suggestion": "改为「续约需双方书面确认」；或续约前 60 天提醒",
    },
    {
        "id": "R02", "layer": "L1", "subclass": "L1.1", "name": "单方涨价",
        "severity": "high",
        "signals": [
            "价格调整", "保留调价", "随时调整费率", "调整价格", "涨价",
            "更改...价格", "修改...价格", "调整...价格", "提高...价格",
            "price increase", "increase the fees", "increase fees",
            "adjust the fees", "reserve the right to change ... price",
            "change the fees", "rate increase", "price changes",
        ],
        "suggestion": "年涨幅上限（如 ≤CPI 或 5%），调价需提前 90 天书面通知",
    },
    {
        "id": "R03", "layer": "L1", "subclass": "L1.3", "name": "预付款不退",
        "severity": "medium",
        "signals": [
            "概不退款", "不予退还", "不予退款", "预付费用不予", "不可退款", "不可取消",
            "non-refundable", "non refundable", "no refund", "not refundable",
            "all fees are non-refundable", "fees paid are non-refundable",
        ],
        "suggestion": "按剩余周期比例退款；供应商违约时全额退款",
    },
    {
        "id": "R04", "layer": "L1", "subclass": "L1.2", "name": "初始期过长且锁定",
        "severity": "medium",
        "signals": [
            "初始期限", "初始期", "三年", "3 年", "36 个月",
            "initial term", "initial period", "three (3) years", "three years",
            "36 months", "term of three",
        ],
        "suggestion": "年付、可 12 个月内解约或仅按当期计费",
    },

    # ---- L2 服务层 ----
    {
        "id": "R05", "layer": "L2", "subclass": "L2.1", "name": "供应商单方变更/停用服务",
        "severity": "high",
        "signals": [
            "随时修改", "修改服务", "单方变更", "随时调整服务", "无需通知",
            "modify or discontinue", "change ... at any time",
            "reserve the right to change", "reserve the right to modify",
            "with or without notice", "in its sole discretion", "discontinue",
        ],
        "suggestion": "重大不利变更需征得同意，否则可免费解约并按比例退款",
    },
    {
        "id": "R06", "layer": "L2", "subclass": "L2.2", "name": "SLA 可用性偏低",
        "severity": "medium",
        "signals": [
            "99.9%", "99.5%", "99%", "可用性", "计划内维护",
            "uptime", "availability", "scheduled maintenance",
            "service level agreement", "sla",
        ],
        "suggestion": "可用性 ≥99.9%；计划内维护每月限时并提前通知",
    },
    {
        "id": "R07", "layer": "L2", "subclass": "L2.3", "name": "服务积分为唯一补偿",
        "severity": "high",
        "signals": [
            "唯一补偿", "服务积分", "积分上限", "唯一救济",
            "sole and exclusive remedy", "sole remedy", "service credit",
            "credits ... sole", "exclusive remedy",
        ],
        "suggestion": "补偿按违约时长阶梯计算，并保留解约权",
    },
    {
        "id": "R08", "layer": "L2", "subclass": "L2.3", "name": "无明确响应时限",
        "severity": "medium",
        "signals": [
            "合理时间内", "合理时间", "响应时间", "及时响应",
            "commercially reasonable", "reasonable time", "reasonable efforts",
            "no response time", "within a reasonable",
        ],
        "suggestion": "写明 P1 故障 1 小时内响应、4 小时内有应对方案",
    },

    # ---- L3 数据与合规层 ----
    {
        "id": "R09", "layer": "L3", "subclass": "L3.1", "name": "客户数据用于训练/改进",
        "severity": "high",
        "signals": [
            "训练模型", "用于训练", "改进服务", "机器学习", "模型训练",
            "train ... model", "train our ... model", "machine learning",
            "improve ... service", "ai training", "train ai", "training data",
            "aggregate ... data", "derive ... insights",
        ],
        "suggestion": "默认不得用于训练；如需使用须单独书面同意并可撤回",
    },
    {
        "id": "R10", "layer": "L3", "subclass": "L3.1", "name": "数据归属不清",
        "severity": "high",
        "signals": [
            "数据所有权", "数据归属", "归供应商所有", "数据属于",
            "ownership of ... data", "owns ... data", "all right, title",
            "data ... belongs to", "data is owned",
        ],
        "suggestion": "明确「客户数据归客户所有，供应商仅在提供服务范围内使用」",
    },
    {
        "id": "R11", "layer": "L3", "subclass": "L3.2", "name": "数据出境无合规义务",
        "severity": "high",
        "signals": [
            "境外", "数据出境", "存储于境外", "跨境传输", "境外处理",
            "outside ... country", "outside the united states",
            "cross-border", "stored ... outside",
            "processed ... outside",
        ],
        "suggestion": "注明存储地；出境须符合国内法规并由供应商承担合规责任",
    },
    {
        "id": "R12", "layer": "L3", "subclass": "L3.2", "name": "子处理方变更无通知",
        "severity": "medium",
        "signals": [
            "子处理方", "分包商", "无需通知", "事后通知", "第三方服务商",
            "subprocessor", "sub-processor", "subcontractor",
            "sub-contractor", "without notice", "third-party processor",
        ],
        "suggestion": "变更前 30 天书面通知，采购方可合理反对并解约",
    },
    {
        "id": "R13", "layer": "L3", "subclass": "L3.3", "name": "泄露通知时限过长",
        "severity": "high",
        "signals": [
            "泄露通知", "72 小时", "72小时", "合理时间内通知", "安全事件",
            "breach notification", "72 hours", "notify ... breach",
            "security incident", "notification of ... breach", "data breach",
        ],
        "suggestion": "发现安全事件后 24 小时内通知，并提供影响范围和处置报告",
    },
    {
        "id": "R14", "layer": "L3", "subclass": "L3.4", "name": "退出后数据删除/返还不明确",
        "severity": "medium",
        "signals": [
            "数据删除", "数据返还", "导出", "删除证明", "数据迁移",
            "delete ... data", "export ... data", "return ... data",
            "retrieval of ... data", "data deletion", "deletion ... data",
        ],
        "suggestion": "终止后 30 天内提供可读格式导出；删除后出具书面证明",
    },

    # ---- L4 法律风险层 ----
    {
        "id": "R15", "layer": "L4", "subclass": "L4.1", "name": "责任上限过低",
        "severity": "high",
        "signals": [
            "责任上限", "累计责任", "不超过已支付", "赔偿总额",
            "损害赔偿金总额", "责任限制", "最高不超过", "超出...支付",
            "aggregate liability", "total liability", "liability ... not exceed",
            "liability ... limited to", "liability shall not exceed",
            "cap ... liability", "liability ... capped",
        ],
        "suggestion": "上限不低于年费的 2–3 倍；数据泄露与保密违约不受上限限制",
    },
    {
        "id": "R16", "layer": "L4", "subclass": "L4.1", "name": "排除间接/利润/数据损失",
        "severity": "high",
        "signals": [
            "间接损失", "利润损失", "数据损失", "间接损害", "排除",
            "indirect", "consequential", "incidental", "special ... damages",
            "loss of profits", "loss of data", "loss of use", "punitive",
        ],
        "suggestion": "数据损失、保密违约、数据泄露应明确列为可赔偿直接损失",
    },
    {
        "id": "R17", "layer": "L4", "subclass": "L4.3", "name": "供应商可随时无故终止",
        "severity": "high",
        "signals": [
            "随时终止", "无故终止", "单方终止", "随时解除", "无理由终止", "任意终止",
            "terminate ... at any time", "terminate ... in its sole discretion",
            "terminate ... without cause", "revoke ... at any time",
        ],
        "suggestion": "无故终止需提前 ≥6 个月通知，并保证数据导出",
    },
    {
        "id": "R18", "layer": "L4", "subclass": "L4.4", "name": "争议地为供应商所在地",
        "severity": "low",
        "signals": [
            "管辖", "适用法律", "审判地点", "管辖法院", "仲裁地",
            "governed by the laws of", "governing law", "jurisdiction",
            "venue", "exclusive jurisdiction", "forum",
        ],
        "suggestion": "争议地改为采购方所在地或中立仲裁机构；可作为谈判加分项",
    },
]

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# ---- 产品化字段（判断问题 / 理想条款），与 docs/02 保持一致 ----
from src.rule_text import QUESTIONS as _Q, IDEALS as _I, MARKET as _M  # noqa: E402

for _r in RULES:
    _r["question"] = _Q.get(_r["id"], "")
    _r["ideal"] = _I.get(_r["id"], "")
    _r["market"] = _M.get(_r["id"], "")

RULES_BY_ID = {r["id"]: r for r in RULES}
