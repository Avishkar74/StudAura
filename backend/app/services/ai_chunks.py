"""Split a note into passages for embedding. Pure functions."""

from app.services.notes import plain_text_lines

CHUNK_CHARS = 600  # a few paragraphs: small enough to be specific, big enough to keep context
MAX_PIECE_CHARS = 900


def _pieces(line: str) -> list[str]:
    """A very long line, split on word boundaries."""
    out: list[str] = []
    current = ""
    for word in line.split():
        if current and len(current) + 1 + len(word) > MAX_PIECE_CHARS:
            out.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    return [*out, current] if current else out


def chunk_note(note_html: str) -> list[str]:
    """Paragraph-aligned chunks of the note's text; empty when the note has no text."""
    chunks: list[str] = []
    current = ""
    for line in plain_text_lines(note_html):
        for piece in _pieces(line):
            if current and len(current) + 1 + len(piece) > CHUNK_CHARS:
                chunks.append(current)
                current = piece
            else:
                current = f"{current}\n{piece}".strip()
    if current:
        chunks.append(current)
    return chunks
