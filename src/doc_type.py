"""文档类型识别 + 缺失文档告警。

从真实数据长出来的功能：终端用户条款 ≠ 采购协议，审查器必须先判断
上传的是哪类文档，缺了买家关键条款时在第一层就明确提示，而不是假装审完。
"""
import re
from dataclasses import dataclass


@dataclass
class DocType:
    type: str          # dpa | sla | order-form | customer-agreement | user-tos | unknown
    warning: str | None = None


# (类型, 触发正则列表)，命中即判（英文忽略大小写，短缩写用词边界）
_TYPE_RULES = [
    # 注意：中文别加 \b —— 中文是 word 字符，"采购订单"里"订单"前面没有边界，
    # 加了 \b 反而匹配不上（这份订单表因此被判成"客户协议"，P-03 现场踩到）。
    ("dpa", [
        r"\bdata processing addendum\b", r"数据处理附录", r"数据处理协议", r"\bdpa\b",
    ]),
    ("sla", [
        r"\bservice level agreement\b", r"\bservice levels\b", r"服务等级协议", r"\bsla\b", r"\buptime\b",
    ]),
    ("order-form", [
        r"\border form\b", r"\bpurchase order\b", r"订单", r"订购单",
    ]),
    ("customer-agreement", [
        r"\bcustomer agreement\b", r"\bmaster subscription agreement\b",
        r"\bmaster service agreement\b", r"\bsubscription agreement\b",
        r"\bservice agreement\b", r"客户协议", r"主协议", r"\bmsa\b",
    ]),
    ("user-tos", [
        r"\bterms of service\b", r"\bterms of use\b", r"\buser terms\b",
        # 只认"用户向"的写法：裸的"服务条款"常是采购合同里的章节名，
        # 认了会把采购合同误判成 ToS（P-03 改 \b 时现场踩到）。
        r"\bacceptable use\b", r"用户服务条款", r"用户协议", r"用户条款", r"注册协议",
    ]),
]

_MISSING_DOC = {
    "user-tos": "这是面向终端用户的条款，缺少续约/定价/SLA/数据处理等采购方关键条款，请补充上传《客户协议/MSA》与《DPA》。",
    "dpa": "这是数据处理附录（DPA），已按数据条款清单审查；价格、续期、SLA 等商务条款不在本文档内，请另行审查《客户协议/MSA》。",
    "sla": "这是服务等级协议，缺少商务与数据条款，请补充《客户协议》与《DPA》。",
    # P-03：订单表只承载商务要素，改成"不单独审"而不是"缺东西"——
    # 否则用户看到"请补充 MSA"会以为产品不会审订单表。
    "order-form": "这是订单表：产品只审商务条款（价格/数量/期限/续约）；验收、送达、解除权等在主协议中约定，本表不单独判定。",
}


def classify(text: str) -> DocType:
    # 先看标题区（前 400 字），再看全文：避免正文里提到「Customer Agreement」
    # 就误判成客户协议（Asana 用户条款 §2 反复出现 Customer Agreement 就是反例）。
    for scope in (text[:400], text):
        for t, patterns in _TYPE_RULES:
            for p in patterns:
                if re.search(p, scope, re.IGNORECASE):
                    return DocType(t, _MISSING_DOC.get(t))
    # 独立的「XX 服务条款 / 使用条款」：标题里有、又没有任何甲乙方主体——
    # 这是 ToS，不是采购合同。不能因为"服务条款"在采购合同里也是章节名，
    # 就把独立的 ToS 一起打成 unknown（Reviewer 14:07 抓到）。
    _head = text[:200]
    if re.search(r"服务条款|使用条款|用户协议", _head) and not re.search(
        r"甲方|乙方|采购方|需方|供应商", _head
    ):
        return DocType("user-tos", _MISSING_DOC.get("user-tos"))

    # 中文合同标题常写作「XX 服务协议 / 采购合同」，上面那组英文关键词帮不上忙。
    # 用双方主体称谓兜底：出现 甲方/乙方/采购方，或同时出现 供应商+客户，算采购主协议；
    # 只有「您/用户」的仍然归 unknown —— 那更像终端用户条款。
    head = text[:400]
    if re.search(r"甲方|乙方|采购方|需方", head) or (
        re.search(r"供应商", head) and re.search(r"客户|采购", head)
    ):
        return DocType("customer-agreement", _MISSING_DOC.get("customer-agreement"))
    return DocType("unknown", "无法识别文档类型，请确认上传的是采购协议而非宣传页/用户条款。")
