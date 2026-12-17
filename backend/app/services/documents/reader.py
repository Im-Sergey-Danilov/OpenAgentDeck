"""
Reads uploaded files: extracts plain text for the model and imports office files into editable documents.
"""
import csv
import email
import email.policy
import io
import re
import zipfile
from html import unescape
from xml.etree import ElementTree

from app.services.documents.model import DocumentContent
from app.services.documents.office_converter import office_converter

TEXT_EXTENSIONS = {"txt", "md", "markdown", "json", "yaml", "yml", "xml", "log", "ini", "toml", "py", "js", "ts",
                   "java", "c", "cpp", "h", "cs", "go", "rs", "rb", "php", "sh", "sql", "css", "tex", "srt", "vtt"}
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
CONVERTIBLE = {"doc": "docx", "rtf": "docx", "wpd": "docx", "xls": "xlsx", "ppt": "pptx", "odg": "pdf", "pages": "docx",
               "key": "pptx", "numbers": "xlsx", "vsd": "pdf", "pub": "pdf"}


class DocumentReader:
    @staticmethod
    def extension(filename: str) -> str:
        return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    def is_image(self, filename: str) -> bool:
        return self.extension(filename) in IMAGE_EXTENSIONS

    async def extract_text(self, filename: str, data: bytes) -> str:
        ext = self.extension(filename)
        if ext in IMAGE_EXTENSIONS:
            return ""
        try:
            imported = await self.to_document(filename, data)
            if imported:
                return imported.as_text()
            if ext == "pdf":
                return self._pdf(data)
            if ext in ("html", "htm"):
                return self._html(data.decode(errors="replace"))
            if ext in ("eml", "msg"):
                return self._email(data)
            if ext in CONVERTIBLE and office_converter.available():
                converted_ext = CONVERTIBLE[ext]
                converted = await office_converter.convert(data, ext, converted_ext)
                return await self.extract_text(f"file.{converted_ext}", converted)
            if ext in TEXT_EXTENSIONS or self._looks_textual(data):
                return data.decode("utf-8", errors="replace")
        except Exception as exc:
            return f"[Could not read {filename}: {exc}]"
        return f"[Binary file {filename}; content not readable]"

    async def to_document(self, filename: str, data: bytes) -> DocumentContent | None:
        ext = self.extension(filename)
        if ext == "docx":
            return DocumentContent("text", {"markdown": self._docx(data)})
        if ext in ("md", "markdown", "txt"):
            return DocumentContent("text", {"markdown": data.decode("utf-8", errors="replace")})
        if ext == "xlsx":
            return DocumentContent("sheet", {"sheets": self._xlsx(data)})
        if ext == "csv":
            rows = list(csv.reader(io.StringIO(data.decode("utf-8", errors="replace"))))
            return DocumentContent("sheet", {"sheets": [{"name": "Sheet1", "rows": rows or [[""]]}]})
        if ext == "pptx":
            return DocumentContent("slides", {"slides": self._pptx(data)})
        if ext in ("odt", "ods", "odp", "doc", "rtf", "xls", "ppt") and office_converter.available():
            target = {"odt": "docx", "doc": "docx", "rtf": "docx", "ods": "xlsx", "xls": "xlsx",
                      "odp": "pptx", "ppt": "pptx"}[ext]
            return await self.to_document(f"file.{target}", await office_converter.convert(data, ext, target))
        if ext in ("odt", "ods", "odp"):
            return DocumentContent("text", {"markdown": self._odf_text(data)})
        return None

    @staticmethod
    def _looks_textual(data: bytes) -> bool:
        sample = data[:4096]
        return b"\x00" not in sample and len(sample) > 0

    @staticmethod
    def _docx(data: bytes) -> str:
        import docx
        document = docx.Document(io.BytesIO(data))
        lines: list[str] = []
        body = document.element.body
        for child in body.iterchildren():
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                paragraph = docx.text.paragraph.Paragraph(child, document)
                text = paragraph.text.strip()
                style = (paragraph.style.name or "").lower() if paragraph.style else ""
                if not text:
                    continue
                if style.startswith("heading"):
                    level = re.sub(r"\D", "", style) or "1"
                    lines.append("#" * min(int(level), 6) + " " + text)
                elif style == "title":
                    lines.append("# " + text)
                elif "list" in style:
                    item = ("1. " if "number" in style else "- ") + text
                    if lines and re.match(r"^(- |1\. )", lines[-1].rsplit("\n", 1)[-1]):
                        lines[-1] += "\n" + item
                    else:
                        lines.append(item)
                else:
                    lines.append(text)
            elif tag == "tbl":
                table = docx.table.Table(child, document)
                rows = [[cell.text.strip().replace("|", "\\|") for cell in row.cells] for row in table.rows]
                if rows:
                    table_lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
                    table_lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
                    lines.append("\n".join(table_lines))
        return "\n\n".join(lines)

    @staticmethod
    def _xlsx(data: bytes) -> list[dict]:
        import openpyxl
        workbook = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        sheets = []
        for ws in workbook.worksheets:
            rows = [["" if v is None else str(v) for v in row] for row in ws.iter_rows(values_only=True, max_row=5000)]
            while rows and not any(rows[-1]):
                rows.pop()
            sheets.append({"name": ws.title, "rows": rows or [[""]]})
        return sheets

    @staticmethod
    def _pptx(data: bytes) -> list[dict]:
        from pptx import Presentation
        slides = []
        for slide in Presentation(io.BytesIO(data)).slides:
            title = slide.shapes.title.text_frame.text if slide.shapes.title is not None else ""
            bullets = []
            for shape in slide.shapes:
                if shape == slide.shapes.title or not shape.has_text_frame:
                    continue
                bullets += [p.text for p in shape.text_frame.paragraphs if p.text.strip()]
            notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
            slides.append({"title": title, "bullets": bullets, "notes": notes})
        return slides

    @staticmethod
    def _pdf(data: bytes) -> str:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(f"[Page {i + 1}]\n{page.extract_text() or ''}" for i, page in enumerate(reader.pages))

    @staticmethod
    def _html(html: str) -> str:
        html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
        html = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h[1-6]>|</li>|</tr>", "\n", html)
        text = unescape(re.sub(r"<[^>]+>", " ", html))
        return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()

    def _email(self, data: bytes) -> str:
        message = email.message_from_bytes(data, policy=email.policy.default)
        body = message.get_body(preferencelist=("plain", "html"))
        content = body.get_content() if body else ""
        if body and body.get_content_type() == "text/html":
            content = self._html(content)
        headers = "\n".join(f"{h}: {message.get(h, '')}" for h in ("From", "To", "Cc", "Date", "Subject"))
        return f"{headers}\n\n{content}"

    @staticmethod
    def _odf_text(data: bytes) -> str:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            root = ElementTree.fromstring(archive.read("content.xml"))
        paragraphs = []
        for element in root.iter():
            if element.tag.rsplit("}", 1)[-1] in ("p", "h"):
                text = "".join(element.itertext()).strip()
                if text:
                    paragraphs.append(text)
        return "\n\n".join(paragraphs)


document_reader = DocumentReader()
