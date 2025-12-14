#!/usr/bin/env python3
"""Run the matching pipeline on mock data.

This script loads markets from fixtures, runs the matching pipeline,
and outputs match results to JSON.
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.clients.mock_client import MockClient
from src.pipeline.matcher import Matcher
from src.utils.logger import setup_logger

logger = setup_logger()


def main():
    """Run matching pipeline."""
    logger.info("Starting matching pipeline...")
    
    try:
        # Load markets
        client = MockClient()
        all_markets = client.fetch_markets()
        
        # Separate by platform
        polymarket_markets = [m for m in all_markets if m.platform == "polymarket"]
        kalshi_markets = [m for m in all_markets if m.platform == "kalshi"]
        
        logger.info(f"Loaded {len(polymarket_markets)} Polymarket markets")
        logger.info(f"Loaded {len(kalshi_markets)} Kalshi markets")
        
        # Run matching
        matcher = Matcher()
        matches = matcher.match_markets(
            polymarket_markets=polymarket_markets,
            kalshi_markets=kalshi_markets,
            min_confidence=0.0,  # Return all matches for MVP
        )
        
        logger.info(f"Matching completed. Found {len(matches)} matches.")
        return 0
        
    except Exception as e:
        logger.error(f"Matching pipeline failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

