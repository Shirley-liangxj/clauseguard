"""关键词检测器：扫描合同文本，产出候选风险命中（v0.1 预筛版）。

规则库里的 `signals` 支持 `...` 通配符（匹配任意中间文字），
其余字符按字面匹配（英文大小写不敏感）。v0.1 只做关键词预筛，
精修交给 llm.refine()。

关键实现：条款定位「取上下文信号最密集的命中」。
合同的「前言/目录」里常出现孤词命中（如 Zoom 前言写「第14条涉及自动续订」，
把目录当成了条款），正文条款附近往往聚集多个相关信号。所以：
  1) 找出每个信号的所有命中位置；
  2) 对每个命中，统计 ±150 字窗口内出现了多少个不同信号，得分越高越像真条款；
  3) 平分时取靠后的位置（正文条款通常在目录之后）。
这样把引用锚到真实条款，而不是目录里的一句提示。

引用的两个质量要求（第 7 步界面验收时补的）：
  · 引用必须以真正命中的信号词为锚，向两侧扩到**完整句子**，不能从句子中间切开；
  · `matched_signals` 只报**落在本条邻近范围内**的信号，否则会出现
    「命中信号：自动续订，引用原文：税务信息披露」这种自相矛盾的卡片。
"""
import re

from .locator import locate
from .rules import RULES

_WINDOW = 150   # 判定「信号密集」的上下文半宽（字符）
_NEAR = 300     # 判定「这条信号属于本条款」的邻域半径
_SENT = re.compile(r"[^。；;!?！？\n]{0,600}?[。；;!?！？\n]")


def _signal_regex(signal: str) -> re.Pattern:
    """把含 `...` 通配符的信号编译成正则，其余字符按字面转义。"""
    parts = signal.split("...")
    return re.compile(".*?".join(re.escape(p) for p in parts), re.IGNORECASE)


_NEG_PREFIX = ("不", "无", "未", "非", "禁止", "无需")
_NEG_WINDOW = 3   # 信号前多少字内出现否定词就不算命中


def _negated(text: str, start: int) -> bool:
    """信号前紧跟否定词时不算命中。

    「不自动续约」「无需提前通知」这类句子，字面上含「自动续约」，
    但意思正好相反——不处理就会把"对我方有利的约定"报成风险
    （P-03 订单表 fixture 现场踩到：写了"不自动续约"仍报 R01）。
    """
    head = text[max(0, start - _NEG_WINDOW):start]
    return any(n in head for n in _NEG_PREFIX)


def _all_matches(text: str, signals) -> list[tuple[str, int, int]]:
    """返回每个信号的【所有】命中 (signal, start, end)。"""
    out = []
    for s in signals:
        for m in _signal_regex(s).finditer(text):
            if _negated(text, m.start()):
                continue
            out.append((s, m.start(), m.end()))
    return out


def _best_span(matches: list[tuple[str, int, int]]) -> tuple[int, int]:
    """在若干命中里挑「上下文信号最密集」的那一个，平局取靠后。"""
    best_start = best_end = best_score = -1
    for _, start, end in matches:
        lo, hi = start - _WINDOW, start + _WINDOW
        score = len({sig for sig, st, _ in matches if lo <= st <= hi})
        if score > best_score or (score == best_score and start > best_start):
            best_score, best_start, best_end = score, start, end
    return best_start, best_end


def _extract_quote(text: str, span: tuple[int, int], limit: int = 220) -> str:
    """以命中点为锚，扩到完整句子。

    旧版按固定宽度居中截断，常在句子中间切开、并串进无关的相邻条款；
    现在先定位命中所在的句子，再向下补句，直到够长或到上限。
    """
    start, end = span
    lo = max(0, start - 400)
    hi = min(len(text), end + 400)
    seg = text[lo:hi]
    off = start - lo

    bounds = [(m.start(), m.end()) for m in _SENT.finditer(seg)]
    idx = next((i for i, (a, b) in enumerate(bounds) if a <= off < b), None)
    if idx is None:  # 超长句 / 无标点，退回局部窗口
        s = max(0, off - 80)
        return re.sub(r"\s+", " ", seg[s:s + limit]).strip() + "…"

    a = bounds[idx][0]
    b = bounds[idx][1]
    while b - a < 120 and idx + 1 < len(bounds):
        idx += 1
        b = bounds[idx][1]

    quote = re.sub(r"\s+", " ", seg[a:b]).strip()
    if len(quote) > limit:
        quote = quote[:limit].rstrip("，,、 ") + "…"
    return quote


def _signals_near(matches, span: tuple[int, int]) -> list[str]:
    """只保留锚点附近的信号，避免「信号词和引用原文不在同一段」的错位。"""
    lo, hi = span[0] - _NEAR, span[1] + _NEAR
    near = {sig for sig, st, _ in matches if lo <= st <= hi}
    return sorted(near or {sig for sig, _, _ in matches})


def _extract_context(text: str, span: tuple[int, int], limit: int = 700) -> str:
    """给模型看的完整上下文（比展示用的 quote 宽）。

    展示要短（用户扫得快），判断要全（模型要看得到豁免句、但书、例外）。
    两者用不同字段，是第 6 步评测暴露「引文一短、召回就掉」之后拆开的。
    """
    start, end = span
    lo = max(0, start - 450)
    hi = min(len(text), end + 450)
    return re.sub(r"\s+", " ", text[lo:hi]).strip()[:limit]


def detect(text: str) -> list[dict]:
    findings = []
    for rule in RULES:
        matches = _all_matches(text, rule["signals"])
        if not matches:
            continue
        span = _best_span(matches)
        findings.append({
            "rule_id": rule["id"],
            "name": rule["name"],
            "severity": rule["severity"],
            "layer": rule["layer"],
            "subclass": rule["subclass"],
            "matched_signals": _signals_near(matches, span),
            "quote": _extract_quote(text, span),
            "locator": locate(text, span[0]),
            "context": _extract_context(text, span),
            "suggestion": rule["suggestion"],
        })
    return findings
