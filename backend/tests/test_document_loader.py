from app.document_loader import chunk_pages, clean_text


def test_clean_text_normalizes_whitespace():
    assert clean_text("hello   world\n\n\nnext") == "hello world\n\nnext"


def test_chunk_pages_overlaps_and_reports_page():
    pages = [{"text": "A" * 200, "page": 3}]
    chunks = chunk_pages(pages, chunk_size=100, overlap=20)
    assert len(chunks) >= 2
    assert all(chunk["page"] == 3 for chunk in chunks)
    assert all(len(chunk["text"]) >= 40 for chunk in chunks)
