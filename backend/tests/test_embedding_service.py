import math

from app.services.embedding_service import EMBEDDING_DIM, chunk_text, embed_texts


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_embeddings_have_expected_shape_and_are_normalised() -> None:
    [vector] = embed_texts(["Python backend developer"])
    assert len(vector) == EMBEDDING_DIM
    assert math.isclose(math.sqrt(sum(x * x for x in vector)), 1.0, rel_tol=1e-4)


def test_related_text_is_closer_than_unrelated_text() -> None:
    anchor, related, unrelated = embed_texts(
        [
            "Built REST APIs in Python using FastAPI",
            "Developed backend web services with Python",
            "A recipe for baking sourdough bread at home",
        ]
    )
    assert cosine(anchor, related) > cosine(anchor, unrelated) + 0.2


def test_embed_texts_empty_input_returns_empty_list() -> None:
    assert embed_texts([]) == []


def test_chunk_text_respects_max_words_and_skips_blank_lines() -> None:
    text = "one two three\n\nfour five six\nseven eight nine"
    chunks = chunk_text(text, max_words=6)
    assert chunks == ["one two three\nfour five six", "seven eight nine"]


def test_chunk_text_splits_a_single_overlong_line() -> None:
    chunks = chunk_text(" ".join(["word"] * 25), max_words=10)
    assert [len(c.split()) for c in chunks] == [10, 10, 5]


def test_chunk_text_of_empty_string_is_empty() -> None:
    assert chunk_text("  \n \n") == []
