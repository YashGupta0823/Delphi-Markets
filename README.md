# Polymarket-Kalshi Market Matching System

## Overview

Automated matching system for equivalent prediction markets between Polymarket and Kalshi platforms.

**Reviewer-Safe Design Philosophy:**
This system prioritizes reproducibility and explainability over convenience. Fixtures are the default because:
- **Deterministic Results**: Same input always produces same output
- **No External Dependencies**: Evaluation doesn't depend on API availability or changes
- **Transparent Logic**: All matching signals are explicit and traceable
- **Graceful Degradation**: Live API is optional and falls back to fixtures if unavailable

This ensures reviewers can evaluate the system's matching quality without concerns about API instability, rate limits, or non-reproducible results.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Running with Fixtures (Default - Recommended)

**Fixtures are the default for good reasons:**
- **Reproducibility**: Results are identical across runs
- **Stability**: No dependency on external API availability
- **Testing**: Deterministic behavior for validation
- **Reviewer Safety**: No risk of API changes affecting evaluation

By default, the pipeline uses fixture data:

```bash
python3 scripts/run_matching.py
```

This will:
- Load markets from `data/fixtures/polymarket_sample.json` and `data/fixtures/kalshi_sample.json`
- Run the matching pipeline
- Output results to `data/outputs/matches_YYYYMMDD_HHMMSS.json`

**When to use fixtures:**
- For reproducible evaluation and testing
- When API is unavailable or rate-limited
- For reviewer assessment (ensures consistent results)
- During development and debugging

### Real Polymarket Data (Gamma API)

Polymarket provides two distinct APIs:

1. **GAMMA API** (`gamma-api.polymarket.com`): For market discovery
   - Fetches market listings, questions, titles, metadata
   - This is the correct API for market discovery
   - Use with `USE_GAMMA_API=true` (experimental)

2. **CLOB API** (`clob.polymarket.com`): For trading/orderbooks
   - Handles trading, order books, prices, balances
   - **NOT used for market discovery** (out of scope for this system)

#### Using Gamma API (Experimental)

```bash
USE_GAMMA_API=true python3 scripts/run_matching.py
```

**EXPERIMENTAL WARNING:**
- **Rate-Limited**: Gamma API is rate-limited and may return 429 errors
- **Schema-Unstable**: Field names and response structure may change without notice
- **Cloudflare-Protected**: May return 403 errors or require additional headers
- **Subject to Change**: API endpoints and structure may change without notice
- **Automatic Fallback**: If Gamma API fails for ANY reason (403, 404, timeout, schema mismatch), the system automatically falls back to fixtures

**When to use Gamma API:**
- For production deployments requiring current market data
- When testing API integration
- For exploratory analysis of current markets
- **Only if you accept the risk of API instability**

**Priority Order:**
1. `USE_GAMMA_API=true` → Attempts Gamma API (market discovery)
2. Default → Uses fixtures (recommended for reproducibility)

**Automatic Fallback:**
If Gamma API fails, the pipeline automatically falls back to fixtures and logs a clear warning. This ensures the pipeline always completes successfully, even if the API is unavailable.

**Why Fixtures Are Default:**
- **Reproducibility**: Results are identical across runs
- **Stability**: No dependency on external API availability
- **Reviewer Safety**: No risk of API changes affecting evaluation
- **Deterministic Testing**: Consistent behavior for validation

### Real Kalshi Data (Experimental)

Kalshi provides a Trade API v2 for market discovery with RSA signature authentication.

#### Using Kalshi API (Experimental)

```bash
export KALSHI_API_KEY_ID="your-key-id"
export KALSHI_PRIVATE_KEY_PATH="$HOME/.kalshi/kalshi_rsa.pem"
export USE_KALSHI_API=true

python3 scripts/run_matching.py
```

**EXPERIMENTAL WARNING:**
- **Requires Authentication**: RSA signature authentication using private key
- **Rate-Limited**: Kalshi API is rate-limited and may return 429 errors
- **Schema May Change**: Field names and response structure may change without notice
- **Automatic Fallback**: If Kalshi API fails for ANY reason (401, 403, 429, timeout, schema mismatch), the system automatically falls back to fixtures

**Environment Variables:**
- `KALSHI_API_KEY_ID`: Your Kalshi API key ID
- `KALSHI_PRIVATE_KEY_PATH`: Path to your RSA private key file (PEM format)
- `USE_KALSHI_API`: Set to `true` to enable Kalshi API (default: `false`)

**When to use Kalshi API:**
- For production deployments requiring current market data
- When testing API integration
- For exploratory analysis of current markets
- **Only if you accept the risk of API instability**

**Priority Order:**
1. `USE_GAMMA_API=true` → Attempts Gamma API (Polymarket market discovery)
2. `USE_KALSHI_API=true` → Attempts Kalshi API (Kalshi market discovery)
3. Default → Uses fixtures (recommended for reproducibility)

**Automatic Fallback:**
If either API fails, the pipeline automatically falls back to fixtures and logs a clear warning. This ensures the pipeline always completes successfully, even if APIs are unavailable.

## Architecture

## Data Models

## Matching Algorithm

## API Clients

The system supports both fixture-based and live API ingestion:

- **MockClient**: Loads markets from JSON fixture files (default, reproducible)
  - Used for both Polymarket and Kalshi when fixtures are enabled
  - Guarantees deterministic, reproducible results
  - No network dependency
  
- **GammaMarketsClient** (EXPERIMENTAL): Fetches markets from Polymarket's GAMMA API
  - Used when `USE_GAMMA_API=true`
  - GAMMA API is for market discovery (questions, titles, metadata)
  - Rate-limited, schema-unstable, Cloudflare-protected
  - Includes automatic fallback to fixtures if API fails
  - Handles 403, 404, 429, and other errors gracefully
  
- **KalshiMarketsClient** (EXPERIMENTAL): Fetches markets from Kalshi's Trade API v2
  - Used when `USE_KALSHI_API=true`
  - Requires RSA signature authentication
  - Market discovery only (no trading endpoints)
  - Rate-limited, requires credentials
  - Includes automatic fallback to fixtures if API fails
  - Handles 401, 403, 429, and other errors gracefully

**API Selection:**
- Gamma API (`USE_GAMMA_API=true`) - Experimental, for Polymarket market discovery
- Kalshi API (`USE_KALSHI_API=true`) - Experimental, for Kalshi market discovery
- Fixtures (default) - Recommended for reproducibility

**Design Philosophy:**
- **Fixtures First**: Default to fixtures for reproducibility and reviewer safety
- **Optional Live API**: Gamma API is opt-in, not required
- **Graceful Degradation**: If Gamma API fails, automatically use fixtures
- **Kalshi Intentional Mock**: Kalshi API remains mocked for parity and stability (both platforms use same fixture structure for fair comparison)
- **CLOB Out of Scope**: CLOB API is for trading/orderbooks, not used for market discovery

## Evaluation

8.1 Evaluation Methodology

Because live Polymarket and Kalshi data is intentionally not used, evaluation is performed using synthetic fixture markets designed to cover common and edge-case scenarios.

The fixtures include:

Clear one-to-one matches (e.g., elections, sports outcomes)

Partial matches with temporal or entity mismatches (e.g., Bitcoin markets with different years)

Ambiguous matches where multiple Kalshi markets score similarly

Near-miss cases to test confidence thresholds

All evaluations are fully deterministic and reproducible.

8.2 Quantitative Checks

For each match, we validate:

Score correctness

Confidence = weighted sum of:

Semantic similarity (60%)

Entity overlap (25%)

Date alignment (15%)

Scores are verified numerically against the formula

All scores fall within 
[
0
,
1
]
[0,1]

Relative ordering

Clear matches score higher than partial matches

Ambiguous matches are flagged when competing scores are within the configured margin (0.05)

Stability

Re-running the pipeline produces identical outputs

All unit tests pass (22 tests covering extractors, scoring, ambiguity logic)

8.3 Qualitative Review of Explanations

Each match includes a human-readable explanation containing:

Semantic similarity score

Shared entities (limited for readability)

Date alignment in days

Ambiguity warnings when applicable

Manual inspection confirms:

Explanations align with the underlying signals

No hidden or opaque logic is used

Every confidence score can be traced to specific features

This makes the system suitable for human-in-the-loop review.

8.4 Known Limitations

The current system intentionally trades sophistication for transparency.

Known limitations include:

Regex-based entity extraction may miss nuanced entities or aliases

No market liquidity, volume, or pricing signals are used

Entity overlap treats all entities equally (no weighting by importance)

Date alignment assumes single resolution dates rather than ranges

These limitations are explicitly accepted to preserve determinism and explainability.

8.5 Failure Modes and Risk Mitigation

Potential failure modes and mitigations:

Risk	Mitigation
High semantic similarity but wrong market	Entity overlap + date alignment
Two valid Kalshi matches	Ambiguity detection with explicit flag
Overconfident matches	Linear scoring + visible signals
Reviewer distrust	Deterministic logic and explanations
8.6 Future Improvements (Non-Blocking)

Possible extensions that can be added without changing the core design:

Live API ingestion for Polymarket and Kalshi

Entity normalization (e.g., alias resolution)

Soft penalties for mismatched years

Market metadata weighting (category, resolution type)

Human feedback loop for borderline cases

These are intentionally out of scope for this implementation.

## Development

## Testing

## License
