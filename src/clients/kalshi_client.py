"""Kalshi Trade API v2 client for market discovery.

EXPERIMENTAL: This client accesses Kalshi's Trade API v2 for market discovery.
The API requires RSA signature authentication and is rate-limited.
It may fail or change without notice. Always falls back to fixtures on failure.
"""

import logging
import os
import time
from pathlib import Path
from typing import List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.backends import default_backend
    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False

from ..models.market import KalshiMarket
from .base import APIClient

logger = logging.getLogger(__name__)


class KalshiMarketsClient(APIClient):
    """Client for fetching markets from Kalshi's Trade API v2.
    
    EXPERIMENTAL: Kalshi Trade API v2 is used for market discovery.
    Requires RSA signature authentication using private key.
    
    The API is:
    - Rate-limited (may return 429)
    - Requires authentication (RSA signatures)
    - Schema may change
    - Subject to change without notice
    
    This client is defensive and will fail gracefully, allowing fallback to fixtures.
    """
    
    # Kalshi uses api.elections.kalshi.com for public market discovery
    # This is the public elections API endpoint (not the main trading API)
    DEFAULT_BASE_URL = "https://api.elections.kalshi.com"
    REQUEST_TIMEOUT = 10  # seconds
    MAX_RETRIES = 1
    
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
        api_key_id: Optional[str] = None,
        private_key_path: Optional[str] = None,
    ):
        """Initialize Kalshi API client.
        
        Args:
            base_url: Base URL for Kalshi API. Defaults to api.elections.kalshi.com (public elections API).
            timeout: Request timeout in seconds. Defaults to 10.
            api_key_id: Kalshi API key ID. If None, loads from KALSHI_API_KEY_ID env var.
            private_key_path: Path to RSA private key file. If None, loads from KALSHI_PRIVATE_KEY_PATH env var.
            
        Raises:
            ValueError: If required credentials are missing or cryptography is not available.
        """
        if not CRYPTOGRAPHY_AVAILABLE:
            raise ValueError(
                "cryptography library is required for Kalshi API authentication. "
                "Install with: pip install cryptography"
            )
        
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        
        # Load credentials from environment or parameters
        self.api_key_id = api_key_id or os.getenv("KALSHI_API_KEY_ID")
        private_key_path = private_key_path or os.getenv("KALSHI_PRIVATE_KEY_PATH")
        
        if not self.api_key_id:
            raise ValueError(
                "Kalshi API key ID is required. "
                "Set KALSHI_API_KEY_ID environment variable or pass api_key_id parameter."
            )
        
        if not private_key_path:
            raise ValueError(
                "Kalshi private key path is required. "
                "Set KALSHI_PRIVATE_KEY_PATH environment variable or pass private_key_path parameter."
            )
        
        # Load and parse RSA private key
        try:
            key_path = Path(private_key_path)
            if not key_path.exists():
                raise ValueError(f"Private key file not found: {private_key_path}")
            
            with open(key_path, "rb") as f:
                private_key_data = f.read()
            
            self.private_key = serialization.load_pem_private_key(
                private_key_data,
                password=None,  # Assume unencrypted key
                backend=default_backend()
            )
        except Exception as e:
            raise ValueError(f"Failed to load RSA private key from {private_key_path}: {e}")
        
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
    
    def fetch_markets(self, limit: int = 200) -> List[KalshiMarket]:
        """Fetch active markets from Kalshi API.
        
        Uses the /trade-api/v2/markets endpoint for market discovery.
        
        Args:
            limit: Maximum number of markets to fetch. Defaults to 200.
            
        Returns:
            List of KalshiMarket objects.
            
        Raises:
            RuntimeError: If API is unavailable or endpoint fails.
            requests.RequestException: If network request fails after retries.
        """
        endpoint = "/trade-api/v2/markets"
        params = {
            "status": "open",
            "limit": limit,
        }
        
        markets = self._fetch_from_endpoint(endpoint, params)
        logger.info(f"Successfully fetched {len(markets)} markets from Kalshi API")
        return markets
    
    def _fetch_from_endpoint(self, endpoint: str, params: Optional[dict] = None) -> List[KalshiMarket]:
        """Fetch markets from a specific Kalshi endpoint.
        
        Args:
            endpoint: API endpoint path (e.g., "/trade-api/v2/markets").
            params: Query parameters.
            
        Returns:
            List of KalshiMarket objects.
            
        Raises:
            RuntimeError: If request fails.
        """
        url = f"{self.base_url}{endpoint}"
        
        # Build query string for signature
        query_string = ""
        if params:
            query_string = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            if query_string:
                url_with_query = f"{url}?{query_string}"
            else:
                url_with_query = url
        else:
            url_with_query = url
        
        # Generate timestamp (milliseconds since epoch)
        timestamp_ms = str(int(time.time() * 1000))
        
        # Build message for signature: timestamp + method + path (without query)
        message = timestamp_ms + "GET" + endpoint
        
        # Sign message with RSA private key
        try:
            signature_bytes = self.private_key.sign(
                message.encode("utf-8"),
                padding.PKCS1v15(),
                hashes.SHA256()
            )
            # Base64 encode signature
            import base64
            signature = base64.b64encode(signature_bytes).decode("utf-8")
        except Exception as e:
            raise RuntimeError(f"Failed to sign Kalshi API request: {e}")
        
        # Build headers
        headers = {
            "KALSHI-ACCESS-KEY": self.api_key_id,
            "KALSHI-ACCESS-SIGNATURE": signature,
            "KALSHI-ACCESS-TIMESTAMP": timestamp_ms,
            "Content-Type": "application/json",
        }
        
        logger.debug(f"Fetching from Kalshi API: {url_with_query}")
        
        try:
            response = self.session.get(url_with_query, headers=headers, timeout=self.timeout)
            response.raise_for_status()  # Raises for 4xx/5xx status codes
        except requests.exceptions.Timeout:
            raise RuntimeError(f"Request to {url} timed out after {self.timeout}s")
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise RuntimeError(
                    f"Kalshi API authentication failed (401). "
                    f"Check API key ID and private key."
                )
            elif e.response.status_code == 403:
                raise RuntimeError(
                    f"Kalshi API access denied (403). "
                    f"Check API key permissions."
                )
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
        
        # Handle response structure
        # Kalshi API typically returns: {"markets": [...]} or {"data": {"markets": [...]}}
        if isinstance(data, dict):
            if "markets" in data:
                items = data["markets"]
            elif "data" in data and isinstance(data["data"], dict) and "markets" in data["data"]:
                items = data["data"]["markets"]
            elif "data" in data and isinstance(data["data"], list):
                items = data["data"]
            else:
                # Try to extract any list from response
                items = [v for v in data.values() if isinstance(v, list)]
                if items:
                    items = items[0]  # Use first list found
                else:
                    raise ValueError(f"Unexpected response structure from {url}: {data}")
        elif isinstance(data, list):
            items = data
        else:
            raise ValueError(f"Unexpected response type from {url}: {type(data)}")
        
        logger.info(f"Received {len(items)} items from Kalshi API")
        
        # Parse each item into KalshiMarket
        markets = []
        for idx, item in enumerate(items):
            try:
                market = self._parse_market(item)
                if market:
                    markets.append(market)
            except Exception as e:
                logger.warning(
                    f"Skipping invalid market at index {idx}: {e}. "
                    f"Data: {item}"
                )
                continue
        
        logger.info(f"Successfully parsed {len(markets)} markets from Kalshi API")
        return markets
    
    def _parse_market(self, data: dict) -> Optional[KalshiMarket]:
        """Parse a single market object from Kalshi API response.
        
        Defensively handles multiple possible field names and structures.
        
        Args:
            data: Dictionary containing market data from API.
            
        Returns:
            KalshiMarket instance, or None if required fields are missing.
        """
        # Extract market_id (required) - try multiple field names
        market_id = (
            data.get("market_id") or
            data.get("marketId") or
            data.get("id") or
            data.get("ticker") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("id")
        )
        if not market_id:
            raise ValueError("Missing required field: market_id/id/ticker")
        
        # Extract title (required) - try multiple field names
        title = (
            data.get("title") or
            data.get("question") or
            data.get("name") or
            data.get("market_title") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("title") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("question")
        )
        if not title:
            raise ValueError("Missing required field: title/question/name")
        
        # Extract optional fields
        description = (
            data.get("description") or
            data.get("subtitle") or
            data.get("market_description") or
            None
        )
        
        # Extract category
        category = (
            data.get("category") or
            data.get("category_name") or
            data.get("categoryName") or
            None
        )
        
        # Extract close_date (when market closes for trading)
        close_date_str = (
            data.get("close_time") or
            data.get("closeTime") or
            data.get("close_date") or
            data.get("closeDate") or
            data.get("expiration_time") or
            data.get("expirationTime") or
            (data.get("market", {}) if isinstance(data.get("market"), dict) else {}).get("close_time")
        )
        close_date = self._parse_date(close_date_str)
        
        # Extract resolution_date (when market resolves)
        resolution_date_str = (
            data.get("resolution_time") or
            data.get("resolutionTime") or
            data.get("resolution_date") or
            data.get("resolutionDate") or
            data.get("settlement_time") or
            data.get("settlementTime") or
            close_date_str  # Fallback to close_date if resolution_date not available
        )
        resolution_date = self._parse_date(resolution_date_str)
        
        # Extract resolution_source
        resolution_source = (
            data.get("resolution_source") or
            data.get("resolutionSource") or
            data.get("resolver") or
            data.get("resolution_method") or
            data.get("resolutionMethod") or
            None
        )
        
        # Determine active status
        active = True  # Default
        if "status" in data:
            status = str(data["status"]).lower()
            active = status in ["open", "active", "pending"]
        elif "closed" in data:
            active = not bool(data["closed"])
        elif "state" in data:
            state = str(data["state"]).lower()
            active = state in ["open", "active", "pending"]
        
        # Create market object
        market = KalshiMarket(
            market_id=str(market_id),
            title=str(title),
            description=str(description) if description else None,
            category=str(category) if category else None,
            close_date=close_date,
            resolution_date=resolution_date,
            resolution_source=str(resolution_source) if resolution_source else None,
            active=active,
            raw_data=data,  # Store original for debugging
        )
        
        return market
    
    @staticmethod
    def _parse_date(date_str: Optional[str]):
        """Parse a date string to datetime object.
        
        Handles ISO format strings, Unix timestamps, and various date formats.
        Returns None if input is None, empty string, or invalid.
        
        Args:
            date_str: Date string to parse (ISO format preferred) or Unix timestamp.
            
        Returns:
            datetime object or None if parsing fails or input is None/empty.
        """
        if not date_str:
            return None
        
        from datetime import datetime
        import dateparser
        
        # Try Unix timestamp (seconds or milliseconds)
        try:
            ts = float(date_str)
            if ts > 1e10:  # Likely milliseconds
                ts = ts / 1000
            return datetime.fromtimestamp(ts)
        except (ValueError, TypeError, OSError):
            pass
        
        # Try ISO format first
        try:
            return datetime.fromisoformat(str(date_str).replace("Z", "+00:00"))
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

