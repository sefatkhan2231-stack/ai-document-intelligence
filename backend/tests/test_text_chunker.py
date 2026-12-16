
import pytest

from app.services.text_chunker import chunk_text


import re
from types import SimpleNamespace


class FakeTokenizer:
    """Treats each whitespace-separated word as one token."""

    def __init__(self):
        self.backend_tokenizer = self

    def no_truncation(self):
        pass

    def no_padding(self):
        pass

    def encode(self, text, add_special_tokens=False):
        matches = list(re.finditer(r"\S+", text))

        offsets = [
            (match.start(), match.end())
            for match in matches
        ]

        return SimpleNamespace(
            ids=list(range(len(offsets))),
            offsets=offsets
        )


@pytest.fixture
def tokenizer():
    return FakeTokenizer()


def test_empty_text_returns_empty_list(tokenizer):
    assert chunk_text("", tokenizer) == []


def test_short_text_creates_one_chunk(tokenizer):
    result = chunk_text(
        "This is a short invoice.",
        tokenizer
    )

    assert len(result) == 1


def test_long_text_creates_multiple_chunks(tokenizer):
    text = " ".join(["invoice"] * 500)

    result = chunk_text(
        text,
        tokenizer,
        chunk_size=200,
        overlap=30
    )

    assert len(result) == 3


def test_chunks_have_overlap(tokenizer):
    text = " ".join(f"word{i}" for i in range(400))

    result = chunk_text(
        text,
        tokenizer,
        chunk_size=200,
        overlap=30
    )

    first_tokens = result[0].split()
    second_tokens = result[1].split()

    assert first_tokens[-30:] == second_tokens[:30]


def test_chunks_do_not_exceed_configured_token_limit(tokenizer):
    text = " ".join(["invoice"] * 500)

    result = chunk_text(
        text,
        tokenizer,
        chunk_size=200,
        overlap=30
    )

    for chunk in result:
        token_count = len(chunk.split())
        assert token_count <= 200


def test_invalid_chunk_configuration(tokenizer):
    with pytest.raises(ValueError):
        chunk_text(
            "some text",
            tokenizer,
            chunk_size=100,
            overlap=100
        )
