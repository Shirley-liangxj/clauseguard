"""订单表的商务要素抽取（P-03）。

只做"有没有写、原文是哪句"，**不做高低判断**——没有市场基准，
说"价格偏高"就是新造结论（Reviewer 13:57 的护栏①）。

字段固定四个：价格 / 数量 / 期限 / 续约。
每个字段给：name、found、value（原文片段）、note（没写时的提示）。
"""
import re

_PRICE = re.compile(r"(?:单价|总价|总金额|金额|价款)[^。；\n]{0,20}?(\d[\d,，]*(?:\.\d+)?\s*(?:元|万元|美元))")
_QTY = re.compile(r"(?:数量|账号|用户|席位|并发|调用|次数)[^。；\n]{0,12}?(\d[\d,，]*\s*(?:个|席|人|次|万次|并发|账户))")
_TERM = re.compile(r"(?:服务期限|许可期限|合同期限|有效期)[^。；\n]{0,12}?(\d+\s*(?:个月|月|年|日))")
_RENEW = re.compile(r"(不自动续约|不自动续订|自动续约|自动续订|自动延期)[^。；\n]{0,30}?(?:提前\s*)?(\d+\s*日)?")

_FIELDS = [
    ("price", "价格", _PRICE, "未写单价/总价——需与报价单核对后补进订单"),
    ("quantity", "数量", _QTY, "未写数量/账号数——交付范围无法核对"),
    ("term", "期限", _TERM, "未写服务期限——起算日与到期日不明"),
    ("renewal", "续约", _RENEW, "未写续约方式——到期是否自动续订不明"),
]


def extract(text: str) -> dict:
    items = []
    for key, name, pat, missing_note in _FIELDS:
        m = pat.search(text)
        if m:
            items.append({
                "key": key, "name": name, "found": True,
                "value": re.sub(r"\s+", " ", m.group(0)).strip()[:60],
                "note": "",
            })
        else:
            items.append({
                "key": key, "name": name, "found": False, "value": "", "note": missing_note,
            })
    return {
        "items": items,
        "found_count": sum(1 for i in items if i["found"]),
        "total": len(items),
        # 明确写死口径：只报"有没有"，不判高低
        "scope": "只报是否约定，不做价格高低判断；是否偏高请与报价单核对。",
    }
