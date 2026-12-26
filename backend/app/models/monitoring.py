from datetime import datetime

from sqlalchemy import (JSON, Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, String,
                        Text, UniqueConstraint, text)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base, UTCDateTime, utcnow


class MonitoringCheck(Base):
    __tablename__ = "monitoring_checks"
    __table_args__ = (
        CheckConstraint("check_type IN ('icmp','dns','http')", name="type"),
        CheckConstraint("runner IN ('local','agent')", name="runner"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    check_type: Mapped[str] = mapped_column(String(10))
    target: Mapped[str] = mapped_column(String(500))
    resolver: Mapped[str | None] = mapped_column(String(100))
    expected_status: Mapped[int | None] = mapped_column(Integer)
    runner: Mapped[str] = mapped_column(String(10), default="local")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    interval_seconds: Mapped[int] = mapped_column(Integer)
    timeout_seconds: Mapped[float] = mapped_column(Float)
    retries: Mapped[int] = mapped_column(Integer)
    # Rolling state maintained by the incident service
    last_status: Mapped[str | None] = mapped_column(String(10))
    last_run_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    first_failure_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    consecutive_successes: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    device: Mapped["Device"] = relationship(back_populates="checks")  # noqa: F821


class MonitoringResult(Base):
    __tablename__ = "monitoring_results"
    __table_args__ = (
        UniqueConstraint("check_id", "timestamp", name="uq_result_check_time"),
        Index("ix_results_device_time", "device_id", "timestamp"),
        CheckConstraint("status IN ('up','down','unknown')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    check_id: Mapped[int] = mapped_column(ForeignKey("monitoring_checks.id", ondelete="CASCADE"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    status: Mapped[str] = mapped_column(String(10))
    latency_ms: Mapped[float | None] = mapped_column(Float)
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index("uq_incident_open_check", "check_id", unique=True,
              sqlite_where=text("status = 'open'"), postgresql_where=text("status = 'open'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    check_id: Mapped[int] = mapped_column(ForeignKey("monitoring_checks.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(300))
    severity: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_failure_at: Mapped[datetime] = mapped_column(UTCDateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolution: Mapped[str | None] = mapped_column(String(100))
    failure_count: Mapped[int] = mapped_column(Integer, default=1)


class DiagnosticFinding(Base):
    __tablename__ = "diagnostic_findings"
    __table_args__ = (
        Index("uq_finding_active", "fingerprint", unique=True,
              sqlite_where=text("status = 'active'"), postgresql_where=text("status = 'active'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(300))
    rule_id: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(300))
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id", ondelete="SET NULL"))
    confidence: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10), default="active", index=True)
    # reasoning, supporting, contradicting, missing, recommendations, affected_devices, incident_ids
    body: Mapped[dict] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    cleared_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
