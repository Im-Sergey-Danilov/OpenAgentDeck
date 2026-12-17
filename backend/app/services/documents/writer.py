"""
Exports editable documents into files: docx/odt/pdf/md/html, xlsx/ods/csv and pptx/odp/pdf.
"""
import csv
import io

from markdown_it import MarkdownIt

from app.services.documents.markdown_docx import markdown_docx
from app.services.documents.model import KIND_FORMATS, DocumentContent
from app.services.documents.office_converter import office_converter

MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "odt": "application/vnd.oasis.opendocument.text",
    "pdf": "application/pdf",
    "md": "text/markdown",
    "html": "text/html",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ods": "application/vnd.oasis.opendocument.spreadsheet",
    "csv": "text/csv",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "odp": "application/vnd.oasis.opendocument.presentation",
}


class DocumentWriter:
    async def export(self, content: DocumentContent, title: str, fmt: str) -> tuple[bytes, str]:
        if fmt not in KIND_FORMATS[content.kind]:
            raise ValueError(f"A {content.kind} document cannot be exported as {fmt}")
        if content.kind == "text":
            data = await self._text(content.data["markdown"], title, fmt)
        elif content.kind == "sheet":
            data = await self._sheet(content.data["sheets"], fmt)
        else:
            data = await self._slides(content.data["slides"], title, fmt)
        return data, MIME[fmt]

    async def _text(self, markdown: str, title: str, fmt: str) -> bytes:
        if fmt == "md":
            return markdown.encode()
        if fmt == "html":
            body = MarkdownIt("commonmark").enable("table").render(markdown)
            return f"<!doctype html><meta charset='utf-8'><title>{title}</title>{body}".encode()
        docx_bytes = markdown_docx.render(markdown, title)
        return docx_bytes if fmt == "docx" else await office_converter.convert(docx_bytes, "docx", fmt)

    async def _sheet(self, sheets: list[dict], fmt: str) -> bytes:
        if fmt == "csv":
            buffer = io.StringIO()
            csv.writer(buffer).writerows(sheets[0]["rows"] if sheets else [])
            return buffer.getvalue().encode()
        import openpyxl
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        for sheet in sheets:
            ws = workbook.create_sheet(sheet["name"][:31] or "Sheet")
            for row in sheet["rows"]:
                ws.append([self._cell(v) for v in row])
        buffer = io.BytesIO()
        workbook.save(buffer)
        data = buffer.getvalue()
        return data if fmt == "xlsx" else await office_converter.convert(data, "xlsx", fmt)

    @staticmethod
    def _cell(value: str):
        if isinstance(value, str) and value.startswith("="):
            return value
        try:
            return int(value) if value.strip().lstrip("-").isdigit() else float(value)
        except (ValueError, AttributeError):
            return value

    async def _slides(self, slides: list[dict], title: str, fmt: str) -> bytes:
        from pptx import Presentation
        presentation = Presentation()
        presentation.core_properties.title = title
        for index, slide_data in enumerate(slides):
            layout = presentation.slide_layouts[0 if index == 0 and not slide_data["bullets"] else 1]
            slide = presentation.slides.add_slide(layout)
            slide.shapes.title.text = slide_data["title"]
            if len(slide.placeholders) > 1:
                body = slide.placeholders[1].text_frame
                body.clear()
                for n, bullet in enumerate(slide_data["bullets"]):
                    paragraph = body.paragraphs[0] if n == 0 else body.add_paragraph()
                    paragraph.text = bullet
            if slide_data.get("notes"):
                slide.notes_slide.notes_text_frame.text = slide_data["notes"]
        buffer = io.BytesIO()
        presentation.save(buffer)
        data = buffer.getvalue()
        return data if fmt == "pptx" else await office_converter.convert(data, "pptx", fmt)


document_writer = DocumentWriter()
