"""
Splits extracted document text into overlapping chunks along paragraph and sentence boundaries.
"""
import re


class Chunker:
    def __init__(self, size: int = 1500, overlap: int = 200):
        self.size = max(200, size)
        self.overlap = max(0, min(overlap, self.size // 2))

    def _pieces(self, text: str) -> list[str]:
        pieces: list[str] = []
        for paragraph in re.split(r"\n\s*\n", text):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            if len(paragraph) <= self.size:
                pieces.append(paragraph)
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
                while len(sentence) > self.size:
                    pieces.append(sentence[: self.size])
                    sentence = sentence[self.size:]
                if sentence:
                    pieces.append(sentence)
        return pieces

    def split(self, text: str) -> list[str]:
        chunks: list[str] = []
        current = ""
        for piece in self._pieces(text):
            if current and len(current) + len(piece) + 2 > self.size:
                chunks.append(current)
                tail = current[-self.overlap:] if self.overlap else ""
                current = (tail.split(" ", 1)[-1] + "\n\n" if tail else "") + piece
            else:
                current = f"{current}\n\n{piece}" if current else piece
        if current.strip():
            chunks.append(current)
        return chunks
