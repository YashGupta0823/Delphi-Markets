#!/usr/bin/env python3
"""Run the matching pipeline.

This script loads markets from fixtures (default) or live APIs (if enabled),
runs the matching pipeline, and outputs match results to JSON.

To enable live API ingestion, set environment variable:
    USE_REAL_API=true

By default, uses fixture data for reproducibility.
"""

import os
import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.clients.gamma_client import GammaMarketsClient
from src.clients.kalshi_client import KalshiMarketsClient
from src.clients.mock_client import MockClient
from src.pipeline.matcher import Matcher
from src.utils.logger import setup_logger

logger = setup_logger()


def main():
    """Run matching pipeline."""
    logger.info("=" * 60)
    logger.info("Polymarket-Kalshi Market Matching Pipeline")
    logger.info("=" * 60)
    
    # Check API flags (priority: Gamma → Kalshi → fixtures)
    use_gamma_api = os.getenv("USE_GAMMA_API", "false").lower() == "true"
    use_kalshi_api = os.getenv("USE_KALSHI_API", "false").lower() == "true"
    
    # Log configuration clearly
    if use_gamma_api:
        logger.info("🔬 Data Mode: GAMMA (Polymarket live markets)")
        logger.warning(
            "WARNING: Gamma API is experimental, rate-limited, and schema-unstable. "
            "May fail or change without notice. Will fall back to fixtures on failure."
        )
    elif use_kalshi_api:
        logger.info("🔬 Data Mode: KALSHI (live markets)")
        logger.warning(
            "WARNING: Kalshi API is experimental and rate-limited. "
            "May fail or change without notice. Will fall back to fixtures on failure."
        )
    else:
        logger.info("Data Mode: FIXTURES (default)")
        logger.info("   Using fixture data for reproducibility and stability.")
    
    try:
        polymarket_markets = None
        kalshi_markets = None
        polymarket_api_success = False
        kalshi_api_success = False
        
        # Try Gamma API if enabled (for Polymarket)
        if use_gamma_api:
            try:
                logger.info("Attempting to fetch markets from Gamma API...")
                gamma_client = GammaMarketsClient()
                polymarket_markets_raw = gamma_client.fetch_markets(limit=100)
                
                # Convert to unified Market objects
                from src.models.market import Market
                polymarket_markets = [
                    Market.from_polymarket(pm) for pm in polymarket_markets_raw
                ]
                
                logger.info(f"✓ Fetched {len(polymarket_markets)} Polymarket markets from Gamma API")
                if gamma_client._successful_endpoint:
                    logger.info(f"   Endpoint used: {gamma_client._successful_endpoint}")
                polymarket_api_success = True
            except Exception as e:
                logger.warning(
                    f"⚠️  Gamma API failed — falling back to fixtures: {e}"
                )
                polymarket_markets = None  # Will use fixtures
        
        # Try Kalshi API if enabled
        if use_kalshi_api:
            try:
                logger.info("Attempting to fetch markets from Kalshi API...")
                kalshi_client = KalshiMarketsClient()
                kalshi_markets_raw = kalshi_client.fetch_markets(limit=200)
                
                # Convert to unified Market objects
                from src.models.market import Market
                kalshi_markets = [
                    Market.from_kalshi(km) for km in kalshi_markets_raw
                ]
                
                logger.info(f"✓ Fetched {len(kalshi_markets)} Kalshi markets from Kalshi API")
                kalshi_api_success = True
            except Exception as e:
                logger.warning(
                    f"⚠️  Kalshi API failed — falling back to fixtures: {e}"
                )
                kalshi_markets = None  # Will use fixtures
        
        # Use fixtures (default or fallback)
        if not polymarket_api_success or polymarket_markets is None:
            # Load Polymarket markets from fixtures
            logger.info("Loading Polymarket markets from fixture files...")
            client = MockClient()
            all_markets = client.fetch_markets()
            polymarket_markets = [m for m in all_markets if m.platform == "polymarket"]
            logger.info(f"✓ Loaded {len(polymarket_markets)} Polymarket markets from fixtures")
        
        if not kalshi_api_success or kalshi_markets is None:
            # Load Kalshi markets from fixtures
            logger.info("Loading Kalshi markets from fixture files...")
            client = MockClient()
            all_markets = client.fetch_markets()
            kalshi_markets = [m for m in all_markets if m.platform == "kalshi"]
            logger.info(f"✓ Loaded {len(kalshi_markets)} Kalshi markets from fixtures")
        
        logger.info("")
        logger.info("Starting matching pipeline...")
        logger.info(f"  Polymarket markets: {len(polymarket_markets)}")
        logger.info(f"  Kalshi markets: {len(kalshi_markets)}")
        
        # Run matching
        matcher = Matcher()
        matches = matcher.match_markets(
            polymarket_markets=polymarket_markets,
            kalshi_markets=kalshi_markets,
            min_confidence=None,  # Uses SEMANTIC_MATCH_THRESHOLD from config
            top_n=3,  # Top 3 matches per Polymarket market
        )
        
        logger.info("")
        logger.info("=" * 60)
        logger.info(f"✓ Matching completed. Found {len(matches)} matches.")
        logger.info("=" * 60)
        return 0
        
    except Exception as e:
        logger.error(f"Matching pipeline failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

