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