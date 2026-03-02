def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[tuple[int, str]]:
    """
    Split text into overlapping chunks.

    Args:
        text: Text to chunk.
        chunk_size: Maximum characters per chunk.
        overlap: Number of characters to overlap between consecutive chunks.

    Returns:
        List of (chunk_index, chunk_text) tuples.
    """
    if not text.strip():
        return []

    chunks: list[tuple[int, str]] = []
    start = 0
    idx = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append((idx, chunk))
            idx += 1
        if end >= len(text):
            break
        start = end - overlap  # step back by overlap

    return chunks
