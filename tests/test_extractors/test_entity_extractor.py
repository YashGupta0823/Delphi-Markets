"""Tests for entity extractor."""

import pytest

from src.extractors.entity_extractor import EntityExtractor
from src.models.market import Market


def test_extract_people():
    """Test extraction of people entities."""
    extractor = EntityExtractor()
    
    market = Market(
        platform="polymarket",
        market_id="test-1",
        title="Will Donald Trump win the 2024 election?",
    )
    
    entities = extractor.extract_entities(market)
    
    assert "donald trump" in entities
    assert "trump" in entities


def test_extract_organizations():
    """Test extraction of organization entities."""
    extractor = EntityExtractor()
    
    market = Market(
        platform="polymarket",
        market_id="test-2",
        title="Will the Lakers win the NBA championship?",
    )
    
    entities = extractor.extract_entities(market)
    
    assert "lakers" in entities
    assert "nba" in entities


def test_extract_assets():
    """Test extraction of asset entities."""
    extractor = EntityExtractor()
    
    market = Market(
        platform="polymarket",
        market_id="test-3",
        title="Will Bitcoin reach $100,000 by 2024?",
    )
    
    entities = extractor.extract_entities(market)
    
    assert "bitcoin" in entities
    assert "$100000" in entities or "$100,000" in entities
    assert "2024" in entities


def test_extract_locations():
    """Test extraction of location entities."""
    extractor = EntityExtractor()
    
    market = Market(
        platform="polymarket",
        market_id="test-4",
        title="US inflation rate below 3% in Q1 2024",
    )
    
    entities = extractor.extract_entities(market)
    
    assert "us" in entities
    assert "3%" in entities
    assert "q1 2024" in entities


def test_entity_overlap_score():
    """Test Jaccard similarity calculation."""
    extractor = EntityExtractor()
    
    entities1 = {"trump", "biden", "2024"}
    entities2 = {"trump", "2024", "election"}
    
    score = extractor.entity_overlap_score(entities1, entities2)
    
    # Intersection: {trump, 2024} = 2
    # Union: {trump, biden, 2024, election} = 4
    # Jaccard = 2/4 = 0.5
    assert abs(score - 0.5) < 0.001


def test_entity_overlap_score_empty():
    """Test Jaccard similarity with empty sets."""
    extractor = EntityExtractor()
    
    score1 = extractor.entity_overlap_score(set(), set())
    assert score1 == 0.0
    
    score2 = extractor.entity_overlap_score({"trump"}, set())
    assert score2 == 0.0


def test_entity_overlap_score_perfect():
    """Test Jaccard similarity with identical sets."""
    extractor = EntityExtractor()
    
    entities = {"trump", "biden", "2024"}
    score = extractor.entity_overlap_score(entities, entities)
    
    assert abs(score - 1.0) < 0.001


def test_no_substring_matching():
    """Test that entity extraction doesn't match substrings.
    
    Verifies that "nfl" does NOT match inside "inflation",
    which was a bug with naive substring matching.
    """
    extractor = EntityExtractor()
    
    # "inflation" contains "nfl" as a substring, but should NOT match
    market = Market(
        platform="polymarket",
        market_id="test-substring",
        title="US inflation rate below 3% in Q1 2024",
        description="Consumer price index inflation data",
    )
    
    entities = extractor.extract_entities(market)
    
    # Should extract "inflation" but NOT "nfl" (substring bug)
    assert "inflation" in entities
    assert "nfl" not in entities, "Bug: 'nfl' incorrectly matched as substring of 'inflation'"
    assert "us" in entities
    assert "consumer price index" in entities  # Matches full phrase


def test_word_boundary_matching_still_works():
    """Test that legitimate entities still match correctly with word boundaries."""
    extractor = EntityExtractor()
    
    # Test various legitimate matches that should work
    market = Market(
        platform="polymarket",
        market_id="test-boundaries",
        title="NBA championship and NFL playoffs in 2024",
    )
    
    entities = extractor.extract_entities(market)
    
    # Should extract "nba" and "nfl" when they appear as separate words
    assert "nba" in entities
    assert "nfl" in entities
    assert "2024" in entities

