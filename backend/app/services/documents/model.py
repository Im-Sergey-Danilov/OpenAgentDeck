"""
In-memory representation of editable documents: text (markdown), sheet (cell grid) and slides (outline).
"""
from dataclasses import dataclass

KIND_FORMATS = {
    "text": ("docx", "odt", "pdf", "md", "html"),
    "sheet": ("xlsx", "ods", "csv"),
    "slides": ("pptx", "odp", "pdf"),
}

FORMAT_KIND = {"docx": "text", "odt": "text", "md": "text", "html": "text", "xlsx": "sheet", "ods": "sheet",
               "csv": "sheet", "pptx": "slides", "odp": "slides"}


@dataclass
class DocumentContent:
    kind: str
    data: dict

    @staticmethod
    def empty(kind: str) -> "DocumentContent":
        if kind == "sheet":
            return DocumentContent(kind, {"sheets": [{"name": "Sheet1", "rows": [[""]]}]})
        if kind == "slides":
            return DocumentContent(kind, {"slides": [{"title": "", "bullets": [], "notes": ""}]})
        return DocumentContent(kind, {"markdown": ""})

    @staticmethod
    def normalise(kind: str, data: dict) -> dict:
        if kind == "text":
            return {"markdown": str(data.get("markdown", ""))}
        if kind == "sheet":
            sheets = data.get("sheets") or []
            return {"sheets": [{"name": str(s.get("name") or f"Sheet{i + 1}"),
                                "rows": [[("" if c is None else str(c)) for c in row] for row in s.get("rows") or [[]]]}
                               for i, s in enumerate(sheets)] or DocumentContent.empty("sheet").data["sheets"]}
        if kind == "slides":
            return {"slides": [{"title": str(s.get("title", "")), "bullets": [str(b) for b in s.get("bullets") or []],
                                "notes": str(s.get("notes", ""))} for s in data.get("slides") or []]}
        raise ValueError(f"Unknown document kind {kind}")

    def as_text(self) -> str:
        if self.kind == "text":
            return self.data["markdown"]
        if self.kind == "sheet":
            parts = []
            for sheet in self.data["sheets"]:
                parts.append(f"## Sheet: {sheet['name']}")
                parts += [" | ".join(row) for row in sheet["rows"]]
            return "\n".join(parts)
        return "\n\n".join(
            f"## Slide {i + 1}: {s['title']}\n" + "\n".join(f"- {b}" for b in s["bullets"])
            + (f"\nNotes: {s['notes']}" if s["notes"] else "")
            for i, s in enumerate(self.data["slides"])
        )
