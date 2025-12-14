"""Text processing and normalization utilities."""

import re
from typing import Optional


class TextProcessor:
    """Processes and normalizes text for matching.
    
    Provides methods to normalize market titles and descriptions
    to improve semantic matching accuracy.
    """
    
    @staticmethod
    def normalize(text: Optional[str]) -> str:
        """Normalize text for matching.
        
        Applies standard text normalization:
        - Convert to lowercase
        - Remove punctuation (keep alphanumeric and spaces)
        - Normalize whitespace (multiple spaces -> single space)
        - Strip leading/trailing whitespace
        
        Args:
            text: Input text to normalize. If None, returns empty string.
            
        Returns:
            Normalized text string.
        """
        if text is None:
            return ""
        
        # Convert to lowercase
        normalized = text.lower()
        
        # Remove punctuation, keep alphanumeric and spaces
        normalized = re.sub(r'[^\w\s]', ' ', normalized)
        
        # Normalize whitespace (multiple spaces/whitespace -> single space)
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # Strip leading/trailing whitespace
        normalized = normalized.strip()
        
        return normalized
    
    @staticmethod
    def combine_title_description(title: str, description: Optional[str] = None) -> str:
        """Combine title and description into a single text string.
        
        Useful for generating embeddings from both fields together.
        
        Args:
            title: Market title (required).
            description: Market description (optional).
            
        Returns:
            Combined text string.
        """
        if description:
            return f"{title} {description}"
        return title
    
    @staticmethod
    def normalize_market_text(market_title: str, market_description: Optional[str] = None) -> str:
        """Normalize a market's text content for matching.
        
        Convenience method that combines title and description, then normalizes.
        
        Args:
            market_title: Market title.
            market_description: Market description (optional).
            
        Returns:
            Normalized combined text.
        """
        combined = TextProcessor.combine_title_description(market_title, market_description)
        return TextProcessor.normalize(combined)

