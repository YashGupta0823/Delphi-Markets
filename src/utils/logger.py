"""Logging configuration for the matching system."""

import logging
import sys
from typing import Optional


def setup_logger(
    name: str = "polymarket_kalshi_matching",
    level: int = logging.INFO,
    format_string: Optional[str] = None,
) -> logging.Logger:
    """Set up and configure a logger.
    
    Args:
        name: Logger name.
        level: Logging level (default: INFO).
        format_string: Custom format string. If None, uses default format.
        
    Returns:
        Configured logger instance.
    """
    if format_string is None:
        format_string = (
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
    
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Avoid adding handlers multiple times
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        formatter = logging.Formatter(format_string)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    
    return logger

