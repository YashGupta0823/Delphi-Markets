"""Tests for candidate generator pre-filtering."""

from datetime import datetime

import pytest

from src.extractors.embedding_generator import EmbeddingGenerator
from src.matching.candidate_generator import CandidateGenerator
from src.models.market import Market


@pytest.fixture
def embedding_generator():
    """Fixture for embedding generator."""
    return EmbeddingGenerator()


@pytest.fixture
def candidate_generator():
    """Fixture for candidate generator."""
    return CandidateGenerator()


def test_filter_low_semantic_similarity(embedding_generator, candidate_generator):
    """Test that candidates with low semantic similarity are filtered out.
    
    Filter: semantic similarity < 0.60
    """
    # Create two markets with very different topics
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Will Donald Trump win the 2024 election?",
    )
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Will Bitcoin reach $100,000?",
    )
    
    # Generate embeddings
    market1.embedding = embedding_generator.generate_embedding(market1)
    market2.embedding = embedding_generator.generate_embedding(market2)
    
    # Check if candidate should be considered
    should_consider, reason = candidate_generator.should_consider_candidate(market1, market2)
    
    # Should be filtered due to low semantic similarity
    assert not should_consider
    assert "Semantic similarity" in reason
    assert "0.6" in reason  # May be "0.6" or "0.60" depending on formatting


def test_filter_no_entities_bad_date_alignment(embedding_generator, candidate_generator):
    """Test that candidates with no entity overlap and bad date alignment are filtered.
    
    Filter: entity overlap == 0 AND date alignment < 0.5
    """
    # Create markets with different topics but similar wording
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Will event A happen in 2024?",
        resolution_date=datetime(2024, 1, 1),
    )
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Will event B occur in 2025?",
        resolution_date=datetime(2025, 6, 1),  # > 45 days apart
    )
    
    # Generate embeddings
    market1.embedding = embedding_generator.generate_embedding(market1)
    market2.embedding = embedding_generator.generate_embedding(market2)
    
    # Check if candidate should be considered
    should_consider, reason = candidate_generator.should_consider_candidate(market1, market2)
    
    # Should be filtered (either due to date difference > 45 days, or no entities + bad date)
    assert not should_consider
    assert reason is not None


def test_filter_large_date_difference(embedding_generator, candidate_generator):
    """Test that candidates with large date differences are filtered.
    
    Filter: date difference > 45 days (if both dates exist)
    """
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Will event happen in January 2024?",
        resolution_date=datetime(2024, 1, 15),
    )
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Will event occur in March 2024?",
        resolution_date=datetime(2024, 3, 15),  # 60 days apart
    )
    
    # Generate embeddings
    market1.embedding = embedding_generator.generate_embedding(market1)
    market2.embedding = embedding_generator.generate_embedding(market2)
    
    # Check if candidate should be considered
    should_consider, reason = candidate_generator.should_consider_candidate(market1, market2)
    
    # Should be filtered due to date difference > 45 days
    assert not should_consider
    assert "Date difference" in reason
    assert "45" in reason


def test_pass_all_filters(embedding_generator, candidate_generator):
    """Test that good candidates pass all filters."""
    # Create similar markets with good alignment
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Will Donald Trump win the 2024 US Presidential Election?",
        resolution_date=datetime(2024, 11, 5),
    )
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Will Donald Trump be elected President in 2024?",
        resolution_date=datetime(2024, 11, 5),  # Same date
    )
    
    # Generate embeddings
    market1.embedding = embedding_generator.generate_embedding(market1)
    market2.embedding = embedding_generator.generate_embedding(market2)
    
    # Check if candidate should be considered
    should_consider, reason = candidate_generator.should_consider_candidate(market1, market2)
    
    # Should pass all filters
    assert should_consider
    assert reason is None

