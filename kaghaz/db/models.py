from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class DocumentStatus(StrEnum):
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Null until Paperless has consumed the upload.
    paperless_id: Mapped[int | None] = mapped_column(unique=True)
    # Kept so that polling can resume after a restart.
    paperless_task_id: Mapped[str] = mapped_column(String(64))
    type: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default=DocumentStatus.PROCESSING)
    error: Mapped[str | None] = mapped_column(String(32))
    # The extracted bill as JSON (`ElectricityBill.model_dump(mode="json")`), so
    # money and quantities stay decimal strings, never floats. Null until ready.
    fields: Mapped[dict | None] = mapped_column(JSON)
    # `Finding.model_dump(mode="json")` per check; null on rows from before checks existed.
    findings: Mapped[list | None] = mapped_column(JSON)
    # PDF pages beyond the extract page cap that were never read.
    skipped_pages: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    # Set once the reminder planner has looked at this ready document, whether or
    # not it found a due date, so it is not re-read on every tick.
    reminders_planned: Mapped[bool] = mapped_column(default=False, server_default="0")


class Reminder(Base):
    __tablename__ = "reminders"
    # The guard against duplicates: planning the same document twice (a restart in
    # the middle of planning, say) cannot create a second reminder for a day.
    __table_args__ = (
        UniqueConstraint("document_id", "send_on", "kind", "due_date", name="uq_reminders_schedule"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    kind: Mapped[str] = mapped_column(String(16), default="bill", server_default="bill")
    due_date: Mapped[date] = mapped_column(Date)
    # A calendar date in Asia/Karachi; the message goes out at 09:00 that day.
    send_on: Mapped[date] = mapped_column(Date)
    # Set only after the webhook accepted the message.
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Attempts made, counted before sending so a crash mid-send still uses one.
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    # Earliest time of the next attempt (retry gap, or Discord's retry_after).
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
