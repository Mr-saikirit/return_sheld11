from datetime import datetime, timezone
from sqlalchemy import Column, DateTime


class TimestampMixin:
    """Provides self-updating created_at and updated_at datetime timestamps."""
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
