"""Main matching pipeline orchestration."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ..confidence.scorer import ConfidenceScorer
from ..extractors.date_features import compute_date_alignment
from ..extractors.embedding_generator import EmbeddingGenerator
from ..matching.candidate_generator import CandidateGenerator
from ..matching.match_scorer import MatchScorer
from ..models.market import Market
from ..models.match import MatchResult
from ..utils.logger import setup_logger

logger = setup_logger()


class Matcher:
    """Main matching pipeline that orchestrates market matching.
    
    Coordinates data ingestion, feature extraction, similarity calculation,
    and match output generation.
    """
    
    def __init__(
        self,
        embedding_generator: Optional[EmbeddingGenerator] = None,
        match_scorer: Optional[MatchScorer] = None,
        confidence_scorer: Optional[ConfidenceScorer] = None,
        candidate_generator: Optional[CandidateGenerator] = None,
        output_dir: Optional[Path] = None,
    ):
        """Initialize matcher with components.
        
        Args:
            embedding_generator: Embedding generator instance. Creates new one if None.
            match_scorer: Match scorer instance. Creates new one if None.
            confidence_scorer: Confidence scorer instance. Creates new one if None.
            candidate_generator: Candidate generator instance. Creates new one if None.
            output_dir: Directory for output files. Defaults to data/outputs/.
        """
        self.embedding_generator = embedding_generator or EmbeddingGenerator()
        self.match_scorer = match_scorer or MatchScorer()
        self.confidence_scorer = confidence_scorer or ConfidenceScorer()
        self.candidate_generator = candidate_generator or CandidateGenerator()
        
        # Set up output directory
        if output_dir is None:
            project_root = Path(__file__).parent.parent.parent
            output_dir = project_root / "data" / "outputs"
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def match_markets(
        self,
        polymarket_markets: List[Market],
        kalshi_markets: List[Market],
        min_confidence: float = 0.0,
        output_file: Optional[str] = None,
    ) -> List[MatchResult]:
        """Match Polymarket markets with Kalshi markets.
        
        For each Polymarket market, finds the best matching Kalshi market
        based on semantic similarity.
        
        Args:
            polymarket_markets: List of Polymarket Market objects.
            kalshi_markets: List of Kalshi Market objects.
            min_confidence: Minimum confidence threshold for matches (default: 0.0, return all).
            output_file: Optional filename for JSON output. If None, generates timestamped filename.
            
        Returns:
            List of MatchResult objects.
        """
        logger.info(f"Starting matching: {len(polymarket_markets)} Polymarket markets, "
                   f"{len(kalshi_markets)} Kalshi markets")
        
        # Generate embeddings for all markets
        logger.info("Generating embeddings for Polymarket markets...")
        for market in polymarket_markets:
            market.embedding = self.embedding_generator.generate_embedding(market)
        
        logger.info("Generating embeddings for Kalshi markets...")
        for market in kalshi_markets:
            market.embedding = self.embedding_generator.generate_embedding(market)
        
        # Match each Polymarket market with best Kalshi market
        matches = []
        filtered_count = 0
        
        for pm_market in polymarket_markets:
            # Collect all candidate matches with their scores
            candidates = []
            
            for kalshi_market in kalshi_markets:
                # Apply pre-filters before scoring
                should_consider, filter_reason = self.candidate_generator.should_consider_candidate(
                    pm_market, kalshi_market
                )
                
                if not should_consider:
                    filtered_count += 1
                    logger.debug(
                        f"Filtered candidate {pm_market.market_id} vs {kalshi_market.market_id}: "
                        f"{filter_reason}"
                    )
                    continue
                
                # Score the candidate
                try:
                    signals = self.match_scorer.score_match(pm_market, kalshi_market)
                    confidence = self.confidence_scorer.calculate_confidence(signals)
                    
                    if confidence >= min_confidence:
                        candidates.append((kalshi_market, signals, confidence))
                except Exception as e:
                    logger.warning(f"Error scoring match {pm_market.market_id} vs "
                                 f"{kalshi_market.market_id}: {e}")
                    continue
            
            # Handle candidates: check for ambiguity
            if not candidates:
                continue  # No candidates passed filters/threshold
            
            # Sort by confidence (descending)
            candidates.sort(key=lambda x: x[2], reverse=True)
            
            best_match, best_signals, best_confidence = candidates[0]
            
            # Check for ambiguity: multiple candidates within 0.05 confidence
            is_ambiguous = False
            competing_ids = None
            
            if len(candidates) > 1:
                second_confidence = candidates[1][2]
                confidence_diff = best_confidence - second_confidence
                
                if confidence_diff <= 0.05:
                    is_ambiguous = True
                    competing_ids = [c[0].market_id for c in candidates[:2]]  # Top 2
                    logger.info(
                        f"Ambiguous match detected for {pm_market.market_id}: "
                        f"top two candidates within {confidence_diff:.3f} confidence"
                    )
            
            # Create match result
            if best_match is not None:
                # Extract matching features for explanation
                pm_entities = pm_market.entities or set()
                kalshi_entities = best_match.entities or set()
                shared_entities = sorted(list(pm_entities & kalshi_entities))
                
                date_diff, _ = compute_date_alignment(pm_market, best_match)
                
                # Generate explanation
                explanation_parts = [
                    f"Semantic similarity: {best_signals['semantic_similarity']:.3f}",
                ]
                
                if shared_entities:
                    entities_str = ", ".join(shared_entities[:5])  # Limit to first 5
                    if len(shared_entities) > 5:
                        entities_str += f" (+{len(shared_entities) - 5} more)"
                    explanation_parts.append(f"Shared entities: {entities_str}")
                else:
                    explanation_parts.append("No shared entities")
                
                if date_diff is not None:
                    explanation_parts.append(f"Date alignment: {date_diff} days apart")
                
                # Add ambiguity explanation if applicable
                if is_ambiguous:
                    explanation_parts.append(
                        f"Ambiguous match: two Kalshi markets scored within 0.05 confidence "
                        f"({best_confidence:.3f} vs {candidates[1][2]:.3f})"
                    )
                
                explanation = "; ".join(explanation_parts)
                
                match_result = MatchResult(
                    polymarket_condition_id=pm_market.market_id,
                    kalshi_market_id=best_match.market_id,
                    confidence=best_confidence,
                    signals=best_signals,
                    matching_features={
                        "shared_entities": shared_entities,
                        "polymarket_entities": sorted(list(pm_entities)),
                        "kalshi_entities": sorted(list(kalshi_entities)),
                    },
                    date_diff_days=date_diff,
                    is_ambiguous=is_ambiguous,
                    competing_kalshi_ids=competing_ids,
                    explanation=explanation,
                    polymarket_market=pm_market,
                    kalshi_market=best_match,
                )
                matches.append(match_result)
        
        logger.info(f"Filtered {filtered_count} candidate pairs by pre-filters")
        
        logger.info(f"Found {len(matches)} matches above threshold {min_confidence}")
        
        # Write output
        if output_file:
            output_path = self.output_dir / output_file
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"matches_{timestamp}.json"
        
        self._write_output(matches, polymarket_markets, kalshi_markets, output_path)
        logger.info(f"Output written to: {output_path}")
        
        return matches
    
    def _write_output(
        self,
        matches: List[MatchResult],
        polymarket_markets: List[Market],
        kalshi_markets: List[Market],
        output_path: Path,
    ) -> None:
        """Write match results to JSON file.
        
        Args:
            matches: List of MatchResult objects.
            polymarket_markets: List of all Polymarket markets (for metadata).
            kalshi_markets: List of all Kalshi markets (for metadata).
            output_path: Path to output JSON file.
        """
        output_data = {
            "matches": [match.to_dict(include_markets=False) for match in matches],
            "metadata": {
                "polymarket_markets_count": len(polymarket_markets),
                "kalshi_markets_count": len(kalshi_markets),
                "matches_found": len(matches),
                "run_timestamp": datetime.now().isoformat(),
            },
        }
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

