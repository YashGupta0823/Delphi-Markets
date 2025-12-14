"""Mock API client that loads market data from fixture JSON files.

This client is used for development and testing without requiring
live API access or API keys.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import dateparser

from ..models.market import KalshiMarket, Market, PolymarketMarket
from .base import APIClient

logger = logging.getLogger(__name__)


class MockClient(APIClient):
    """Mock API client that reads market data from JSON fixture files.
    
    This client loads Polymarket and Kalshi markets from fixture files
    in the data/fixtures/ directory and converts them to unified Market objects.
    """
    
    def __init__(
        self,
        polymarket_fixture_path: Optional[str] = None,
        kalshi_fixture_path: Optional[str] = None,
    ):
        """Initialize mock client with fixture file paths.
        
        Args:
            polymarket_fixture_path: Path to Polymarket fixture JSON file.
                                   Defaults to data/fixtures/polymarket_sample.json
            kalshi_fixture_path: Path to Kalshi fixture JSON file.
                                Defaults to data/fixtures/kalshi_sample.json
        """
        # Resolve fixture paths relative to project root
        project_root = Path(__file__).parent.parent.parent
        default_pm_path = project_root / "data" / "fixtures" / "polymarket_sample.json"
        default_kalshi_path = project_root / "data" / "fixtures" / "kalshi_sample.json"
        
        self.polymarket_path = Path(polymarket_fixture_path or default_pm_path)
        self.kalshi_path = Path(kalshi_fixture_path or default_kalshi_path)
    
    def fetch_markets(self) -> List[Market]:
        """Fetch markets from fixture files and return as unified Market objects.
        
        Loads both Polymarket and Kalshi markets, validates them, and converts
        to the unified Market format.
        
        Returns:
            List of unified Market objects from both platforms.
            
        Raises:
            FileNotFoundError: If fixture files don't exist.
            json.JSONDecodeError: If fixture files contain invalid JSON.
            RuntimeError: If parsing fails.
        """
        markets = []
        
        # Load Polymarket markets
        try:
            pm_markets = self._load_polymarket_markets()
            markets.extend(pm_markets)
            logger.info(f"Loaded {len(pm_markets)} Polymarket markets")
        except Exception as e:
            logger.error(f"Failed to load Polymarket markets: {e}", exc_info=True)
            raise RuntimeError(f"Failed to load Polymarket markets: {e}") from e
        
        # Load Kalshi markets
        try:
            kalshi_markets = self._load_kalshi_markets()
            markets.extend(kalshi_markets)
            logger.info(f"Loaded {len(kalshi_markets)} Kalshi markets")
        except Exception as e:
            logger.error(f"Failed to load Kalshi markets: {e}", exc_info=True)
            raise RuntimeError(f"Failed to load Kalshi markets: {e}") from e
        
        logger.info(f"Total markets loaded: {len(markets)}")
        return markets
    
    def _load_polymarket_markets(self) -> List[Market]:
        """Load and parse Polymarket markets from fixture file.
        
        Returns:
            List of unified Market objects.
        """
        if not self.polymarket_path.exists():
            raise FileNotFoundError(
                f"Polymarket fixture file not found: {self.polymarket_path}"
            )
        
        with open(self.polymarket_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
        
        if not isinstance(raw_data, list):
            raise ValueError(
                f"Polymarket fixture must be a JSON array, got {type(raw_data)}"
            )
        
        markets = []
        for idx, item in enumerate(raw_data):
            try:
                pm_market = self._parse_polymarket_market(item)
                market = Market.from_polymarket(pm_market)
                markets.append(market)
            except (KeyError, ValueError, TypeError) as e:
                logger.warning(
                    f"Skipping invalid Polymarket market at index {idx}: {e}. "
                    f"Data: {item}"
                )
                continue
        
        return markets
    
    def _load_kalshi_markets(self) -> List[Market]:
        """Load and parse Kalshi markets from fixture file.
        
        Returns:
            List of unified Market objects.
        """
        if not self.kalshi_path.exists():
            raise FileNotFoundError(
                f"Kalshi fixture file not found: {self.kalshi_path}"
            )
        
        with open(self.kalshi_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
        
        if not isinstance(raw_data, list):
            raise ValueError(
                f"Kalshi fixture must be a JSON array, got {type(raw_data)}"
            )
        
        markets = []
        for idx, item in enumerate(raw_data):
            try:
                kalshi_market = self._parse_kalshi_market(item)
                market = Market.from_kalshi(kalshi_market)
                markets.append(market)
            except (KeyError, ValueError, TypeError) as e:
                logger.warning(
                    f"Skipping invalid Kalshi market at index {idx}: {e}. "
                    f"Data: {item}"
                )
                continue
        
        return markets
    
    def _parse_polymarket_market(self, data: dict) -> PolymarketMarket:
        """Parse a single Polymarket market from JSON data.
        
        Args:
            data: Dictionary containing market data from JSON.
            
        Returns:
            PolymarketMarket instance.
            
        Raises:
            KeyError: If required fields are missing.
            ValueError: If date parsing fails or data is invalid.
        """
        # Validate required fields
        if "conditionId" not in data:
            raise KeyError("Missing required field: conditionId")
        if "title" not in data:
            raise KeyError("Missing required field: title")
        
        # Parse dates (handle None/empty strings gracefully)
        resolution_date = self._parse_date(data.get("resolutionDate"))
        close_date = self._parse_date(data.get("closeDate"))
        
        # Create market object
        market = PolymarketMarket(
            condition_id=str(data["conditionId"]),
            asset_id=data.get("assetId"),
            title=str(data["title"]),
            description=data.get("description"),
            category=data.get("category"),
            outcome_yes=data.get("outcomeYes", "Yes"),
            outcome_no=data.get("outcomeNo", "No"),
            resolution_date=resolution_date,
            close_date=close_date,
            active=data.get("active", True),
            resolution_source=data.get("resolutionSource"),
            raw_data=data.copy(),  # Store original data
        )
        
        return market
    
    def _parse_kalshi_market(self, data: dict) -> KalshiMarket:
        """Parse a single Kalshi market from JSON data.
        
        Args:
            data: Dictionary containing market data from JSON.
            
        Returns:
            KalshiMarket instance.
            
        Raises:
            KeyError: If required fields are missing.
            ValueError: If date parsing fails or data is invalid.
        """
        # Validate required fields
        if "marketId" not in data:
            raise KeyError("Missing required field: marketId")
        if "title" not in data:
            raise KeyError("Missing required field: title")
        
        # Parse dates (handle None/empty strings gracefully)
        resolution_date = self._parse_date(data.get("resolutionDate"))
        close_date = self._parse_date(data.get("closeDate"))
        
        # Create market object
        market = KalshiMarket(
            market_id=str(data["marketId"]),
            event_ticker=data.get("eventTicker"),
            title=str(data["title"]),
            description=data.get("description"),
            category=data.get("category"),
            outcome_yes=data.get("outcomeYes", "Yes"),
            outcome_no=data.get("outcomeNo", "No"),
            resolution_date=resolution_date,
            close_date=close_date,
            active=data.get("active", True),
            resolution_source=data.get("resolutionSource"),
            raw_data=data.copy(),  # Store original data
        )
        
        return market
    
    @staticmethod
    def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
        """Parse a date string to datetime object.
        
        Handles ISO format strings and various date formats using dateparser.
        Returns None if input is None, empty string, or invalid.
        
        Args:
            date_str: Date string to parse (ISO format preferred).
            
        Returns:
            datetime object or None if parsing fails or input is None/empty.
        """
        if not date_str:
            return None
        
        # Try ISO format first (most common)
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pass
        
        # Fall back to dateparser for flexible parsing
        try:
            parsed = dateparser.parse(str(date_str))
            if parsed:
                return parsed
        except Exception:
            pass
        
        logger.warning(f"Could not parse date string: {date_str}")
        return None

