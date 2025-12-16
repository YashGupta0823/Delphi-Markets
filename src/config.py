"""Configuration constants for the matching system."""

# Semantic matching threshold for recall-first matching pass
# A match is recorded if cosine_similarity >= SEMANTIC_MATCH_THRESHOLD
SEMANTIC_MATCH_THRESHOLD = 0.35

# Number of top Kalshi matches to output per Polymarket market
# Default: 3 (top 3 matches per Polymarket market)
TOP_N_MATCHES_PER_POLYMARKET = 3

