from unittest.mock import MagicMock

import pytest

from app.services.semantic_search import (
    semantic_search,
    is_above_similarity_threshold
)


@pytest.mark.parametrize(
    "distance, threshold, expected",
    [
        (0.10, 0.30, True),
        (0.50, 0.30, True),
        (0.70, 0.30, True),
        (0.80, 0.30, False),
        (0.95, 0.30, False),
        (0.20, 0.80, True),
        (0.30, 0.80, False),
    ]
)
def test_similarity_threshold(
    distance,
    threshold,
    expected
):
    assert is_above_similarity_threshold(
        distance,
        threshold
    ) is expected


def test_similarity_threshold_accepts_exact_boundary():
    assert is_above_similarity_threshold(
        distance=0.70,
        min_similarity=0.30
    ) is True


@pytest.mark.parametrize("threshold", [-0.1, 1.1])
def test_semantic_search_rejects_invalid_threshold(threshold):
    db = MagicMock()

    with pytest.raises(ValueError):
        semantic_search(
            db=db,
            query="office supplies",
            min_similarity=threshold,
            owner_id="test-owner"
        )

    db.query.assert_not_called()