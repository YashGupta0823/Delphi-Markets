"""Embedding generation for semantic similarity matching."""

import hashlib
import logging
import pickle
from pathlib import Path
from typing import Optional

import numpy as np
from sentence_transformers import SentenceTransformer

from ..models.market import Market
from .text_processor import TextProcessor

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """Generates semantic embeddings for markets using sentence transformers.
    
    Caches embeddings to disk to avoid recomputation across runs.
    Uses sentence-transformers/all-MiniLM-L6-v2 model for embeddings.
    """
    
    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        cache_dir: Optional[Path] = None,
    ):
        """Initialize embedding generator.
        
        Args:
            model_name: Name of the sentence transformer model to use.
            cache_dir: Directory to cache embeddings. Defaults to data/cache/embeddings.
        """
        self.model_name = model_name
        logger.info(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        
        # Set up cache directory
        if cache_dir is None:
            project_root = Path(__file__).parent.parent.parent
            cache_dir = project_root / "data" / "cache" / "embeddings"
        
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Embedding cache directory: {self.cache_dir}")
    
    def generate_embedding(self, market: Market, use_cache: bool = True) -> np.ndarray:
        """Generate embedding for a market.
        
        Generates embedding from title + description. Uses cache if available.
        
        Args:
            market: Market object to generate embedding for.
            use_cache: If True, check cache before generating.
            
        Returns:
            Embedding vector as numpy array (384-dimensional for MiniLM-L6-v2).
        """
        # Check cache first
        if use_cache:
            cached_embedding = self._load_from_cache(market)
            if cached_embedding is not None:
                logger.debug(f"Using cached embedding for {market.platform}:{market.market_id}")
                return cached_embedding
        
        # Generate embedding from enriched text
        text = self._build_embedding_text(market)
        embedding = self.model.encode(text, convert_to_numpy=True)
        
        # Save to cache
        if use_cache:
            self._save_to_cache(market, embedding)
        
        return embedding
    
    def generate_embeddings_batch(self, markets: list[Market], use_cache: bool = True) -> list[np.ndarray]:
        """Generate embeddings for multiple markets efficiently.
        
        Processes markets in batch for better performance.
        Still respects individual cache entries.
        
        Args:
            markets: List of Market objects.
            use_cache: If True, check cache before generating.
            
        Returns:
            List of embedding vectors.
        """
        # Separate markets into cached and uncached
        uncached_markets = []
        embeddings = []
        
        for market in markets:
            if use_cache:
                cached = self._load_from_cache(market)
                if cached is not None:
                    embeddings.append(cached)
                    continue
            
            uncached_markets.append(market)
        
        # Generate embeddings for uncached markets in batch
        if uncached_markets:
            texts = [
                self._build_embedding_text(m)
                for m in uncached_markets
            ]
            batch_embeddings = self.model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
            
            # Save to cache and add to results
            for market, embedding in zip(uncached_markets, batch_embeddings):
                if use_cache:
                    self._save_to_cache(market, embedding)
                embeddings.append(embedding)
        
        return embeddings
    
    def _build_embedding_text(self, market: Market) -> str:
        """Build enriched text for embedding generation.
        
        Creates a structured text string with title, description, category, and type
        to provide more context for semantic matching.
        
        Args:
            market: Market object.
            
        Returns:
            Enriched text string for embedding.
        """
        parts = []
        
        if market.platform == "polymarket":
            parts.append(f"Title: {market.title}")
            if market.description:
                parts.append(f"Description: {market.description}")
            if market.category:
                parts.append(f"Category: {market.category}")
            # Market type: binary (Yes/No) is implicit
            parts.append("Market type: binary")
        elif market.platform == "kalshi":
            parts.append(f"Title: {market.title}")
            if market.description:
                parts.append(f"Description: {market.description}")
            # Extract event_ticker from raw_data if available
            event_ticker = market.raw_data.get("event_ticker") or market.raw_data.get("eventTicker")
            if event_ticker:
                parts.append(f"Event: {event_ticker}")
            if market.category:
                parts.append(f"Category: {market.category}")
            # Resolution source or rules
            if market.resolution_source:
                parts.append(f"Resolution source: {market.resolution_source}")
            elif market.raw_data.get("rules"):
                parts.append(f"Rules: {market.raw_data.get('rules')}")
        
        return ". ".join(parts) if parts else market.title
    
    def _get_cache_key(self, market: Market) -> str:
        """Generate cache key for a market.
        
        Uses platform, market_id, and text hash to create unique key.
        
        Args:
            market: Market object.
            
        Returns:
            Cache key string.
        """
        text = self._build_embedding_text(market)
        text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
        return f"{market.platform}_{market.market_id}_{text_hash}"
    
    def _get_cache_path(self, market: Market) -> Path:
        """Get cache file path for a market.
        
        Args:
            market: Market object.
            
        Returns:
            Path to cache file.
        """
        cache_key = self._get_cache_key(market)
        return self.cache_dir / f"{cache_key}.pkl"
    
    def _load_from_cache(self, market: Market) -> Optional[np.ndarray]:
        """Load embedding from cache if it exists.
        
        Args:
            market: Market object.
            
        Returns:
            Cached embedding array or None if not found.
        """
        cache_path = self._get_cache_path(market)
        if not cache_path.exists():
            return None
        
        try:
            with open(cache_path, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            logger.warning(f"Failed to load cache for {market.market_id}: {e}")
            return None
    
    def _save_to_cache(self, market: Market, embedding: np.ndarray) -> None:
        """Save embedding to cache.
        
        Args:
            market: Market object.
            embedding: Embedding vector to cache.
        """
        cache_path = self._get_cache_path(market)
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump(embedding, f)
        except Exception as e:
            logger.warning(f"Failed to save cache for {market.market_id}: {e}")

