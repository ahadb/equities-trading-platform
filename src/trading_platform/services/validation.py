"""Validation rules for trade booking"""

from typing import Optional

import psycopg2
from psycopg2.extensions import connection

from ..logging_config import get_logger

logger = get_logger(__name__)

# In-memory caches for validation (in production, these would be in DB or external service)
_VALID_BOOKS = {"BOOK1", "BOOK2", "PROP_BOOK", "CLIENT_BOOK"}  # Example books
_VALID_SYMBOLS = {"AAPL", "MSFT", "GOOGL", "TSLA", "NVDA"}  # Example symbols


def validate_book_id(book_id: str, conn: Optional[connection] = None) -> bool:
    """
    Validate that book_id exists and is active.

    Args:
        book_id: Book identifier to validate
        conn: Optional database connection (for future DB-based validation)

    Returns:
        True if valid, False otherwise

    Raises:
        ValueError: If book_id is invalid
    """
    # For MVP: Check against in-memory set
    # In production: Query books table
    if book_id not in _VALID_BOOKS:
        raise ValueError(f"Invalid book_id: {book_id}. Book does not exist or is not active.")
    return True


def validate_symbol(symbol: str, conn: Optional[connection] = None) -> bool:
    """
    Validate that symbol exists and is tradable.

    Args:
        symbol: Symbol to validate
        conn: Optional database connection (for future DB-based validation)

    Returns:
        True if valid, False otherwise

    Raises:
        ValueError: If symbol is invalid or not tradable
    """
    # For MVP: Check against in-memory set
    # In production: Query security master table, check trading status, market hours, etc.
    if symbol not in _VALID_SYMBOLS:
        raise ValueError(f"Invalid symbol: {symbol}. Symbol does not exist or is not tradable.")
    return True

