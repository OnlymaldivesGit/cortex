import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class TriggerStatus(str, enum.Enum):
    pending = "pending"
    scored = "scored"
    generating = "generating"
    drafted = "drafted"
    flagged = "flagged"
    discarded = "discarded"


class DraftStatus(str, enum.Enum):
    ready = "ready"
    flagged = "flagged"
    approved = "approved"
    discarded = "discarded"


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_name: Mapped[str] = mapped_column(String, nullable=False)
    canonical_domain: Mapped[str] = mapped_column(String, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc)
    last_triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc)
    total_triggers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    triggers: Mapped[list["TriggerEvent"]] = relationship("TriggerEvent", back_populates="company")

    __table_args__ = (Index("ix_companies_canonical_domain", "canonical_domain", unique=True),)


class TriggerEvent(Base):
    __tablename__ = "trigger_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False)
    status: Mapped[TriggerStatus] = mapped_column(Enum(TriggerStatus), default=TriggerStatus.pending, nullable=False)
    composite_freshness: Mapped[float] = mapped_column(Float, nullable=False)
    signal_count: Mapped[int] = mapped_column(Integer, nullable=False)
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc, onupdate=_now_utc)

    company: Mapped["Company"] = relationship("Company", back_populates="triggers")
    signals: Mapped[list["Signal"]] = relationship("Signal", back_populates="trigger")
    drafts: Mapped[list["DraftEmail"]] = relationship("DraftEmail", back_populates="trigger")

    __table_args__ = (
        Index("ix_trigger_events_status", "status"),
        Index("ix_trigger_events_created_at", "created_at"),
    )


class Signal(Base):
    __tablename__ = "signals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("trigger_events.id"), nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    signal_type: Mapped[str] = mapped_column(String, nullable=False)
    signal_detail: Mapped[str] = mapped_column(String, nullable=False)
    source_url: Mapped[str] = mapped_column(String, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    trigger: Mapped["TriggerEvent"] = relationship("TriggerEvent", back_populates="signals")


class ICPConfig(Base):
    __tablename__ = "icp_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id: Mapped[str] = mapped_column(String, nullable=False)
    config_data: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc, onupdate=_now_utc)

    __table_args__ = (Index("ix_icp_configs_customer_id", "customer_id", unique=True),)


class DraftEmail(Base):
    __tablename__ = "draft_emails"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("trigger_events.id"), nullable=False)
    subject: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(String, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False)
    prospect_name: Mapped[str] = mapped_column(String, nullable=False)
    prospect_role: Mapped[str] = mapped_column(String, nullable=False)
    hook_used: Mapped[str] = mapped_column(String, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, nullable=False)
    grounding_score: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[DraftStatus] = mapped_column(Enum(DraftStatus), default=DraftStatus.ready, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now_utc)

    trigger: Mapped["TriggerEvent"] = relationship("TriggerEvent", back_populates="drafts")
