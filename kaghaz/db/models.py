from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import JSON, DateTime, String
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
