"""Abstract base class for API clients."""

from abc import ABC, abstractmethod
from typing import List

from ..models.market import Market


class APIClient(ABC):
    """Abstract base class for market data API clients.
    
    All API clients must implement fetch_markets() to retrieve
    market data from their respective platforms.
    """
    
    @abstractmethod
    def fetch_markets(self) -> List[Market]:
        """Fetch markets from the API and return as unified Market objects.
        
        Returns:
            List of Market objects normalized to the unified format.
            
        Raises:
            RuntimeError: If fetching fails (network error, API error, etc.)
        """
        pass


