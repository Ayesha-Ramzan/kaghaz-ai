"""FastAPI app. Run: `uvicorn --factory kaghaz.api.main:create_app`."""

import asyncio
import logging
import secrets
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from kaghaz.api.gas_history import previous_month_finding
from kaghaz.api.paperless_sync import sync_custom_fields
from kaghaz.api.summary import Summary, summarize
from kaghaz.checks import run_checks
from kaghaz.config import Settings, get_settings
from kaghaz.db import Document, DocumentStatus, Reminder, make_sessionmaker
from kaghaz.extract import DocumentType, RenderError, extract_document
from kaghaz.extract.questions import (
    DOCUMENT_NAMES,
    MAX_QUESTION_CHARS,
    QuestionLocale,
    RentAnswer,
    answer_question,
)
from kaghaz.llm import GeminiClient, LLMError
from kaghaz.paperless import (
    PaperlessClient,
    PaperlessError,
    PaperlessTaskFailed,
    PaperlessTaskTimeout,
)
from kaghaz.reminders import DiscordNotifier, reminder_loop
from kaghaz.schemas.gas import GasBill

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
    type: str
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


async def finish_ingest(app: FastAPI, document_id: int) -> None:
    """Wait for Paperless to consume the upload and record the outcome."""
    settings: Settings = app.state.settings
    with app.state.sessions() as session:
        row = session.get_one(Document, document_id)
        task_id, document_type = row.paperless_task_id, row.type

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
        fields, findings, skipped = await extract_from_paperless(
            app, document_id, doc_id, document_type
        )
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
            document.fields = fields
            document.findings = findings
            document.skipped_pages = skipped
    log.info("document %s ingest finished: %s", document_id, error or "ready")
    # After the save, so a slow or broken Paperless never holds back the result.
    if not error:
        await sync_custom_fields(
            app.state.paperless, settings, document_id, doc_id, document_type, fields
        )


async def extract_from_paperless(
    app: FastAPI, document_id: int, doc_id: int, document_type: DocumentType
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
        # Debit rows are only an input to the bank checks; they are not stored.
        checked = run_checks(result.bill, debits=result.debits)
        findings = [finding.model_dump(mode="json") for finding in checked]
    except Exception as exc:  # noqa: BLE001 - findings are a bonus, not worth losing the fields
        # Only the class name: findings hold bill values and quotes.
        log.error("checks crashed: %s", type(exc).__name__)
        findings = []
    if isinstance(result.bill, GasBill):
        # Separate from the block above: it reads other rows, and a problem there
        # must not cost this bill its own findings.
        try:
            finding = previous_month_finding(app.state.sessions, document_id, result.bill)
            findings.append(finding.model_dump(mode="json"))
        except Exception as exc:  # noqa: BLE001
            log.error("previous month check crashed: %s", type(exc).__name__)
    return result.bill.model_dump(mode="json"), findings, result.skipped


router = APIRouter(dependencies=[Depends(require_token)])


@router.post("/documents", status_code=202, response_model=DocumentOut)
async def create_document(
    file: UploadFile,
    request: Request,
    background: BackgroundTasks,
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
        document = Document(paperless_task_id=task_id, type=document_type)
        session.add(document)
    background.add_task(finish_ingest, request.app, document.id)
    return document


class DocumentRow(BaseModel):
    id: int
    type: str
    status: DocumentStatus
    error: str | None
    created_at: datetime
    summary: Summary | None

    @field_validator("created_at")
    @classmethod
    def as_utc(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class DocumentPage(BaseModel):
    items: list[DocumentRow]
    # Pass as `before_id` for the next page; null when there is nothing older.
    next_cursor: int | None


@router.get("/documents", response_model=DocumentPage)
def list_documents(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    # The upper bound is SQLite's: a larger number would be a 500, not a 422.
    before_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    # The History page shows one section per type; a bad type is a 422.
    document_type: Annotated[DocumentType | None, Query(alias="type")] = None,
):
    query = select(Document).order_by(Document.id.desc()).limit(limit + 1)
    if before_id is not None:
        query = query.where(Document.id < before_id)
    if document_type is not None:
        query = query.where(Document.type == document_type)
    with request.app.state.sessions() as session:
        rows = session.scalars(query).all()
    items = [
        DocumentRow(
            id=d.id,
            type=d.type,
            status=d.status,
            error=d.error,
            created_at=d.created_at,
            summary=summarize(d),
        )
        for d in rows[:limit]
    ]
    return DocumentPage(items=items, next_cursor=items[-1].id if len(rows) > limit else None)


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, request: Request):
    with request.app.state.sessions() as session:
        document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    return document


class QuestionIn(BaseModel):
    question: str = Field(max_length=MAX_QUESTION_CHARS)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the question is blank")
        return value.strip()


class AssistantQuestionIn(QuestionIn):
    locale: QuestionLocale = "ur"


@router.post("/documents/{document_id}/questions", response_model=RentAnswer)
async def ask_question(document_id: int, body: QuestionIn, request: Request):
    return await _ask_about_document(document_id, body, request)


@router.post("/documents/{document_id}/assistant", response_model=RentAnswer)
async def ask_assistant(document_id: int, body: AssistantQuestionIn, request: Request):
    return await _ask_about_document(document_id, body, request, locale=body.locale)


async def _ask_about_document(
    document_id: int, body: QuestionIn, request: Request, *, locale: QuestionLocale | None = None
) -> RentAnswer:
    """Answer from this one document. Questions and answers are not stored or logged."""
    app = request.app
    with app.state.sessions() as session:
        document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    if locale is None and (document.type != "rent_agreement" or document.status != DocumentStatus.READY):
        raise HTTPException(409, "Questions need a rent agreement that is ready")
    if locale is not None and (
        document.type not in DOCUMENT_NAMES
        or document.status != DocumentStatus.READY
        or document.paperless_id is None
    ):
        raise HTTPException(409, "The assistant needs a document that has been read")
    try:
        source = await app.state.paperless.get_document(document.paperless_id)
        options = {} if locale is None else {"document_type": document.type, "locale": locale}
        return await asyncio.to_thread(
            answer_question,
            source.content,
            body.question,
            client=app.state.llm,
            model=app.state.settings.kaghaz_model,
            **options,
        )
    except PaperlessError:
        raise HTTPException(502, "Document storage is unavailable") from None
    except Exception as exc:  # noqa: BLE001 - a traceback here could quote the document
        log.warning("question on document %s failed: %s", document_id, type(exc).__name__)
        raise HTTPException(502, "The document could not be searched") from None


class ReminderOut(BaseModel):
    """Deliberately without amounts or dates of the bill: it only shows the schedule."""

    id: int
    document_id: int
    kind: str
    send_on: date
    sent: bool


@router.get("/reminders", response_model=list[ReminderOut])
def list_reminders(request: Request):
    with request.app.state.sessions() as session:
        rows = session.scalars(select(Reminder).order_by(Reminder.send_on, Reminder.id)).all()
    return [
        ReminderOut(
            id=r.id,
            document_id=r.document_id,
            kind=r.kind,
            send_on=r.send_on,
            sent=r.sent_at is not None,
        )
        for r in rows
    ]


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    app.state.sessions = make_sessionmaker(settings.database_url)
    key = settings.gemini_api_key.get_secret_value()
    app.state.llm = GeminiClient(api_key=key) if key else None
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
