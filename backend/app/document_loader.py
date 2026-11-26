import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def load_document(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    pages: list[dict] = []

    if suffix == ".pdf":
        for number, page in enumerate(PdfReader(str(path)).pages, start=1):
            text = clean_text(page.extract_text() or "")
            if text:
                pages.append({"text": text, "page": number})
    elif suffix == ".docx":
        document = Document(str(path))
        text = clean_text("\n".join(p.text for p in document.paragraphs))
        if text:
            pages.append({"text": text, "page": None})
    elif suffix in {".txt", ".md"}:
        text = clean_text(path.read_text(encoding="utf-8", errors="ignore"))
        if text:
            pages.append({"text": text, "page": None})
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    return pages


def chunk_pages(pages: list[dict], chunk_size: int, overlap: int) -> list[dict]:
    chunks: list[dict] = []
    for page in pages:
        text = page["text"]
        for start in range(0, len(text), chunk_size - overlap):
            chunk = clean_text(text[start:start + chunk_size])
            if len(chunk) >= 40:
                chunks.append({"text": chunk, "page": page["page"]})
            if start + chunk_size >= len(text):
                break
    return chunks

