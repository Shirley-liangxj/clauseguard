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
    """信号前紧跟否定词时不算命中（**只给 R01 用**）。

    「不自动续约」「无需主动退订」字面含「自动续约」，意思正好相反，
    不处理会把"对我方有利的约定"报成风险。

    为什么不做成通用过滤：Reviewer 13:57 实测，通用化会误伤别的规则——
    `不导出数据`（R14 该报）、`不设责任上限`（R06/R14 该报）都会被"不"吞掉，
    而 `不可退款` 又因为"不可"不在 3 字窗口内而照样命中，行为不一致。
    所以只在 R01 做，其余规则靠规则本身的措辞与人工复核。
    """
    head = text[max(0, start - _NEG_WINDOW):start]
    return any(n in head for n in _NEG_PREFIX)


def _all_matches(text: str, signals) -> list[tuple[str, int, int]]:
    """返回每个信号的【所有】命中 (signal, start, end)。"""
    out = []
    for s in signals:
        for m in _signal_regex(s).finditer(text):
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


# R01 的整句级否定：「除非提前30日书面通知，否则本协议不自动续约」
# 这句话里有「除非提前」信号，但结论恰恰是"不自动续约"，规则不该报。
_R01_NEG_CLAUSE = re.compile(
    r"(?:不|无|非|不再|无需)(?:再)?\s*自动\s*(?:续约|续订|延期|展期)"
    r"|无需(?:主动)?退订|不需(?:要)?退订|取消(?:自动)?续约"
)

# 双重否定：「任何一方不终止自动续约的，视为续约」= 到期会自动续，反而是风险。
# 先认这种句式，再谈否定，否则会被"不"字一刀切掉。
_R01_POS_OVERRIDE = re.compile(r"[不未]\s*(?:终止|取消|解除)\s*(?:自动)?\s*(?:续约|续订)")


def _sentence_at(text: str, pos: int) -> tuple[int, int]:
    """取 pos 所在的句子区间（以 。；！？换行 切），用于"同句才作数"的判断。"""
    stops = "。；！？\n"
    start = max(text.rfind(ch, 0, pos) for ch in stops) + 1
    ends = [text.find(ch, pos) for ch in stops]
    ends = [e for e in ends if e != -1]
    end = min(ends) if ends else len(text)
    return start, end


def _r01_matches(text: str, matches: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
    """R01 专用：同句内判否定，且先处理"不终止自动续约"这种双重否定。

    2026-12-11 三修：
    - 原 ±200 字窗口会跨句压掉肯定句 → 改 `_sentence_at()` 同句；
    - 再加"不终止/未取消 + 自动续约"的正向豁免，否则双重否定被误杀。
    """
    out = []
    for m in matches:
        lo, hi = _sentence_at(text, m[1])
        sentence = text[lo:hi]
        if _R01_POS_OVERRIDE.search(sentence):
            out.append(m)          # 双重否定 = 实际上是自动续约，照报
            continue
        if _negated(text, m[1]):
            continue
        if _R01_NEG_CLAUSE.search(sentence):
            continue
        out.append(m)
    return out


def detect(text: str) -> list[dict]:
    findings = []
    for rule in RULES:
        matches = _all_matches(text, rule["signals"])
        if rule["id"] == "R01":
            matches = _r01_matches(text, matches)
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
