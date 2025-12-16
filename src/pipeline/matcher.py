"""Main matching pipeline orchestration."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ..config import SEMANTIC_MATCH_THRESHOLD, TOP_N_MATCHES_PER_POLYMARKET
from ..confidence.scorer import ConfidenceScorer
from ..extractors.date_features import compute_date_alignment
from ..extractors.embedding_generator import EmbeddingGenerator
from ..matching.match_scorer import MatchScorer
from ..matching.similarity import semantic_similarity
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
        output_dir: Optional[Path] = None,
    ):
        """Initialize matcher with components.
        
        Args:
            embedding_generator: Embedding generator instance. Creates new one if None.
            match_scorer: Match scorer instance. Creates new one if None.
            confidence_scorer: Confidence scorer instance. Creates new one if None.
            output_dir: Directory for output files. Defaults to data/outputs/.
        """
        self.embedding_generator = embedding_generator or EmbeddingGenerator()
        self.match_scorer = match_scorer or MatchScorer()
        self.confidence_scorer = confidence_scorer or ConfidenceScorer()
        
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
        min_confidence: Optional[float] = None,
        output_file: Optional[str] = None,
        top_n: int = TOP_N_MATCHES_PER_POLYMARKET,
    ) -> List[MatchResult]:
        """Match Polymarket markets with Kalshi markets.
        
        RECALL-FIRST MATCHING PASS:
        - Records matches if cosine_similarity >= SEMANTIC_MATCH_THRESHOLD
        - Does NOT require category, market type, or date alignment
        - Outputs top N Kalshi matches per Polymarket market (default: 3)
        - Stores metadata (category, close_time, event_type) as annotations
        
        Args:
            polymarket_markets: List of Polymarket Market objects.
            kalshi_markets: List of Kalshi Market objects.
            min_confidence: Minimum confidence threshold. If None, uses semantic similarity threshold.
            output_file: Optional filename for JSON output. If None, generates timestamped filename.
            top_n: Number of top matches to output per Polymarket market (default: 3).
            
        Returns:
            List of MatchResult objects (top N per Polymarket market).
        """
        # Use semantic similarity threshold if min_confidence not specified
        if min_confidence is None:
            min_confidence = SEMANTIC_MATCH_THRESHOLD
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
        all_similarity_scores = []  # Collect all pairs for debug output
        
        for pm_market in polymarket_markets:
            # Collect all candidate matches with their semantic similarity scores
            candidates = []
            similarity_scores = []  # For logging
            
            for kalshi_market in kalshi_markets:
                # Calculate semantic similarity
                semantic_sim = semantic_similarity(pm_market.embedding, kalshi_market.embedding)
                similarity_scores.append((kalshi_market, semantic_sim))
                
                # RECALL-FIRST: Only check semantic similarity threshold
                if semantic_sim < SEMANTIC_MATCH_THRESHOLD:
                    filtered_count += 1
                    logger.debug(
                        f"Filtered candidate {pm_market.market_id} vs {kalshi_market.market_id}: "
                        f"Semantic similarity {semantic_sim:.3f} < {SEMANTIC_MATCH_THRESHOLD}"
                    )
                    # Still record for debug output
                    all_similarity_scores.append({
                        "polymarket_id": pm_market.market_id,
                        "polymarket_title": pm_market.title,
                        "kalshi_id": kalshi_market.market_id,
                        "kalshi_title": kalshi_market.title,
                        "semantic_similarity": semantic_sim,
                        "filtered": True,
                        "filter_reason": f"Semantic similarity {semantic_sim:.3f} < {SEMANTIC_MATCH_THRESHOLD}",
                    })
                    continue
                
                # Score the candidate (for confidence calculation)
                try:
                    signals = self.match_scorer.score_match(pm_market, kalshi_market)
                    confidence = self.confidence_scorer.calculate_confidence(signals)
                    
                    # Record for debug output
                    all_similarity_scores.append({
                        "polymarket_id": pm_market.market_id,
                        "polymarket_title": pm_market.title,
                        "kalshi_id": kalshi_market.market_id,
                        "kalshi_title": kalshi_market.title,
                        "semantic_similarity": semantic_sim,
                        "entity_overlap": signals.get("entity_overlap_score", 0.0),
                        "date_alignment": signals.get("date_alignment_score", 0.0),
                        "confidence": confidence,
                        "filtered": False,
                    })
                    
                    # Add candidate if similarity >= threshold
                    if semantic_sim >= SEMANTIC_MATCH_THRESHOLD:
                        candidates.append((kalshi_market, signals, confidence, semantic_sim))
                except Exception as e:
                    logger.warning(f"Error scoring match {pm_market.market_id} vs "
                                 f"{kalshi_market.market_id}: {e}")
                    continue
            
            # Log top N most similar Kalshi markets for this Polymarket market
            similarity_scores.sort(key=lambda x: x[1], reverse=True)
            top_similar = similarity_scores[:top_n]
            logger.info(
                f"Top {len(top_similar)} similar Kalshi markets for Polymarket {pm_market.market_id} "
                f"('{pm_market.title[:50]}...'):"
            )
            for idx, (kalshi_market, sim_score) in enumerate(top_similar, 1):
                logger.info(
                    f"  {idx}. Kalshi {kalshi_market.market_id} "
                    f"('{kalshi_market.title[:50]}...'): "
                    f"similarity={sim_score:.3f}"
                )
            
            # Sort candidates by semantic similarity (descending) and take top N
            candidates.sort(key=lambda x: x[3], reverse=True)  # Sort by semantic_sim (index 3)
            top_candidates = candidates[:top_n]
            
            # Create match results for top N candidates
            for kalshi_market, signals, confidence, semantic_sim in top_candidates:
                # Extract matching features for explanation
                pm_entities = pm_market.entities or set()
                kalshi_entities = kalshi_market.entities or set()
                shared_entities = sorted(list(pm_entities & kalshi_entities))
                
                date_diff, _ = compute_date_alignment(pm_market, kalshi_market)
                
                # Generate explanation
                explanation_parts = [
                    f"Semantic similarity: {semantic_sim:.3f}",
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
                
                explanation = "; ".join(explanation_parts)
                
                # Build annotations (metadata, not filters)
                annotations = {
                    "polymarket_category": pm_market.category,
                    "kalshi_category": kalshi_market.category,
                    "polymarket_close_time": (
                        pm_market.close_date.isoformat() if pm_market.close_date else None
                    ),
                    "kalshi_close_time": (
                        kalshi_market.close_date.isoformat() if kalshi_market.close_date else None
                    ),
                }
                
                # Extract event_type from Kalshi event_ticker or use category
                event_type = None
                if kalshi_market.raw_data:
                    event_type = (
                        kalshi_market.raw_data.get("event_ticker") or
                        kalshi_market.raw_data.get("eventTicker") or
                        kalshi_market.category
                    )
                else:
                    event_type = kalshi_market.category
                annotations["event_type"] = event_type
                
                match_result = MatchResult(
                    polymarket_condition_id=pm_market.market_id,
                    kalshi_market_id=kalshi_market.market_id,
                    confidence=confidence,
                    signals=signals,
                    matching_features={
                        "shared_entities": shared_entities,
                        "polymarket_entities": sorted(list(pm_entities)),
                        "kalshi_entities": sorted(list(kalshi_entities)),
                    },
                    annotations=annotations,
                    date_diff_days=date_diff,
                    is_ambiguous=False,  # Not checking ambiguity in recall-first pass
                    competing_kalshi_ids=None,
                    explanation=explanation,
                    polymarket_market=pm_market,
                    kalshi_market=kalshi_market,
                )
                matches.append(match_result)
        
        logger.info(f"Filtered {filtered_count} candidate pairs (semantic similarity < {SEMANTIC_MATCH_THRESHOLD})")
        
        logger.info(f"Found {len(matches)} matches (top {top_n} per Polymarket market, similarity >= {SEMANTIC_MATCH_THRESHOLD})")
        
        # Write main output
        if output_file:
            output_path = self.output_dir / output_file
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"matches_{timestamp}.json"
        
        self._write_output(matches, polymarket_markets, kalshi_markets, output_path)
        logger.info(f"Output written to: {output_path}")
        
        # Write debug output: top 20 highest-similarity pairs globally
        all_similarity_scores.sort(key=lambda x: x.get("semantic_similarity", 0.0), reverse=True)
        top_20 = all_similarity_scores[:20]
        
        debug_output_path = self.output_dir / "debug_top_pairs.json"
        debug_data = {
            "top_20_pairs_by_similarity": top_20,
            "metadata": {
                "total_pairs_evaluated": len(all_similarity_scores),
                "filtered_pairs": sum(1 for p in all_similarity_scores if p.get("filtered", False)),
                "unfiltered_pairs": sum(1 for p in all_similarity_scores if not p.get("filtered", False)),
                "run_timestamp": datetime.now().isoformat(),
            },
        }
        
        with open(debug_output_path, "w", encoding="utf-8") as f:
            json.dump(debug_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Debug output written to: {debug_output_path}")
        logger.info(f"Top similarity score: {top_20[0].get('semantic_similarity', 0.0):.3f} "
                   f"({top_20[0].get('polymarket_title', '')[:40]}... vs {top_20[0].get('kalshi_title', '')[:40]}...)")
        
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

