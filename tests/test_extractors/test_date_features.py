"""Tests for date feature extraction."""

from datetime import datetime, timedelta

import pytest

from src.extractors.date_features import compute_date_alignment
from src.models.market import Market


def test_date_alignment_same_day():
    """Test date alignment for same resolution date."""
    date = datetime(2024, 11, 5, 0, 0, 0)
    
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=date,
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=date,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff == 0
    assert abs(alignment - 1.0) < 0.001


def test_date_alignment_3_days():
    """Test date alignment for 3 days apart (should be 1.0)."""
    date1 = datetime(2024, 11, 5, 0, 0, 0)
    date2 = datetime(2024, 11, 8, 0, 0, 0)
    
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=date1,
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=date2,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff == 3
    assert abs(alignment - 1.0) < 0.001


def test_date_alignment_15_days():
    """Test date alignment for 15 days apart (should decay linearly)."""
    date1 = datetime(2024, 11, 5, 0, 0, 0)
    date2 = datetime(2024, 11, 20, 0, 0, 0)
    
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=date1,
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=date2,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff == 15
    # At 15 days: 1.0 - ((15 - 3) / 27.0) = 1.0 - (12/27) = 1.0 - 0.444 = 0.556
    expected = 1.0 - ((15 - 3) / 27.0)
    assert abs(alignment - expected) < 0.001


def test_date_alignment_30_days():
    """Test date alignment for exactly 30 days apart (should be 0.0)."""
    date1 = datetime(2024, 11, 5, 0, 0, 0)
    date2 = datetime(2024, 12, 5, 0, 0, 0)
    
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=date1,
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=date2,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff == 30
    assert abs(alignment - 0.0) < 0.001


def test_date_alignment_over_30_days():
    """Test date alignment for >30 days apart (should be 0.0)."""
    date1 = datetime(2024, 11, 5, 0, 0, 0)
    date2 = datetime(2025, 1, 5, 0, 0, 0)
    
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=date1,
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=date2,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff > 30
    assert alignment == 0.0


def test_date_alignment_missing_date():
    """Test date alignment when one date is missing."""
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=datetime(2024, 11, 5, 0, 0, 0),
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=None,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff is None
    assert alignment == 0.0


def test_date_alignment_both_missing():
    """Test date alignment when both dates are missing."""
    market1 = Market(
        platform="polymarket",
        market_id="test-1",
        title="Test market 1",
        resolution_date=None,
    )
    
    market2 = Market(
        platform="kalshi",
        market_id="test-2",
        title="Test market 2",
        resolution_date=None,
    )
    
    date_diff, alignment = compute_date_alignment(market1, market2)
    
    assert date_diff is None
    assert alignment == 0.0





