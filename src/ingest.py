"""文档导入：把 .txt / .md / .docx / 文本型 PDF 统一抽成纯文本。

产品定义（docs/01 §5）承诺「支持粘贴文本或上传 .docx / 文本型 PDF（扫描件暂不支持）」，
这里是那条承诺的落地。扫描件 PDF 抽不出字，必须**明确报错**而不是悄悄返回空报告——
静默返回「未命中风险」是最危险的失败模式（用户会以为合同很干净）。
"""
from pathlib import Path

from .textnorm import strip_markup

SUPPORTED = {".txt", ".md", ".text", ".docx", ".pdf"}


class IngestError(Exception):
    """抽取失败，message 直接展示给用户。"""


def _from_docx(path: Path) -> str:
    try:
        import docx  # python-docx
    except ImportError as e:  # pragma: no cover
        raise IngestError("缺少 python-docx，无法解析 .docx（pip install python-docx）") from e

    doc = docx.Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    # 表格里的条款很常见（价格表、SLA 表、子处理方清单），必须一并抽出来
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(p for p in parts if p.strip())


def _from_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover
        raise IngestError("缺少 pypdf，无法解析 .pdf（pip install pypdf）") from e

    try:
        reader = PdfReader(str(path))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as e:
        raise IngestError(f"PDF 解析失败：{e}") from e

    text = "\n".join(pages).strip()
    if len(text) < 200:
        raise IngestError(
            "这份 PDF 几乎抽不出文字，可能是扫描件或图片版。"
            "请提供可复制文字的 PDF，或先做 OCR 后再上传。"
        )
    return text


def extract_text(path: str | Path) -> str:
    """按扩展名抽取纯文本；不支持的格式抛 IngestError。"""
    p = Path(path)
    if not p.exists():
        raise IngestError(f"文件不存在：{p.name}")
    suffix = p.suffix.lower()
    if suffix not in SUPPORTED:
        raise IngestError(f"不支持的文件格式 {suffix or '（无扩展名）'}，支持 .txt/.md/.docx/.pdf")

    if suffix in {".txt", ".md", ".text"}:
        text = p.read_text(encoding="utf-8", errors="replace")
    elif suffix == ".docx":
        text = _from_docx(p)
    else:
        text = _from_pdf(p)

    text = _normalize(text)
    if len(text.strip()) < 200:
        raise IngestError("抽出的正文太短（< 200 字），请确认文件里确实是合同正文。")
    return text


def _normalize(text: str) -> str:
    """统一换行与空白，并洗掉网页来源残留的 Markdown 标记。

    合同文本常从网页复制而来，带着 `**粗体**`、`## 标题`。这些符号会进入引用片段，
    让用户觉得"抓出来的是乱码"，也会干扰关键词匹配的边界，所以在入口统一清理。
    """
    text = strip_markup(text)
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    # 折叠 3 行以上的空行，保留段落结构
    lines = [ln.rstrip() for ln in text.split("\n")]
    out, blank = [], 0
    for ln in lines:
        if not ln.strip():
            blank += 1
            if blank > 2:
                continue
        else:
            blank = 0
        out.append(ln)
    return "\n".join(out).strip()
