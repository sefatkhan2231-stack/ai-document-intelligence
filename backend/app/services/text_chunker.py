def chunk_text(
    text: str,
    tokenizer,
    chunk_size: int = 200,
    overlap: int = 30
) -> list[str]:

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be non-negative and smaller than chunk_size"
        )

    # Tokenize the complete document.
    tokenizer.backend_tokenizer.no_truncation()
    tokenizer.backend_tokenizer.no_padding()

    offsets = tokenizer.backend_tokenizer.encode(
        text,
        add_special_tokens=False
    ).offsets

    chunks = []
    start = 0

    while start < len(offsets):
        end = min(start + chunk_size, len(offsets))

        # Slice the original text, so case and punctuation are preserved.
        chunk = text[offsets[start][0]:offsets[end - 1][1]].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(offsets):
            break

        start = end - overlap

    return chunks