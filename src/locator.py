"""给每条发现标一个「大概在哪一条」。

不追求精准：合同文本里条款编号形式很多（第5条/5.2/§3/意大利式 5.2.1），
这里只回「离命中位置最近的、在它前面的那个编号」，再带上字符偏移，供人工回原文核对。
页码需要 PDF 解析，.txt/.docx 没有可靠页码，所以不编页码——宁可少给，不能给错。
"""
from __future__ import annotations

import re

_CN_NUM = "一二三四五六七八九十百零〇两"

# 顺序重要：先认「第X条第Y款」，再认 5.2.1 这种数字编号，最后才认 §3
_PATTERNS = [
    re.compile(rf"第\s*[{_CN_NUM}\d]+\s*条(?:\s*第\s*[{_CN_NUM}\d]+\s*款)?"),
    re.compile(r"\b\d{1,2}(?:\.\d{1,2}){1,2}\b"),
    re.compile(r"§\s*\d+(?:\.\d+)*"),
]

_WINDOW = 4000  # 往前看这么多字符，够覆盖一个大章节


def locate(text: str, offset: int) -> dict:
    """返回 {"clause": "第5.2条" 或 "", "offset": 1234}。找不到编号时 clause 为空。"""
    if not text or offset <= 0:
        return {"clause": "", "offset": max(offset, 0)}
    head = text[max(0, offset - _WINDOW):offset]
    best = None
    best_pos = -1
    for pat in _PATTERNS:
        for m in pat.finditer(head):
            if m.start() > best_pos:
                best_pos, best = m.start(), m.group(0).strip()
    if not best:
        return {"clause": "", "offset": offset}
    # 归一化空白，避免「第 5 条 第 2 款」在界面上断行
    clause = re.sub(r"\s+", " ", best)
    return {"clause": clause, "offset": offset}
