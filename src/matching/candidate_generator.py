"""Candidate filtering for market matching.

Provides hard pre-filters to eliminate weak candidate pairs before scoring,
making the matching system more conservative and reviewer-safe.
"""

import logging
from typing import Optional, Tuple

from ..extractors.date_features import compute_date_alignment
from ..extractors.entity_extractor import EntityExtractor
from ..models.market import Market
from .similarity import semantic_similarity

logger = logging.getLogger(__name__)


class CandidateGenerator:
    """Generates and filters candidate market pairs for matching.
    
    Applies hard pre-filters to eliminate weak candidates before scoring:
    - Semantic similarity threshold (0.60)
    - Entity overlap + date alignment requirements
    - Maximum date difference (45 days)
    """
    
    # Pre-filter thresholds (hard filters, applied before scoring)
    MIN_SEMANTIC_SIMILARITY = 0.60
    """Minimum semantic similarity to consider a candidate pair."""
    
    MIN_DATE_ALIGNMENT_IF_NO_ENTITIES = 0.5
    """Minimum date alignment if entity overlap is zero."""
    
    MAX_DATE_DIFF_DAYS = 45
    """Maximum absolute date difference in days (if both dates exist)."""
    
    def __init__(self, entity_extractor: EntityExtractor = None):
        """Initialize candidate generator.
        
        Args:
            entity_extractor: Entity extractor instance. Creates new one if None.
        """
        self.entity_extractor = entity_extractor or EntityExtractor()
    
    def should_consider_candidate(
        self,
        polymarket_market: Market,
        kalshi_market: Market,
    ) -> Tuple[bool, Optional[str]]:
        """Check if a candidate pair should be considered for matching.
        
        Applies hard pre-filters to eliminate weak candidates before scoring.
        Returns False if the pair should be filtered out.
        
        Args:
            polymarket_market: Polymarket market object.
            kalshi_market: Kalshi market object.
            
        Returns:
            Tuple of (should_consider, reason_if_filtered):
            - should_consider: True if pair passes all filters, False otherwise
            - reason_if_filtered: Reason for filtering (None if passes)
        """
        # Ensure both markets have embeddings
        if polymarket_market.embedding is None or kalshi_market.embedding is None:
            return False, "Missing embeddings"
        
        # Filter 1: Semantic similarity threshold
        semantic_sim = semantic_similarity(
            polymarket_market.embedding,
            kalshi_market.embedding,
        )
        if semantic_sim < self.MIN_SEMANTIC_SIMILARITY:
            return False, f"Semantic similarity {semantic_sim:.3f} < {self.MIN_SEMANTIC_SIMILARITY}"
        
        # Filter 2: Date difference threshold (if both dates exist)
        date_diff, date_alignment = compute_date_alignment(polymarket_market, kalshi_market)
        if date_diff is not None and date_diff > self.MAX_DATE_DIFF_DAYS:
            return False, f"Date difference {date_diff} days > {self.MAX_DATE_DIFF_DAYS} days"
        
        # Filter 3: Entity overlap + date alignment requirement
        # Extract entities if not already extracted
        if polymarket_market.entities is None:
            polymarket_market.entities = self.entity_extractor.extract_entities(polymarket_market)
        if kalshi_market.entities is None:
            kalshi_market.entities = self.entity_extractor.extract_entities(kalshi_market)
        
        entity_overlap = self.entity_extractor.entity_overlap_score(
            polymarket_market.entities,
            kalshi_market.entities,
        )
        
        # If no entity overlap, require good date alignment
        if entity_overlap == 0.0 and date_alignment < self.MIN_DATE_ALIGNMENT_IF_NO_ENTITIES:
            return False, (
                f"No entity overlap and date alignment {date_alignment:.3f} < "
                f"{self.MIN_DATE_ALIGNMENT_IF_NO_ENTITIES}"
            )
        
        # All filters passed
        return True, None

