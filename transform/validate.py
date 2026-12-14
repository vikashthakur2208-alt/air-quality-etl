import logging

logger = logging.getLogger(__name__)


def log_quality_report(before: int, after: int) -> None:
    """Report how many rows were dropped by cleaning, and flag heavy losses."""
    dropped = before - after
    pct = (dropped / before * 100) if before else 0
    logger.info("Rows in: %d | Rows out: %d | Dropped: %d (%.1f%%)", before, after, dropped, pct)
    if pct > 20:
        logger.warning("More than 20%% of rows dropped. Investigate the raw data.")


def build_schema():
    """Pandera schema for cleaned measurements (lazy import keeps the
    module importable even before pandera is installed)."""
    import pandera.pandas as pa

    return pa.DataFrameSchema(
        {
            "location_name": pa.Column(str, nullable=False, checks=pa.Check(lambda s: s.str.strip().ne(""), element_wise=False)),
            "measured_at_utc": pa.Column("datetime64[ns, UTC]", nullable=False, coerce=True),
            "measured_date": pa.Column(object, nullable=False),
            "value": pa.Column(float, nullable=False, coerce=True, checks=[pa.Check.ge(0), pa.Check.le(1000)]),
            "unit": pa.Column(str, nullable=False),
        },
        strict=True,
        ordered=True,
    )


def validate_schema(df):
    """Validate a cleaned DataFrame against the pandera schema.

    Raises pandera.errors.SchemaError on nulls, wrong types/timezone,
    or values outside the valid 0-1000 range. Returns the validated frame.
    """
    return build_schema().validate(df, lazy=True)
