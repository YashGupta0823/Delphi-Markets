"""Data models for prediction markets.

This module defines platform-specific market models (PolymarketMarket, KalshiMarket)
and a unified Market model for the matching pipeline.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set
import numpy as np


@dataclass
class PolymarketMarket:
    """Represents a market from Polymarket API.
    
    Polymarket uses condition-based markets with asset IDs for Yes/No outcomes.
    Each condition can have multiple assets representing different outcomes.
    """
    
    condition_id: str
    """Polymarket condition ID (e.g., '0x1234...')."""
    
    title: str
    """Market question/title."""
    
    asset_id: Optional[str] = None
    """Asset ID for the Yes outcome (if applicable)."""
    
    description: Optional[str] = None
    """Market description."""
    
    category: Optional[str] = None
    """Market category (e.g., 'Politics', 'Sports')."""
    
    outcome_yes: str = "Yes"
    """Text for the Yes outcome."""
    
    outcome_no: str = "No"
    """Text for the No outcome."""
    
    resolution_date: Optional[datetime] = None
    """Date when the market resolves."""
    
    close_date: Optional[datetime] = None
    """Date when the market closes for trading."""
    
    active: bool = True
    """Whether the market is currently active."""
    
    resolution_source: Optional[str] = None
    """Source used to determine resolution."""
    
    raw_data: Dict[str, Any] = field(default_factory=dict)
    """Original API response data for reference."""


@dataclass
class KalshiMarket:
    """Represents a market from Kalshi API.
    
    Kalshi uses event + market structure with series codes.
    Markets are organized under events.
    """
    
    market_id: str
    """Kalshi market ID."""
    
    title: str
    """Market question/title."""
    
    event_ticker: Optional[str] = None
    """Event ticker/series code."""
    
    description: Optional[str] = None
    """Market description."""
    
    category: Optional[str] = None
    """Market category."""
    
    outcome_yes: str = "Yes"
    """Text for the Yes outcome."""
    
    outcome_no: str = "No"
    """Text for the No outcome."""
    
    resolution_date: Optional[datetime] = None
    """Date when the market resolves."""
    
    close_date: Optional[datetime] = None
    """Date when the market closes for trading."""
    
    active: bool = True
    """Whether the market is currently active."""
    
    resolution_source: Optional[str] = None
    """Source used to determine resolution."""
    
    raw_data: Dict[str, Any] = field(default_factory=dict)
    """Original API response data for reference."""


@dataclass
class Market:
    """Unified market model for the matching pipeline.
    
    This model normalizes platform-specific market data into a common format
    for similarity matching and scoring.
    """
    
    platform: str
    """Source platform: 'polymarket' or 'kalshi'."""
    
    market_id: str
    """Platform-specific market identifier (conditionId for Polymarket, market_id for Kalshi)."""
    
    title: str
    """Market question/title."""
    
    description: Optional[str] = None
    """Market description."""
    
    category: Optional[str] = None
    """Market category."""
    
    outcome_yes: str = "Yes"
    """Text for the Yes outcome."""
    
    outcome_no: str = "No"
    """Text for the No outcome."""
    
    resolution_date: Optional[datetime] = None
    """Date when the market resolves."""
    
    close_date: Optional[datetime] = None
    """Date when the market closes for trading."""
    
    active: bool = True
    """Whether the market is currently active."""
    
    resolution_source: Optional[str] = None
    """Source used to determine resolution."""
    
    raw_data: Dict[str, Any] = field(default_factory=dict)
    """Original API response data for reference."""
    
    # Extracted features (populated during pipeline)
    normalized_title: Optional[str] = None
    """Normalized title text for matching."""
    
    embedding: Optional[np.ndarray] = None
    """Semantic embedding vector (generated from title + description)."""
    
    keywords: Optional[List[str]] = None
    """Extracted keywords for keyword-based matching."""
    
    entities: Optional[Set[str]] = None
    """Extracted entities (people, organizations, assets, locations)."""
    
    @classmethod
    def from_polymarket(cls, pm_market: PolymarketMarket) -> "Market":
        """Convert PolymarketMarket to unified Market model.
        
        Args:
            pm_market: Polymarket market instance.
            
        Returns:
            Unified Market instance.
        """
        return cls(
            platform="polymarket",
            market_id=pm_market.condition_id,
            title=pm_market.title,
            description=pm_market.description,
            category=pm_market.category,
            outcome_yes=pm_market.outcome_yes,
            outcome_no=pm_market.outcome_no,
            resolution_date=pm_market.resolution_date,
            close_date=pm_market.close_date,
            active=pm_market.active,
            resolution_source=pm_market.resolution_source,
            raw_data=pm_market.raw_data,
        )
    
    @classmethod
    def from_kalshi(cls, kalshi_market: KalshiMarket) -> "Market":
        """Convert KalshiMarket to unified Market model.
        
        Args:
            kalshi_market: Kalshi market instance.
            
        Returns:
            Unified Market instance.
        """
        return cls(
            platform="kalshi",
            market_id=kalshi_market.market_id,
            title=kalshi_market.title,
            description=kalshi_market.description,
            category=kalshi_market.category,
            outcome_yes=kalshi_market.outcome_yes,
            outcome_no=kalshi_market.outcome_no,
            resolution_date=kalshi_market.resolution_date,
            close_date=kalshi_market.close_date,
            active=kalshi_market.active,
            resolution_source=kalshi_market.resolution_source,
            raw_data=kalshi_market.raw_data,
        )

