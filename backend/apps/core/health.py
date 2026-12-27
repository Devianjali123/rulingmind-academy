"""Health checks. Results are deliberately minimal: no versions, hostnames,
database names, usernames or error messages are ever returned."""

from __future__ import annotations

import logging

from django.db import connections

logger = logging.getLogger(__name__)


def check_database(alias: str = "default") -> bool:
    """Return True if a trivial query succeeds on the given database."""
    try:
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
        return row is not None and row[0] == 1
    except Exception as exc:  # any failure means "unavailable"
        # Log only the exception type: MySQL error messages can include the
        # database user name, which must not leak into shared logs.
        logger.warning("Database health check failed (%s).", type(exc).__name__)
        return False
