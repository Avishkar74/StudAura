from app.integrations.ai.fake import fake_embedding
from app.services.ai_chunks import CHUNK_CHARS, MAX_PIECE_CHARS, chunk_note


def test_empty_note_has_no_chunks() -> None:
    assert chunk_note("<p> </p><br>") == []


def test_short_note_is_one_chunk() -> None:
    assert chunk_note("<h1>Title</h1><p>Body text.</p>") == ["Title\nBody text."]


def test_long_note_splits_on_paragraphs() -> None:
    para = "word " * 80  # 400 characters
    chunks = chunk_note(f"<p>{para}</p><p>{para}</p><p>{para}</p>")
    assert len(chunks) == 3
    assert all(len(c) <= CHUNK_CHARS for c in chunks)


def test_a_single_huge_line_is_split_on_words() -> None:
    chunks = chunk_note("<p>" + "abcdef " * 600 + "</p>")
    assert len(chunks) > 1
    assert all(len(c) <= MAX_PIECE_CHARS for c in chunks)
    assert " ".join(chunks).split() == ["abcdef"] * 600


def test_fake_embedding_is_unit_length_and_word_sensitive() -> None:
    a, b, c = (fake_embedding(t) for t in ("mutex lock", "mutex lock", "pasta recipe"))
    assert a == b
    assert abs(sum(x * x for x in a) - 1) < 1e-9
    assert sum(x * y for x, y in zip(a, c, strict=True)) == 0
