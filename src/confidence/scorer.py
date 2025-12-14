"""Confidence scoring for match results."""

from typing import Dict


class ConfidenceScorer:
    """Calculates confidence scores for matches.
    
    MVP implementation: confidence = score (no adjustments).
    """
    
    def calculate_confidence(self, signals: Dict[str, float]) -> float:
        """Calculate confidence score from signal scores.
        
        MVP implementation: confidence equals the match score.
        In future versions, this will apply penalties and adjustments.
        
        Args:
            signals: Dictionary of signal scores (must include 'score' key).
            
        Returns:
            Confidence score in range [0.0, 1.0].
        """
        score = signals.get("score", 0.0)
        
        # MVP: confidence = score (no adjustments)
        # Clip to ensure valid range
        return max(0.0, min(1.0, score))

