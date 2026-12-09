"""文档导入的安全底线：抽不出字必须报错，绝不静默返回一份"很干净"的报告。

产品最危险的失败模式不是漏检，而是让用户以为没有风险——
扫描件 PDF、空文件、格式不符，都必须明确失败。
"""
from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.ingest import IngestError, extract_text  # noqa: E402

LONG = "甲方应在收到发票后三十日内付款。" * 40  # 足够长，能过 200 字门槛


class TextFileTest(unittest.TestCase):
    def setUp(self) -> None:
        # 不用 tempfile：本机沙箱不允许写 %TEMP%，改用仓库内固定目录
        self.dir = pathlib.Path(__file__).resolve().parents[1] / "data" / "tmp" / "_ingest_test"
        self.dir.mkdir(parents=True, exist_ok=True)
        for f in self.dir.glob("*"):
            f.unlink()

    def tearDown(self) -> None:
        for f in self.dir.glob("*"):
            try:
                f.unlink()
            except PermissionError:  # Windows 下偶发的文件占用
                pass

    def _write(self, name: str, text: str) -> pathlib.Path:
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_plain_text_roundtrip(self):
        p = self._write("a.txt", LONG)
        self.assertIn("三十日内付款", extract_text(p))

    def test_markdown_markup_is_stripped(self):
        p = self._write("b.md", "# 服务协议\n\n" + LONG + "\n\n**重点**：[链接](http://x.y)")
        out = extract_text(p)
        self.assertIn("服务协议", out)
        self.assertNotIn("**", out)
        self.assertNotIn("](http", out)

    def test_too_short_text_is_rejected(self):
        p = self._write("c.txt", "同意。")
        with self.assertRaises(IngestError) as ctx:
            extract_text(p)
        self.assertIn("太短", str(ctx.exception))

    def test_unsupported_extension_is_rejected(self):
        p = self._write("d.exe", LONG)
        with self.assertRaises(IngestError) as ctx:
            extract_text(p)
        self.assertIn("不支持", str(ctx.exception))

    def test_missing_file_is_rejected(self):
        with self.assertRaises(IngestError):
            extract_text(self.dir / "nope.txt")

    def test_docx_table_cells_are_extracted(self):
        """价格表、SLA 表常放在表格里，漏掉表格等于漏掉条款。"""
        docx = pytest_import_docx(self)
        doc = docx.Document()
        doc.add_paragraph(LONG)
        t = doc.add_table(rows=1, cols=2)
        t.rows[0].cells[0].text = "服务费"
        t.rows[0].cells[1].text = "每年 12 万元"
        p = self.dir / "e.docx"
        doc.save(str(p))
        out = extract_text(p)
        self.assertIn("服务费 | 每年 12 万元", out)

    def test_scanned_pdf_is_rejected_not_silently_empty(self):
        """扫描件抽不出字：必须报"可能是扫描件"，不能返回空文本。"""
        pypdf = pytest_import_pypdf(self)
        writer = pypdf.PdfWriter()
        writer.add_blank_page(width=595, height=842)  # A4 空白页，等价于纯图片页
        p = self.dir / "f.pdf"
        with open(p, "wb") as fh:
            writer.write(fh)
        with self.assertRaises(IngestError) as ctx:
            extract_text(p)
        self.assertIn("扫描件", str(ctx.exception))


def pytest_import_docx(case: unittest.TestCase):
    try:
        import docx
    except ImportError:  # pragma: no cover
        case.skipTest("未安装 python-docx")
    return docx


def pytest_import_pypdf(case: unittest.TestCase):
    try:
        import pypdf
    except ImportError:  # pragma: no cover
        case.skipTest("未安装 pypdf")
    return pypdf


if __name__ == "__main__":
    unittest.main()
