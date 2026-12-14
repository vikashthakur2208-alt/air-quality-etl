import logging

logger = logging.getLogger(__name__)


def log_quality_report(before: int, after: int) -> None:
    """Report how many rows were dropped by cleaning, and flag heavy losses."""
    dropped = before - after
    pct = (dropped / before * 100) if before else 0
    logger.info("Rows in: %d | Rows out: %d | Dropped: %d (%.1f%%)", before, after, dropped, pct)
    if pct > 20:
        logger.warning("More than 20%% of rows dropped. Investigate the raw data.")
