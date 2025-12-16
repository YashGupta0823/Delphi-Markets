"""Polymarket Gamma API client for market discovery.

EXPERIMENTAL: This client accesses Polymarket's GAMMA API for market discovery.
The GAMMA API is rate-limited, schema-unstable, and Cloudflare-protected.
It may fail or change without notice. Always falls back to fixtures on failure.
"""

import logging
from typing import List, Optional
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..models.market import PolymarketMarket
from .base import APIClient

logger = logging.getLogger(__name__)


class GammaMarketsClient(APIClient):
    """Client for fetching markets from Polymarket's GAMMA API.
    
    EXPERIMENTAL: GAMMA API is used for market discovery (questions, titles, metadata).
    This is separate from the CLOB API which handles trading/order books.
    
    The GAMMA API is:
    - Rate-limited (may return 429)
    - Schema-unstable (field names may change)
    - Cloudflare-protected (may return 403)
    - Subject to change without notice
    
    This client is defensive and will fail gracefully, allowing fallback to fixtures.
    """
    
    DEFAULT_BASE_URL = "https://gamma-api.polymarket.com"
    REQUEST_TIMEOUT = 10  # seconds
    MAX_RETRIES = 1
    
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
    ):
        """Initialize Gamma API client.
        
        Args:
            base_url: Base URL for Gamma API. Defaults to gamma-api.polymarket.com.
            timeout: Request timeout in seconds. Defaults to 10.
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        
        # Set up session with retry strategy
        self.session = requests.Session()
        retry_strategy = Retry(
            total=self.MAX_RETRIES,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],  # Rate limit and server errors
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # Track which endpoint worked
        self._successful_endpoint = None
    
    def fetch_markets(self, limit: int = 100) -> List[PolymarketMarket]:
        """Fetch active markets from Gamma API.
        
        Uses the primary /markets endpoint for market discovery.
        This is the correct API for fetching market listings (not CLOB).
        
        Args:
            limit: Maximum number of markets to fetch. Defaults to 100.
            
        Returns:
            List of PolymarketMarket objects.
            
        Raises:
            RuntimeError: If API is unavailable or endpoint fails.
            requests.RequestException: If network request fails after retries.
        """
        # Use /markets endpoint (primary endpoint for market discovery)
        markets = self._fetch_from_endpoint("/markets", limit)
        self._successful_endpoint = "/markets"
        logger.info(f"Successfully fetched markets from Gamma /markets endpoint")
        return markets
    
    def _fetch_from_endpoint(self, endpoint: str, limit: int) -> List[PolymarketMarket]:
        """Fetch markets from a specific Gamma endpoint.
        
        Args:
            endpoint: API endpoint path (e.g., "/markets").
            limit: Maximum number of markets to fetch.
            
        Returns:
            List of PolymarketMarket objects.
            
        Raises:
            requests.RequestException: If request fails.
            ValueError: If response is not valid JSON or structure is unexpected.
        """
        url = urljoin(self.base_url, endpoint)
        params = {"limit": limit}
        
        # Try to add active=true if supported (ignore if unsupported)
        # Some API versions may support filtering active markets
        try:
            params["active"] = "true"
        except Exception:
            pass  # Ignore if param not supported
        
        logger.debug(f"Fetching from Gamma API: {url} with params {params}")
        
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()  # Raises for 4xx/5xx status codes
        except requests.exceptions.Timeout:
            raise RuntimeError(f"Request to {url} timed out after {self.timeout}s")
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 403:
                raise RuntimeError(
                    f"Gamma API access denied (403) for {url}. "
                    f"May be Cloudflare-protected or require authentication."
                )
            elif e.response.status_code == 404:
                raise RuntimeError(f"Gamma API endpoint not found (404): {url}")
            elif e.response.status_code == 429:
                raise RuntimeError(f"Rate limit exceeded for {url}. Please try again later.")
            raise RuntimeError(f"HTTP error {e.response.status_code} from {url}: {e}")
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Network error connecting to {url}: {e}")
        
        # Parse JSON response
        try:
            data = response.json()
        except ValueError as e:
            raise ValueError(f"Invalid JSON response from {url}: {e}")
        
        # Handle different response structures
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            # May be wrapped in a response object
            items = data.get("data", data.get("markets", data.get("events", [])))
            if not isinstance(items, list):
                items = [data]  # Single item response
        else:
            raise ValueError(f"Unexpected response type from {url}: {type(data)}")
        
        logger.info(f"Received {len(items)} items from Gamma {endpoint}")
        
        # Parse each item into PolymarketMarket
        markets = []
        for idx, item in enumerate(items):
            try:
                market = self._parse_market(item)
                if market:
                    markets.append(market)
            except Exception as e:
                logger.warning(
                    f"Skipping invalid market at index {idx} from {endpoint}: {e}. "
                    f"Data: {item}"
                )
                continue
        
        logger.info(f"Successfully parsed {len(markets)} markets from Gamma {endpoint}")
        return markets
    
    def _parse_market(self, data: dict) -> Optional[PolymarketMarket]:
        """Parse a single market object from Gamma API response.
        
        Defensively handles multiple possible field names and structures.
        GAMMA API schema is unstable, so we accept many variations.
        
        Args:
            data: Dictionary containing market data from API.
            
        Returns:
            PolymarketMarket instance, or None if required fields are missing.
        """
        # Extract condition_id (required) - try multiple field names
        condition_id = (
            data.get("id") or
            data.get("conditionId") or
            data.get("condition_id") or
            data.get("marketId") or
            data.get("market_id") or
            (data.get("condition", {}) if isinstance(data.get("condition"), dict) else {}).get("id") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("id")
        )
        if not condition_id:
            raise ValueError("Missing required field: id/conditionId/marketId")
        
        # Extract title (required) - try multiple field names
        title = (
            data.get("question") or
            data.get("title") or
            data.get("name") or
            data.get("marketQuestion") or
            (data.get("condition", {}) if isinstance(data.get("condition"), dict) else {}).get("question") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("question")
        )
        if not title:
            raise ValueError("Missing required field: question/title/name")
        
        # Extract optional fields
        description = (
            data.get("description") or
            data.get("subtitle") or
            data.get("marketDescription") or
            None
        )
        
        # Extract category
        category = data.get("category")
        if not category and isinstance(data.get("tags"), list) and data.get("tags"):
            category = data.get("tags")[0]  # Use first tag as category
        
        # Extract dates (handle multiple formats)
        resolution_date = self._parse_date(
            data.get("endDate") or
            data.get("endDateISO") or
            data.get("end_date") or
            data.get("resolutionDate") or
            data.get("resolution_date") or
            (data.get("condition", {}) if isinstance(data.get("condition"), dict) else {}).get("endDate") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("endDate")
        )
        
        close_date = self._parse_date(
            data.get("closeDate") or
            data.get("closeDateISO") or
            data.get("close_date") or
            (data.get("condition", {}) if isinstance(data.get("condition"), dict) else {}).get("closeDate") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("closeDate")
        )
        
        # Determine active status (multiple ways to express this)
        active = True  # Default
        if "active" in data:
            active = bool(data["active"])
        elif "closed" in data:
            active = not bool(data["closed"])
        elif "status" in data:
            status = str(data["status"]).lower()
            active = status in ["active", "open", "pending"]
        elif "state" in data:
            state = str(data["state"]).lower()
            active = state in ["active", "open", "pending"]
        
        # Extract asset_id for Yes outcome
        asset_id = (
            data.get("assetId") or
            data.get("asset_id") or
            data.get("yes_asset_id") or
            data.get("yesAssetId")
        )
        
        # Try to extract from outcomes array if present
        if not asset_id and isinstance(data.get("outcomes"), list):
            for outcome in data["outcomes"]:
                if isinstance(outcome, dict):
                    outcome_text = str(outcome.get("outcome", "")).lower()
                    if outcome_text == "yes":
                        asset_id = outcome.get("assetId") or outcome.get("asset_id")
                        break
        
        # Extract resolution source
        resolution_source = (
            data.get("resolutionSource") or
            data.get("resolution_source") or
            data.get("resolver") or
            data.get("resolutionMethod") or
            None
        )
        
        # Create market object
        market = PolymarketMarket(
            condition_id=str(condition_id),
            asset_id=str(asset_id) if asset_id else None,
            title=str(title),
            description=str(description) if description else None,
            category=str(category) if category else None,
            outcome_yes=data.get("outcome_yes", "Yes"),
            outcome_no=data.get("outcome_no", "No"),
            resolution_date=resolution_date,
            close_date=close_date,
            active=active,
            resolution_source=str(resolution_source) if resolution_source else None,
            raw_data=data,  # Store original for debugging
        )
        
        return market
    
    @staticmethod
    def _parse_date(date_str: Optional[str]):
        """Parse a date string to datetime object.
        
        Handles ISO format strings and various date formats.
        Returns None if input is None, empty string, or invalid.
        
        Args:
            date_str: Date string to parse (ISO format preferred).
            
        Returns:
            datetime object or None if parsing fails or input is None/empty.
        """
        if not date_str:
            return None
        
        from datetime import datetime
        import dateparser
        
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

