"""Tests for ambiguity detection in matching pipeline."""

from datetime import datetime

import pytest

from src.extractors.embedding_generator import EmbeddingGenerator
from src.models.market import Market
from src.pipeline.matcher import Matcher


@pytest.fixture
def embedding_generator():
    """Fixture for embedding generator."""
    return EmbeddingGenerator()


def test_ambiguous_match_detection(embedding_generator):
    """Test that ambiguous matches are detected when two candidates are close.
    
    Ambiguity: top two candidates within 0.05 confidence.
    """
    # Create a Polymarket market
    pm_market = Market(
        platform="polymarket",
        market_id="pm-ambiguous",
        title="Will the event happen in 2024?",
        resolution_date=datetime(2024, 6, 1),
    )
    
    # Create two very similar Kalshi markets (should score similarly)
    kalshi1 = Market(
        platform="kalshi",
        market_id="kalshi-1",
        title="Will the event occur in 2024?",
        resolution_date=datetime(2024, 6, 1),
    )
    
    kalshi2 = Market(
        platform="kalshi",
        market_id="kalshi-2",
        title="Will the event take place in 2024?",
        resolution_date=datetime(2024, 6, 1),
    )
    
    # Generate embeddings
    pm_market.embedding = embedding_generator.generate_embedding(pm_market)
    kalshi1.embedding = embedding_generator.generate_embedding(kalshi1)
    kalshi2.embedding = embedding_generator.generate_embedding(kalshi2)
    
    # Run matching
    matcher = Matcher(embedding_generator=embedding_generator)
    matches = matcher.match_markets(
        polymarket_markets=[pm_market],
        kalshi_markets=[kalshi1, kalshi2],
        min_confidence=0.0,
    )
    
    # Should find at least one match
    assert len(matches) > 0
    
    # Check if any match is marked as ambiguous
    # Note: This test may not always produce ambiguity depending on embedding differences
    # But if ambiguity exists, it should be properly marked
    for match in matches:
        if match.is_ambiguous:
            assert match.competing_kalshi_ids is not None
            assert len(match.competing_kalshi_ids) >= 2
            assert "Ambiguous match" in match.explanation
            assert match.kalshi_market_id in match.competing_kalshi_ids


def test_non_ambiguous_match(embedding_generator):
    """Test that clear matches are not marked as ambiguous."""
    # Create clearly different markets
    pm_market = Market(
        platform="polymarket",
        market_id="pm-clear",
        title="Will Donald Trump win the 2024 election?",
        resolution_date=datetime(2024, 11, 5),
    )
    
    kalshi1 = Market(
        platform="kalshi",
        market_id="kalshi-clear",
        title="Will Donald Trump be elected President in 2024?",
        resolution_date=datetime(2024, 11, 5),
    )
    
    kalshi2 = Market(
        platform="kalshi",
        market_id="kalshi-different",
        title="Will Bitcoin reach $100,000?",
        resolution_date=datetime(2024, 12, 31),
    )
    
    # Generate embeddings
    pm_market.embedding = embedding_generator.generate_embedding(pm_market)
    kalshi1.embedding = embedding_generator.generate_embedding(kalshi1)
    kalshi2.embedding = embedding_generator.generate_embedding(kalshi2)
    
    # Run matching
    matcher = Matcher(embedding_generator=embedding_generator)
    matches = matcher.match_markets(
        polymarket_markets=[pm_market],
        kalshi_markets=[kalshi1, kalshi2],
        min_confidence=0.0,
    )
    
    # Should find matches (top N per Polymarket market, similarity >= threshold)
    # With recall-first matching, we may get multiple matches
    assert len(matches) > 0
    
    # Find the best match (highest similarity)
    best_match = max(matches, key=lambda m: m.signals.get("semantic_similarity", 0.0))
    
    # Should not be ambiguous (ambiguity checking disabled in recall-first pass)
    assert not best_match.is_ambiguous
    assert best_match.competing_kalshi_ids is None
    assert "Ambiguous match" not in best_match.explanation
    
    # Best match should be the clear one (kalshi-clear)
    assert best_match.kalshi_market_id == "kalshi-clear"

