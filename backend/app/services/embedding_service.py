"""Local sentence embeddings.

Uses all-MiniLM-L6-v2 (384 dimensions) running on the local machine, so no
paid API is involved. Vectors are L2-normalised, which makes cosine
similarity equal to a plain dot product.
"""

from functools import lru_cache

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384


@lru_cache(maxsize=1)
def _get_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    vectors = _get_model().encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def chunk_text(text: str, max_words: int = 120) -> list[str]:
    """Group consecutive lines into chunks of at most `max_words` words.

    MiniLM reads about 256 tokens, so embedding a whole document would
    silently ignore most of it. Line boundaries are kept because resume
    bullets and job requirements are naturally one idea per line.
    """
    chunks: list[str] = []
    current: list[str] = []
    current_words = 0

    def flush() -> None:
        nonlocal current, current_words
        if current:
            chunks.append("\n".join(current))
        current, current_words = [], 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        words = line.split()
        if len(words) > max_words:
            flush()
            for start in range(0, len(words), max_words):
                chunks.append(" ".join(words[start : start + max_words]))
            continue
        if current_words + len(words) > max_words:
            flush()
        current.append(line)
        current_words += len(words)

    flush()
    return chunks
