
"""Unit tests for SwiftPay configuration validation."""

import pytest

from scripts.config_loader import validate_config


def make_config(review_threshold, block_threshold):
    """Create a configuration dictionary for testing."""

    return {
        "risk_events": {
            "review_threshold": review_threshold,
            "block_threshold": block_threshold
        }
    }


def test_valid_config():
    config = make_config(40, 75)

    assert validate_config(config) is None


@pytest.mark.parametrize(
    "review, block",
    [
        ("40", 75),
        (40, "75"),
        (40.5, 75),
        (None, 75),
        (True, 75)
    ]
)
def test_invalid_threshold_types(review, block):

    config = make_config(review, block)

    with pytest.raises(TypeError):
        validate_config(config)


@pytest.mark.parametrize(
    "review, block",
    [
        (80, 40),
        (40, 40),
        (40, 110),
        (-1, 75)
    ]
)
def test_invalid_threshold_values(review, block):

    config = make_config(review, block)

    with pytest.raises(ValueError):
        validate_config(config)
