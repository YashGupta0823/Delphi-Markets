"""Date feature extraction for temporal alignment scoring."""

from datetime import datetime
from typing import Optional, Tuple

from ..models.market import Market


def compute_date_alignment(
    market1: Market,
    market2: Market,
) -> Tuple[Optional[int], float]:
    """Compute temporal alignment between two markets.
    
    Calculates the absolute difference in resolution dates (in days) and
    returns an alignment score based on how close the dates are.
    
    Alignment score calculation:
    - 1.0 if difference ≤ 3 days
    - Linear decay from 1.0 to 0.0 between 3 and 30 days
    - 0.0 if difference > 30 days or either date is missing
    
    Args:
        market1: First market object.
        market2: Second market object.
        
    Returns:
        Tuple of (date_diff_days, date_alignment_score):
        - date_diff_days: Absolute difference in days, or None if either date missing
        - date_alignment_score: Alignment score in range [0.0, 1.0]
    """
    date1 = market1.resolution_date
    date2 = market2.resolution_date
    
    # If either date is missing, return 0 alignment
    if date1 is None or date2 is None:
        return None, 0.0
    
    # Calculate absolute difference in days
    date_diff = abs((date1 - date2).days)
    
    # Calculate alignment score
    if date_diff <= 3:
        alignment_score = 1.0
    elif date_diff <= 30:
        # Linear decay from 1.0 at 3 days to 0.0 at 30 days
        alignment_score = 1.0 - ((date_diff - 3) / 27.0)
    else:
        alignment_score = 0.0
    
    return date_diff, alignment_score

