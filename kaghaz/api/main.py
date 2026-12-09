"""FastAPI app. Run: `uvicorn --factory kaghaz.api.main:create_app`."""

import asyncio
import logging
import secrets
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Annotated

import anthropic
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from kaghaz.checks import run_checks
from kaghaz.checks.bank import bank_findings
from kaghaz.checks.gas import check_gas_history, check_printed_surcharge
from kaghaz.config import Settings, get_settings
from kaghaz.db import Document, DocumentStatus, Reminder, make_sessionmaker
from kaghaz.extract import RenderError, extract_document
from kaghaz.extract.document import DocumentType
from kaghaz.extract.questions import Answer, answer_question
from kaghaz.llm import LLMError
from kaghaz.paperless import (
    PaperlessClient,
    PaperlessError,
    PaperlessTaskFailed,
    PaperlessTaskTimeout,
)
from kaghaz.reminders import DiscordNotifier, reminder_loop
from kaghaz.schemas.gas import GasBill
from kaghaz.schemas.electricity import ElectricityBill
from kaghaz.schemas.household import BankStatement

log = logging.getLogger(__name__)

# Decided by the file's first bytes; the client's name and Content-Type are not trusted.
FILE_TYPES = (
    (b"%PDF-", "pdf", "application/pdf"),
    (b"\xff\xd8\xff", "jpg", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png", "image/png"),
)
# Room for multipart boundaries and headers around the file itself.
MULTIPART_OVERHEAD = 64 * 1024


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    paperless_id: int | None
    type: str | None
    status: DocumentStatus
    error: str | None
    created_at: datetime
    # Each field is {value, evidence: {page, quote}, missing_reason}; null until ready.
    fields: dict[str, dict] | None = None
    # One entry per check (code, severity, status, confidence, title, evidence);
    # empty while processing and for rows from before checks existed.
    findings: list[dict] = []
    skipped_pages: int = 0

    @field_validator("findings", mode="before")
    @classmethod
    def no_findings_yet(cls, value: list | None) -> list:
        return value or []

    @field_validator("created_at")
    @classmethod
    def as_utc(cls, value: datetime) -> datetime:
        # SQLite drops the timezone; we only ever store UTC.
        return value if value.tzinfo else value.replace(tzinfo=UTC)


bearer = HTTPBearer(auto_error=False)


def require_token(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    expected = request.app.state.settings.kaghaz_api_token.get_secret_value()
    if not expected:
        raise HTTPException(503, "API token is not configured")
    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode(), expected.encode()
    ):
        raise HTTPException(401, "Invalid or missing token", {"WWW-Authenticate": "Bearer"})


class ExtractFailed(Exception):
    """The document could not be read as a bill (carries no detail on purpose)."""


async def sync_paperless_fields(
    app: FastAPI, doc_id: int, fields: dict, document_type: DocumentType
) -> None:
    settings: Settings = app.state.settings
    values = {
        field_id: value
        for field_id, value in (
            (settings.paperless_due_date_field_id, fields.get("due_date", {}).get("value")),
            (settings.paperless_amount_field_id, fields.get("amount_within_due_date", {}).get("value")),
            (settings.paperless_type_field_id, document_type),
        )
        if field_id is not None and value is not None
    }
    if values:
        try:
            await app.state.paperless.set_custom_fields(doc_id, values)
        except (PaperlessError, ValueError, TypeError, KeyError) as exc:
            log.warning("Paperless custom fields sync failed: %s", type(exc).__name__)


async def finish_ingest(app: FastAPI, document_id: int) -> None:
    """Wait for Paperless to consume the upload and record the outcome."""
    settings: Settings = app.state.settings
    with app.state.sessions() as session:
        document = session.get_one(Document, document_id)
        task_id = document.paperless_task_id
        document_type = document.type or "electricity_bill"

    fields, findings, skipped, error = None, [], 0, None
    try:
        with app.state.sessions() as session:
            doc_id = session.get_one(Document, document_id).paperless_id
        if doc_id is None:
            doc_id = await app.state.paperless.wait_task(
                task_id,
                timeout=settings.ocr_timeout_seconds,
                interval=settings.ocr_poll_seconds,
            )
            # Saved before extraction so a restart resumes at extraction, not OCR.
            with app.state.sessions.begin() as session:
                session.get_one(Document, document_id).paperless_id = doc_id
        fields, findings, skipped = await extract_from_paperless(app, doc_id, document_type)
        await sync_paperless_fields(app, doc_id, fields, document_type)
    except PaperlessTaskTimeout:
        error = "ocr_timeout"
    except PaperlessTaskFailed as exc:
        error = "duplicate" if exc.duplicate_of else "ocr_failed"
    except PaperlessError:
        error = "paperless_error"
    except ExtractFailed:
        error = "extract_failed"
    except Exception as exc:  # noqa: BLE001 - a document must never stay "processing"
        # Only the class name: a parsing error message can quote document text.
        log.error("ingest of document %s crashed: %s", document_id, type(exc).__name__)
        error = "internal_error"

    with app.state.sessions.begin() as session:
        document = session.get_one(Document, document_id)
        document.error = error
        if error:
            document.status = DocumentStatus.FAILED
        else:
            document.status = DocumentStatus.READY
            document.type = document_type
            document.fields = fields
            document.findings = findings
            document.skipped_pages = skipped
    log.info("document %s ingest finished: %s", document_id, error or "ready")


def gas_findings(app: FastAPI, bill: GasBill) -> list:
    findings = [check_printed_surcharge(bill)]
    company, account, month = bill.company.value, bill.consumer_number.value, bill.billing_month.value
    if not company or not account or not month or bill.energy_mmbtu.value is None:
        return findings
    previous_year = month.year - 1 if month.month == 1 else month.year
    previous_month = 12 if month.month == 1 else month.month - 1
    expected_month = month.replace(year=previous_year, month=previous_month).isoformat()
    with app.state.sessions() as session:
        previous = session.scalar(
            select(Document).where(
                Document.status == DocumentStatus.READY,
                Document.type == "gas_bill",
                func.lower(Document.fields["company"]["value"].as_string()) == company.lower(),
                Document.fields["consumer_number"]["value"].as_string() == account,
                Document.fields["billing_month"]["value"].as_string() == expected_month,
                Document.fields["energy_mmbtu"]["value"].as_string().is_not(None),
            ).order_by(Document.id.desc()).limit(1)
        )
    if previous is not None:
        finding = check_gas_history(bill, GasBill.model_validate(previous.fields), previous.id)
        if finding is not None:
            findings.append(finding)
    return findings


async def extract_from_paperless(
    app: FastAPI, doc_id: int, document_type: DocumentType,
) -> tuple[dict, list[dict], int]:
    """Read the bill; returns JSON-ready fields and findings, and the unread page count."""
    paperless: PaperlessClient = app.state.paperless
    document = await paperless.get_document(doc_id)
    original = await paperless.download(doc_id)
    # The SDK call is synchronous and slow; keep it off the event loop.
    try:
        result = await asyncio.to_thread(
            extract_document,
            original.content,
            document.mime_type or original.content_type,
            document.content,
            client=app.state.llm,
            model=app.state.settings.kaghaz_model,
            document_type=document_type,
        )
    except (RenderError, ValueError, LLMError):
        # Not chained and not logged: the message can come from parsing the
        # document's content. Only these calls can raise ValueError for a bad
        # document; a malformed Paperless reply stays "internal_error".
        raise ExtractFailed from None
    try:
        if isinstance(result.bill, GasBill):
            checks = gas_findings(app, result.bill)
        elif isinstance(result.bill, ElectricityBill):
            checks = run_checks(result.bill)
        elif isinstance(result.bill, BankStatement):
            checks = bank_findings(result.bill, result.debits)
        else:
            checks = []
        findings = [finding.model_dump(mode="json") for finding in checks]
    except Exception as exc:  # noqa: BLE001 - findings are a bonus, not worth losing the fields
        # Only the class name: findings hold bill values and quotes.
        log.error("checks crashed: %s", type(exc).__name__)
        findings = []
    return result.bill.model_dump(mode="json"), findings, result.skipped


router = APIRouter(dependencies=[Depends(require_token)])


@router.post("/documents", status_code=202, response_model=DocumentOut)
async def create_document(
    file: UploadFile, request: Request, background: BackgroundTasks,
    document_type: Annotated[DocumentType, Form()] = "electricity_bill",
):
    limit = request.app.state.settings.max_upload_bytes
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "File is too large")
    for magic, extension, content_type in FILE_TYPES:
        if content.startswith(magic):
            break
    else:
        raise HTTPException(415, "Only PDF, JPG and PNG files are accepted")

    try:
        # A fixed name: user file names often contain names or account numbers.
        task_id = await request.app.state.paperless.upload(
            content, f"document.{extension}", content_type
        )
    except PaperlessError as exc:
        log.warning("upload to Paperless failed: %s", exc)
        raise HTTPException(502, "Document storage is unavailable") from exc

    with request.app.state.sessions.begin() as session:
        document = Document(
            paperless_task_id=task_id, type=None if document_type == "electricity_bill" else document_type,
        )
        session.add(document)
    background.add_task(finish_ingest, request.app, document.id)
    return document


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, request: Request):
    with request.app.state.sessions() as session:
        document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    return document


class QuestionIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@router.post("/documents/{document_id}/questions", response_model=Answer)
async def ask_rent_question(document_id: int, question: QuestionIn, request: Request):
    app = request.app
    with app.state.sessions() as session:
        document = session.get(Document, document_id)
    if (
        document is None or document.type != "rent_agreement"
        or document.status != DocumentStatus.READY or document.paperless_id is None
    ):
        raise HTTPException(404, "Rent agreement not found")
    if not question.question.strip():
        raise HTTPException(422, "Question cannot be blank")
    try:
        source = await app.state.paperless.get_document(document.paperless_id)
        return await asyncio.to_thread(
            answer_question, source.content, question.question.strip(),
            client=app.state.llm, model=app.state.settings.kaghaz_model,
        )
    except (PaperlessError, LLMError):
        raise HTTPException(502, "The agreement could not be searched") from None


class ReminderOut(BaseModel):
    """Deliberately without amounts or dates of the bill: it only shows the schedule."""

    id: int
    document_id: int
    send_on: date
    sent: bool
    kind: str | None = Field(default=None, exclude_if=lambda value: value is None)


@router.get("/reminders", response_model=list[ReminderOut])
def list_reminders(request: Request):
    with request.app.state.sessions() as session:
        rows = session.scalars(select(Reminder).order_by(Reminder.send_on, Reminder.id)).all()
    return [
        ReminderOut(
            id=r.id, document_id=r.document_id, send_on=r.send_on, sent=r.sent_at is not None,
            kind=None if r.kind == "bill" else r.kind,
        )
        for r in rows
    ]


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    app.state.sessions = make_sessionmaker(settings.database_url)
    key = settings.anthropic_api_key.get_secret_value()
    app.state.llm = anthropic.Anthropic(api_key=key) if key else None
    app.state.paperless = PaperlessClient(
        settings.paperless_url, settings.paperless_token.get_secret_value()
    )
    # Uploads that were still being processed when the server stopped.
    with app.state.sessions() as session:
        pending = session.scalars(
            select(Document.id).where(Document.status == DocumentStatus.PROCESSING)
        ).all()
    resumed = [asyncio.create_task(finish_ingest(app, document_id)) for document_id in pending]
    webhook = settings.discord_webhook_url.get_secret_value()
    # No webhook: reminders are still planned (visible in /reminders), just not sent.
    app.state.notifier = DiscordNotifier(webhook) if webhook else None
    scheduler = asyncio.create_task(
        reminder_loop(app.state.sessions, settings, app.state.notifier, app.state.clock)
    )
    try:
        yield
    finally:
        scheduler.cancel()
        for task in resumed:
            task.cancel()
        await asyncio.gather(scheduler, *resumed, return_exceptions=True)
        if app.state.notifier:
            await app.state.notifier.aclose()
        await app.state.paperless.aclose()
        if app.state.llm:
            app.state.llm.close()
        app.state.sessions.kw["bind"].dispose()


def create_app(
    settings: Settings | None = None, *, clock: Callable[[], datetime] | None = None
) -> FastAPI:
    """`clock` returns the current aware time; tests inject it for the reminders."""
    app = FastAPI(title="Kaghaz AI", lifespan=lifespan)
    app.state.settings = settings or get_settings()
    app.state.clock = clock or (lambda: datetime.now(UTC))

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        # Checked before parsing, so a huge body is never spooled to disk.
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if not length.isdigit():
                return JSONResponse({"detail": "Content-Length required"}, 411)
            if int(length) > app.state.settings.max_upload_bytes + MULTIPART_OVERHEAD:
                return JSONResponse({"detail": "File is too large"}, 413)
        return await call_next(request)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    return app
