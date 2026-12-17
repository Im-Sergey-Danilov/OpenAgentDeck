"""
Renders markdown into a python-docx document: headings, paragraphs, lists, quotes, code and tables.
"""
import io

from markdown_it import MarkdownIt


class MarkdownDocxRenderer:
    def __init__(self) -> None:
        self._md = MarkdownIt("commonmark").enable("table").enable("strikethrough")

    def render(self, markdown: str, title: str | None = None) -> bytes:
        import docx
        document = docx.Document()
        if title:
            document.core_properties.title = title
        tokens = self._md.parse(markdown or "")
        list_stack: list[str] = []
        i = 0
        while i < len(tokens):
            token = tokens[i]
            kind = token.type
            if kind == "heading_open":
                paragraph = document.add_heading(level=min(int(token.tag[1]), 4))
                self._inline(paragraph, tokens[i + 1])
                i += 3
                continue
            if kind == "bullet_list_open":
                list_stack.append("List Bullet")
            elif kind == "ordered_list_open":
                list_stack.append("List Number")
            elif kind in ("bullet_list_close", "ordered_list_close"):
                list_stack.pop()
            elif kind == "paragraph_open":
                style = None
                if list_stack:
                    depth = len(list_stack)
                    style = list_stack[-1] + (f" {depth}" if depth > 1 else "")
                try:
                    paragraph = document.add_paragraph(style=style)
                except KeyError:
                    paragraph = document.add_paragraph(style=list_stack[-1] if list_stack else None)
                self._inline(paragraph, tokens[i + 1])
                i += 3
                continue
            elif kind in ("fence", "code_block"):
                paragraph = document.add_paragraph()
                run = paragraph.add_run(token.content.rstrip("\n"))
                run.font.name = "Courier New"
            elif kind == "hr":
                document.add_paragraph("―" * 20)
            elif kind == "table_open":
                i = self._table(document, tokens, i)
                continue
            i += 1
        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def _inline(paragraph, inline) -> None:
        bold = italic = strike = False
        for child in inline.children or []:
            if child.type == "strong_open":
                bold = True
            elif child.type == "strong_close":
                bold = False
            elif child.type == "em_open":
                italic = True
            elif child.type == "em_close":
                italic = False
            elif child.type == "s_open":
                strike = True
            elif child.type == "s_close":
                strike = False
            elif child.type in ("softbreak", "hardbreak"):
                paragraph.add_run().add_break()
            elif child.type in ("text", "code_inline"):
                run = paragraph.add_run(child.content)
                run.bold, run.italic, run.font.strike = bold, italic, strike
                if child.type == "code_inline":
                    run.font.name = "Courier New"

    def _table(self, document, tokens, i: int) -> int:
        rows: list[list] = []
        while tokens[i].type != "table_close":
            if tokens[i].type == "tr_open":
                rows.append([])
            elif tokens[i].type == "inline" and rows:
                rows[-1].append(tokens[i])
            i += 1
        if rows:
            columns = max(len(r) for r in rows)
            table = document.add_table(rows=len(rows), cols=columns)
            table.style = "Table Grid"
            for r, row in enumerate(rows):
                for c, inline in enumerate(row):
                    cell = table.cell(r, c).paragraphs[0]
                    self._inline(cell, inline)
                    if r == 0:
                        for run in cell.runs:
                            run.bold = True
        return i + 1


markdown_docx = MarkdownDocxRenderer()
