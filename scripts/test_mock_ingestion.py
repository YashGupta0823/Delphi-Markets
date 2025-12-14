#!/usr/bin/env python3
"""Test script to verify mock API ingestion works end-to-end.

This script loads markets from fixture files using the MockClient
and prints statistics about the loaded markets.
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.clients.mock_client import MockClient
from src.utils.logger import setup_logger

logger = setup_logger()


def main():
    """Test mock client ingestion."""
    logger.info("Testing mock API ingestion...")
    
    try:
        # Initialize mock client
        client = MockClient()
        logger.info(f"Polymarket fixture: {client.polymarket_path}")
        logger.info(f"Kalshi fixture: {client.kalshi_path}")
        
        # Fetch markets
        markets = client.fetch_markets()
        
        # Count by platform
        polymarket_count = sum(1 for m in markets if m.platform == "polymarket")
        kalshi_count = sum(1 for m in markets if m.platform == "kalshi")
        
        # Print statistics
        print("\n" + "=" * 60)
        print("MOCK INGESTION TEST RESULTS")
        print("=" * 60)
        print(f"Total markets loaded: {len(markets)}")
        print(f"  - Polymarket: {polymarket_count}")
        print(f"  - Kalshi: {kalshi_count}")
        print()
        
        # Print sample markets
        if markets:
            print("Sample markets:")
            print("-" * 60)
            for i, market in enumerate(markets[:3], 1):
                print(f"{i}. [{market.platform.upper()}] {market.market_id}")
                print(f"   Title: {market.title}")
                if market.category:
                    print(f"   Category: {market.category}")
                if market.resolution_date:
                    print(f"   Resolution: {market.resolution_date.date()}")
                print(f"   Active: {market.active}")
                print()
        
        # Verify market structure
        print("Validating market structure...")
        for market in markets:
            assert market.platform in ["polymarket", "kalshi"], f"Invalid platform: {market.platform}"
            assert market.market_id, "Missing market_id"
            assert market.title, "Missing title"
        
        print("✓ All markets validated successfully")
        print("=" * 60)
        
        logger.info("Mock ingestion test completed successfully")
        return 0
        
    except Exception as e:
        logger.error(f"Mock ingestion test failed: {e}", exc_info=True)
        print(f"\n❌ ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

