"""Match scoring logic."""

from typing import Dict

from ..extractors.date_features import compute_date_alignment
from ..extractors.entity_extractor import EntityExtractor
from ..models.market import Market
from .similarity import semantic_similarity


class MatchScorer:
    """Scores matches between Polymarket and Kalshi markets.
    
    Combines multiple signals:
    - Semantic similarity (embedding-based)
    - Entity overlap (Jaccard similarity of extracted entities)
    - Date alignment (temporal proximity of resolution dates)
    
    Uses weighted linear combination:
    final_score = 0.6 * semantic_similarity + 0.25 * entity_overlap + 0.15 * date_alignment
    
    Penalizes matches with zero entity overlap.
    """
    
    # Signal weights
    SEMANTIC_WEIGHT = 0.6
    ENTITY_WEIGHT = 0.25
    DATE_WEIGHT = 0.15
    
    # Penalty for zero entity overlap
    ZERO_ENTITY_PENALTY = 0.2
    
    def __init__(self, entity_extractor: EntityExtractor = None):
        """Initialize match scorer.
        
        Args:
            entity_extractor: Entity extractor instance. Creates new one if None.
        """
        self.entity_extractor = entity_extractor or EntityExtractor()
    
    def score_match(
        self,
        polymarket_market: Market,
        kalshi_market: Market,
    ) -> Dict[str, float]:
        """Score a potential match between two markets.
        
        Calculates semantic similarity, entity overlap, and date alignment,
        then combines them using weighted linear combination.
        
        Args:
            polymarket_market: Polymarket market object.
            kalshi_market: Kalshi market object.
            
        Returns:
            Dictionary with signal scores:
            - 'semantic_similarity': float in [0, 1]
            - 'entity_overlap_score': float in [0, 1]
            - 'date_alignment_score': float in [0, 1]
            - 'score': float in [0, 1] (weighted combination)
        """
        # Ensure both markets have embeddings
        if polymarket_market.embedding is None:
            raise ValueError(f"Polymarket market {polymarket_market.market_id} missing embedding")
        if kalshi_market.embedding is None:
            raise ValueError(f"Kalshi market {kalshi_market.market_id} missing embedding")
        
        # Calculate semantic similarity
        semantic_sim = semantic_similarity(
            polymarket_market.embedding,
            kalshi_market.embedding,
        )
        
        # Extract entities if not already extracted
        if polymarket_market.entities is None:
            polymarket_market.entities = self.entity_extractor.extract_entities(polymarket_market)
        if kalshi_market.entities is None:
            kalshi_market.entities = self.entity_extractor.extract_entities(kalshi_market)
        
        # Calculate entity overlap
        entity_overlap = self.entity_extractor.entity_overlap_score(
            polymarket_market.entities,
            kalshi_market.entities,
        )
        
        # Calculate date alignment
        _, date_alignment = compute_date_alignment(polymarket_market, kalshi_market)
        
        # Weighted linear combination
        weighted_score = (
            self.SEMANTIC_WEIGHT * semantic_sim +
            self.ENTITY_WEIGHT * entity_overlap +
            self.DATE_WEIGHT * date_alignment
        )
        
        # Apply penalty for zero entity overlap
        if entity_overlap == 0.0:
            weighted_score = max(0.0, weighted_score - self.ZERO_ENTITY_PENALTY)
        
        # Ensure score is in valid range
        final_score = max(0.0, min(1.0, weighted_score))
        
        return {
            "semantic_similarity": semantic_sim,
            "entity_overlap_score": entity_overlap,
            "date_alignment_score": date_alignment,
            "score": final_score,
        }
