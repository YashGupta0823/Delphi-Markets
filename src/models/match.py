"""Data models for match results."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .market import Market


@dataclass
class MatchResult:
    """Represents a matched pair of markets from Polymarket and Kalshi.
    
    Contains the match identification, confidence score, signal breakdown,
    and human-readable explanation.
    """
    
    polymarket_condition_id: str
    """Polymarket condition ID."""
    
    kalshi_market_id: str
    """Kalshi market ID."""
    
    confidence: float
    """Confidence score in range [0.0, 1.0]."""
    
    signals: Dict[str, float] = field(default_factory=dict)
    """Individual signal scores that contributed to the match.
    
    Keys are signal names (e.g., 'semantic_similarity', 'temporal_proximity'),
    values are scores in [0.0, 1.0].
    """
    
    matching_features: Dict[str, Any] = field(default_factory=dict)
    """Structured matching features extracted during matching.
    
    Contains detailed information like:
    - 'shared_entities': List[str] of overlapping entity names
    - 'polymarket_entities': List[str] of entities from Polymarket market
    - 'kalshi_entities': List[str] of entities from Kalshi market
    """
    
    annotations: Dict[str, Any] = field(default_factory=dict)
    """Metadata annotations (not used as filters, stored for reference).
    
    Contains:
    - 'polymarket_category': Optional[str]
    - 'kalshi_category': Optional[str]
    - 'polymarket_close_time': Optional[str] (ISO format)
    - 'kalshi_close_time': Optional[str] (ISO format)
    - 'event_type': Optional[str] (from Kalshi event_ticker or Polymarket category)
    """
    
    date_diff_days: Optional[int] = None
    """Absolute difference in resolution dates (days), if both dates available."""
    
    is_ambiguous: bool = False
    """Whether this match is ambiguous (multiple close-confidence candidates)."""
    
    competing_kalshi_ids: Optional[List[str]] = None
    """List of competing Kalshi market IDs if match is ambiguous."""
    
    explanation: str = ""
    """Human-readable explanation of why these markets matched."""
    
    # Optional: Store full market objects for detailed analysis
    polymarket_market: Optional[Market] = None
    """Polymarket Market object (optional, for detailed analysis)."""
    
    kalshi_market: Optional[Market] = None
    """Kalshi Market object (optional, for detailed analysis)."""
    
    def to_dict(self, include_markets: bool = False) -> Dict:
        """Convert match result to dictionary for JSON serialization.
        
        Args:
            include_markets: If True, include full market objects.
                           If False, only include market IDs.
        
        Returns:
            Dictionary representation suitable for JSON output.
        """
        result = {
            "polymarket_condition_id": self.polymarket_condition_id,
            "kalshi_market_id": self.kalshi_market_id,
            "confidence": self.confidence,
            "signals": self.signals,
            "explanation": self.explanation,
            "matching_features": self.matching_features,
            "annotations": self.annotations,
            "is_ambiguous": self.is_ambiguous,
        }
        
        if self.date_diff_days is not None:
            result["date_diff_days"] = self.date_diff_days
        
        if self.competing_kalshi_ids:
            result["competing_kalshi_ids"] = self.competing_kalshi_ids
        
        if include_markets and self.polymarket_market and self.kalshi_market:
            result["polymarket_market"] = {
                "title": self.polymarket_market.title,
                "category": self.polymarket_market.category,
                "resolution_date": (
                    self.polymarket_market.resolution_date.isoformat()
                    if self.polymarket_market.resolution_date
                    else None
                ),
            }
            result["kalshi_market"] = {
                "title": self.kalshi_market.title,
                "category": self.kalshi_market.category,
                "resolution_date": (
                    self.kalshi_market.resolution_date.isoformat()
                    if self.kalshi_market.resolution_date
                    else None
                ),
            }
        
        return result

