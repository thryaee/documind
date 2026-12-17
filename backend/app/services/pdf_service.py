"""PDF extraction and chunking using PyMuPDF."""

from app.core.config import settings


def extract_pages(file_path: str) -> list[tuple[int, str]]:
    """Return [(page_number, text)] with 1-based page numbers."""
    import fitz  # PyMuPDF

    pages: list[tuple[int, str]] = []
    with fitz.open(file_path) as doc:
        if doc.is_encrypted:
            raise ValueError("Password protected PDFs are not supported")
        if doc.page_count == 0:
            raise ValueError("PDF contains no pages")
        for index, page in enumerate(doc):
            text = page.get_text("text") or ""
            text = " ".join(text.split())
            pages.append((index + 1, text))
    if not any(text for _, text in pages):
        raise ValueError("No extractable text found in PDF (scanned images are not supported)")
    return pages


def _chunk_single(text: str) -> list[str]:
    size = max(100, settings.CHUNK_SIZE)
    overlap = max(0, min(settings.CHUNK_OVERLAP, size // 2))
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        piece = words[start : start + size]
        if piece:
            chunks.append(" ".join(piece))
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


def build_chunks(pages: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """Return [(page_number, chunk_index_within_page, chunk_text)]."""
    result: list[tuple[int, int, str]] = []
    for page_number, text in pages:
        for index, chunk in enumerate(_chunk_single(text)):
            result.append((page_number, index, chunk))
    return result
