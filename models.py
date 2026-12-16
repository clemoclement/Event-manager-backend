from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, UniqueConstraint
from database import Base


class RSVP(Base):
    __tablename__ = "rsvps"
    # One RSVP per user per event
    __table_args__ = (
        UniqueConstraint("user_id", "event_id", name="one_rsvp_per_user_per_event"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, nullable=False, index=True)
    event_id = Column(String, nullable=False, index=True)
    status = Column(String, nullable=False)  # "Going" or "Interested"
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # TEMPORARY copy of event details (UTC), so the dashboard works before
    # Member 3's Event model exists. Replace with a ForeignKey to events.id.
    event_title = Column(String, nullable=True)
    event_date = Column(DateTime, nullable=True)
    event_venue = Column(String, nullable=True)