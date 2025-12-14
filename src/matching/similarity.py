"""Similarity calculation functions."""

import numpy as np
from typing import Tuple


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """Calculate cosine similarity between two vectors.
    
    Cosine similarity measures the cosine of the angle between two vectors,
    returning a value between -1 and 1, where 1 indicates identical direction.
    For normalized embeddings, this typically ranges from 0 to 1.
    
    Args:
        vec1: First vector (1D numpy array).
        vec2: Second vector (1D numpy array, same length as vec1).
        
    Returns:
        Cosine similarity score in range [-1, 1] (typically [0, 1] for normalized embeddings).
        
    Raises:
        ValueError: If vectors have different lengths.
    """
    if vec1.shape != vec2.shape:
        raise ValueError(f"Vectors must have same shape, got {vec1.shape} and {vec2.shape}")
    
    # Calculate dot product
    dot_product = np.dot(vec1, vec2)
    
    # Calculate magnitudes
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    
    # Avoid division by zero
    if norm1 == 0 or norm2 == 0:
        return 0.0
    
    # Cosine similarity = dot product / (norm1 * norm2)
    similarity = dot_product / (norm1 * norm2)
    
    return float(similarity)


def semantic_similarity(
    embedding1: np.ndarray,
    embedding2: np.ndarray,
) -> float:
    """Calculate semantic similarity between two embeddings.
    
    Currently just a wrapper around cosine_similarity. In the future,
    this could include additional processing or normalization.
    
    Args:
        embedding1: First embedding vector.
        embedding2: Second embedding vector.
        
    Returns:
        Semantic similarity score (cosine similarity) in range [0, 1].
    """
    similarity = cosine_similarity(embedding1, embedding2)
    
    # For sentence transformer embeddings, cosine similarity is typically [0, 1]
    # Clip to ensure we're in this range (shouldn't be necessary, but defensive)
    return max(0.0, min(1.0, similarity))

