
"""Tests for document chunking configuration."""

from dataclasses import FrozenInstanceError

import pytest

from aether.modules.retrieval.chunking.config import (
    DEFAULT_CONFIG,
    ChunkingConfig,
)


def test_default_configuration():
    config = ChunkingConfig()

    assert config.max_characters == 800
    assert config.overlap_characters == 100
    assert config.max_chunks == 20_000
    assert config.max_output_characters == 10_000_000
    assert config == DEFAULT_CONFIG


def test_custom_configuration():
    config = ChunkingConfig(
        max_characters=500,
        overlap_characters=50,
        max_chunks=1000,
        max_output_characters=250_000,
    )

    assert config.max_characters == 500
    assert config.overlap_characters == 50
    assert config.max_chunks == 1000
    assert config.max_output_characters == 250_000


def test_configuration_is_immutable():
    config = ChunkingConfig()

    with pytest.raises(FrozenInstanceError):
        config.max_characters = 1000


def test_output_character_budget_is_immutable():
    config = ChunkingConfig()

    with pytest.raises(FrozenInstanceError):
        config.max_output_characters = 1000


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_characters": 0},
        {"max_characters": -1},
        {"overlap_characters": -1},
        {"overlap_characters": 800},
        {"overlap_characters": 801},
        {"max_chunks": 0},
        {"max_chunks": -1},
        {"max_output_characters": 0},
        {"max_output_characters": -1},
    ],
)
def test_invalid_configuration_values(kwargs):
    with pytest.raises(ValueError):
        ChunkingConfig(**kwargs)


@pytest.mark.parametrize(
    "field_name",
    [
        "max_characters",
        "overlap_characters",
        "max_chunks",
        "max_output_characters",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        10.5,
        "10",
        None,
    ],
)
def test_invalid_configuration_types(field_name, value):
    with pytest.raises(TypeError):
        ChunkingConfig(**{field_name: value})


def test_minimum_valid_configuration():
    config = ChunkingConfig(
        max_characters=1,
        overlap_characters=0,
        max_chunks=1,
    )

    assert config.max_characters == 1
    assert config.overlap_characters == 0
    assert config.max_chunks == 1


def test_maximum_valid_overlap():
    config = ChunkingConfig(
        max_characters=10,
        overlap_characters=9,
    )

    assert config.overlap_characters == 9


def test_zero_overlap_is_valid():
    config = ChunkingConfig(overlap_characters=0)

    assert config.overlap_characters == 0
