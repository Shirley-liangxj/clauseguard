"""文本规整：把从网页/PDF 转来的合同文本洗成可读、可引用的样子。

来源文本里常混着 Markdown 痕迹（`**粗体**`、`## 标题`）和零散的空白，
直接展示给用户会显得"抓出来的是乱码"。这里只做安全的清理：

- 去掉 `**…**` 的粗体标记（保留文字本身，法律文本里不能丢字）
- 把 `[文字](链接)` 还原成 `文字`：网页粘贴来的合同常带链接，留着会让证据引文变成 `](http...` 噪音
- 去掉行首的 `#` 标题符号
- 压缩多余空行与行尾空白
- 不合并段落、不删标点、不改大小写
"""
import re

_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
_LINK = re.compile(r"!?\[([^\]\n]*)\]\((?:[^()\n]*)\)")
_HEADING = re.compile(r"(?m)^[ \t]*#{1,6}[ \t]*")
_TRAIL = re.compile(r"[ \t]+\n")
_BLANKS = re.compile(r"\n{3,}")


def strip_markup(text: str) -> str:
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = _BOLD.sub(r"\1", t)
    t = _LINK.sub(r"\1", t)
    t = _HEADING.sub("", t)
    t = _TRAIL.sub("\n", t)
    t = _BLANKS.sub("\n\n", t)
    return t.strip()
