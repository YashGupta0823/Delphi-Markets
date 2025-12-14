"""Entity extraction for market matching.

Deterministic, regex and keyword-based entity extraction.
Extracts entities such as people, organizations, assets, and locations.
"""

import re
from typing import List, Set

from ..models.market import Market


class EntityExtractor:
    """Extracts named entities from market text using deterministic methods.
    
    Uses regex patterns and keyword lists to identify:
    - People (e.g., Trump, Biden)
    - Organizations (e.g., Federal Reserve, NBA, Lakers)
    - Assets (e.g., Bitcoin, BTC, CPI)
    - Locations (e.g., US, United States, China)
    
    All entities are normalized (lowercased) for consistent matching.
    """
    
    # Common people names in prediction markets
    PEOPLE_KEYWORDS = {
        "trump", "donald trump", "biden", "joe biden", "harris", "kamala harris",
        "desantis", "ron desantis", "pence", "mike pence", "warren", "elizabeth warren",
    }
    
    # Organizations and institutions
    ORGANIZATIONS_KEYWORDS = {
        "federal reserve", "fed", "nba", "nfl", "mlb", "nhl",
        "lakers", "warriors", "celtics", "heat", "bucks",
        "bureau of labor statistics", "bls", "sec", "securities and exchange commission",
        "treasury", "white house", "congress", "senate", "house",
    }
    
    # Financial assets and indicators
    ASSETS_KEYWORDS = {
        "bitcoin", "btc", "ethereum", "eth", "crypto", "cryptocurrency",
        "sp500", "s&p 500", "s&p500", "spx", "dow", "dow jones",
        "nasdaq", "nyse", "cpi", "consumer price index", "inflation",
        "gdp", "unemployment", "unemployment rate",
    }
    
    # Locations
    LOCATIONS_KEYWORDS = {
        "us", "usa", "united states", "america", "american",
        "china", "chinese", "europe", "european", "uk", "united kingdom",
        "japan", "japanese", "india", "indian",
    }
    
    def __init__(self):
        """Initialize entity extractor."""
        # Compile regex patterns
        # Pattern for common currency symbols and amounts
        self.currency_pattern = re.compile(r'\$[\d,]+(?:\.\d+)?[km]?', re.IGNORECASE)
        
        # Pattern for years (4 digits, typically 20xx)
        self.year_pattern = re.compile(r'\b20\d{2}\b')
        
        # Combined keyword set for fast lookup
        self.all_keywords = (
            self.PEOPLE_KEYWORDS | self.ORGANIZATIONS_KEYWORDS |
            self.ASSETS_KEYWORDS | self.LOCATIONS_KEYWORDS
        )
        
        # Pre-compile word-boundary patterns for each keyword for efficient matching
        # This prevents substring matches (e.g., "nfl" matching inside "inflation")
        self.keyword_patterns = {}
        for keyword in self.all_keywords:
            # Use word boundaries to ensure whole-word matching
            # re.escape handles special regex characters in keywords
            pattern = r'\b' + re.escape(keyword) + r'\b'
            self.keyword_patterns[keyword] = re.compile(pattern, re.IGNORECASE)
    
    def extract_entities(self, market: Market) -> Set[str]:
        """Extract entities from a market's title and description.
        
        Args:
            market: Market object with title and optional description.
            
        Returns:
            Set of normalized entity strings (lowercased, deduplicated).
        """
        # Combine title and description
        text = market.title
        if market.description:
            text = f"{text} {market.description}"
        
        # Normalize text for matching
        text_lower = text.lower()
        
        entities = set()
        
        # Extract keyword-based entities using word-boundary-aware matching
        # This prevents substring matches (e.g., "nfl" matching inside "inflation")
        for keyword in self.all_keywords:
            pattern = self.keyword_patterns[keyword]
            if pattern.search(text_lower):
                entities.add(keyword)
        
        # Extract currency amounts (normalize as "$X" or "$Xk" format)
        for match in self.currency_pattern.finditer(text):
            amount = match.group(0).lower()
            # Normalize: $100000 -> $100k, $50,000 -> $50k
            normalized = re.sub(r',', '', amount)
            entities.add(normalized)
        
        # Extract years
        for match in self.year_pattern.finditer(text):
            entities.add(match.group(0))
        
        # Extract common patterns like "Q1 2024", "Q2 2024", etc.
        quarter_pattern = re.compile(r'\bq[1-4]\s*20\d{2}\b', re.IGNORECASE)
        for match in quarter_pattern.finditer(text):
            entities.add(match.group(0).lower())
        
        # Extract percentages
        percent_pattern = re.compile(r'\d+(?:\.\d+)?%')
        for match in percent_pattern.finditer(text):
            entities.add(match.group(0))
        
        return entities
    
    def entity_overlap_score(self, entities1: Set[str], entities2: Set[str]) -> float:
        """Calculate Jaccard similarity between two entity sets.
        
        Jaccard similarity = |intersection| / |union|
        
        Args:
            entities1: First set of entities.
            entities2: Second set of entities.
            
        Returns:
            Jaccard similarity score in range [0.0, 1.0].
        """
        if not entities1 and not entities2:
            return 0.0
        
        intersection = entities1 & entities2
        union = entities1 | entities2
        
        if not union:
            return 0.0
        
        return len(intersection) / len(union)

