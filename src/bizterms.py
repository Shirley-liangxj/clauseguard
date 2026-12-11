"""订单表的商务要素抽取（P-03）。

只做"有没有写、原文是哪句"，**不做高低判断**——没有市场基准，
说"价格偏高"就是新造结论（Reviewer 13:57 的护栏①）。

字段固定五项：价格 / 数量 / 期限 / 续约 / 付款节点。
每个字段给：name、found、value（原文片段）、note（没写时的提示）。
续约额外给 `auto_renew`：True=自动续、False=明确不自动续、None=没写清。
"""
import re

_PRICE = re.compile(r"(?:单价|总价|总金额|金额|价款)[^。；\n]{0,20}?(\d[\d,，]*(?:\.\d+)?\s*(?:元|万元|美元))")

# 数量有两种写法：前缀式（"账号 200 个"）与后缀式（"50 个并发用户"）。
# 只写前缀式会漏掉"50 个并发用户"这种订单表里很常见的写法（Reviewer 14:26 指出）。
_QTY_PREFIX = re.compile(r"(?:数量|账号|用户|席位|并发|调用|次数)[^。；\n]{0,12}?(\d[\d,，]*\s*(?:个|席|人|次|万次|账户))")
_QTY_SUFFIX = re.compile(r"(\d[\d,，]*\s*个(?:并发用户|并发|账号|席位|用户|席位授权)?|\d[\d,，]*\s*(?:万次|次调用))")

_TERM = re.compile(r"(?:服务期限|许可期限|合同期限|有效期)[^。；\n]{0,12}?(\d+\s*(?:个月|月|年|日))")

# 续约：必须先处理"不自动续约/取消自动续约/无自动续约"，否则会被标题里的"自动续约"带反。
_RENEW_NEG = re.compile(r"(?:不|无|非|不再|无需|取消)(?:再)?\s*自动\s*(?:续约|续订|延期)")
_RENEW_POS = re.compile(r"自动\s*(?:续约|续订|延期)")
_RENEW_NOTICE = re.compile(r"(?:提前|届满前)\s*(\d+\s*(?:日|天|个月))")

# 付款节点：订单表里最容易漏、又最能反映现金流的一项。
_PAYMENT = re.compile(r"[^。；\n]{0,24}?(\d+\s*(?:个工作日|日|天))\s*(?:内)?\s*(?:付款|支付|结算)")

_MISSING = {
    "price": "未写单价/总价——需与报价单核对后补进订单",
    "quantity": "未写数量/账号数——交付范围无法核对",
    "term": "未写服务期限——起算日与到期日不明",
    "renewal": "未写续约方式——到期是否自动续订不明",
    "payment": "未写付款节点——现金流与验收挂钩方式不明",
}


def _snip(m) -> str:
    return re.sub(r"\s+", " ", m.group(0)).strip()[:60]


def _renewal(text: str) -> dict:
    neg = _RENEW_NEG.search(text)
    pos = _RENEW_POS.search(text)
    notice = _RENEW_NOTICE.search(text)
    if neg:
        val = _snip(neg)
        if notice:
            val += f"（{notice.group(1)}前）"
        return {"key": "renewal", "name": "续约", "found": True, "value": val,
                "note": "", "auto_renew": False}
    if pos:
        val = _snip(pos)
        if notice:
            val += f"（{notice.group(1)}前通知）"
        return {"key": "renewal", "name": "续约", "found": True, "value": val,
                "note": "", "auto_renew": True}
    return {"key": "renewal", "name": "续约", "found": False, "value": "",
            "note": _MISSING["renewal"], "auto_renew": None}


def extract(text: str) -> dict:
    items = []

    m = _PRICE.search(text)
    items.append({"key": "price", "name": "价格", "found": bool(m),
                  "value": _snip(m) if m else "", "note": "" if m else _MISSING["price"]})

    m = _QTY_PREFIX.search(text) or _QTY_SUFFIX.search(text)
    items.append({"key": "quantity", "name": "数量", "found": bool(m),
                  "value": _snip(m) if m else "", "note": "" if m else _MISSING["quantity"]})

    m = _TERM.search(text)
    items.append({"key": "term", "name": "期限", "found": bool(m),
                  "value": _snip(m) if m else "", "note": "" if m else _MISSING["term"]})

    items.append(_renewal(text))

    m = _PAYMENT.search(text)
    items.append({"key": "payment", "name": "付款节点", "found": bool(m),
                  "value": _snip(m) if m else "", "note": "" if m else _MISSING["payment"]})

    return {
        "items": items,
        "found_count": sum(1 for i in items if i["found"]),
        "total": len(items),
        # 明确写死口径：只报"有没有"，不判高低
        "scope": "只报是否约定，不做价格高低判断；是否偏高请与报价单核对。",
    }
