/**
 * The only way the browser talks to the API. It calls our own Next.js routes,
 * which add the token (see proxy.ts). Shapes follow kb/modules/api.md.
 */

import {
  documentType,
  TYPE_FIELDS,
  type Bill,
  type BillFieldName,
  type DocumentType,
  type Field,
  type Finding,
} from "./bill";
import { DEFAULT_LOCALE, t, type Locale, type MessageKey } from "./i18n";

export type DocumentStatus = "processing" | "ready" | "failed";

export interface ApiDocument {
  id: number;
  paperless_id: number | null;
  type: string | null;
  status: DocumentStatus;
  /** ocr_failed, ocr_timeout, duplicate, paperless_error, extract_failed, internal_error */
  error: string | null;
  created_at: string;
  /** null until `ready`, and for rows that became ready before extraction existed. */
  fields: Bill | null;
  findings: Finding[];
  /** Findings the server sent that this app could not understand. */
  dropped_findings: number;
  /** PDF pages that were never read; above 0 means amounts may be missing. */
  skipped_pages: number;
}

export interface HistoryEntry {
  id: number;
  type: string | null;
  status: DocumentStatus;
  created_at: string;
  summary: {
    title: string | null;
    billing_month: string | null;
    due_date: string | null;
    amount: string | null;
    flagged: number;
  } | null;
}

export interface DocumentPage {
  items: HistoryEntry[];
  next_cursor: number | null;
}

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const API_UNREACHABLE = "api_unreachable";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly unreachable = false,
  ) {
    super(`API request failed (${status})`);
  }
}

/**
 * One entry per bill field. A key the server did not send, or a malformed
 * entry, becomes "not read" with a reason: never a blank or an invented value.
 */
function readFields(raw: unknown, type: DocumentType): Bill | null {
  if (typeof raw !== "object" || raw === null) return null;
  const entries = raw as Record<string, Partial<Field> | null>;
  return Object.fromEntries(
    TYPE_FIELDS[type].map((name) => {
      const entry = entries[name];
      const value = typeof entry?.value === "string" ? entry.value : null;
      const evidence = value !== null && entry?.evidence ? entry.evidence : null;
      const reason = typeof entry?.missing_reason === "string" ? entry.missing_reason : null;
      const field: Field = {
        value,
        evidence,
        missing_reason: value === null ? (reason ?? "not returned by the server") : null,
      };
      if (value === null && entry?.not_printed === true) field.not_printed = true;
      return [name, field];
    }),
  ) as Bill;
}

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null;
const isOneOf = <T extends string>(options: readonly T[], value: unknown): value is T =>
  options.includes(value as T);
const isStrings = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");

function readItem(
  raw: unknown,
  known: readonly BillFieldName[],
): Finding["evidence"]["items"][number] | null {
  if (!isObject(raw)) return null;
  const { field, value, page, quote, document_id } = raw;
  if (!isOneOf(known, field)) return null;
  // A number here would already have been through float: refuse it.
  if (typeof value !== "string" || typeof quote !== "string") return null;
  if (typeof page !== "number") return null;
  if (document_id === undefined || document_id === null) return { field, value, page, quote };
  // It becomes a link, so nothing but a plain id is accepted.
  if (typeof document_id !== "number" || !Number.isSafeInteger(document_id) || document_id < 1) {
    return null;
  }
  return { field, value, page, quote, document_id };
}

/**
 * A finding we do not fully understand is dropped: showing part of one could
 * turn "wrong" or "could not check" into something that reads like a pass.
 */
function readFinding(raw: unknown, known: readonly BillFieldName[]): Finding | null {
  if (!isObject(raw) || !isObject(raw.evidence)) return null;
  const { code, severity, status, confidence, title } = raw;
  const { items, arithmetic, missing_fields, not_printed_fields = [] } = raw.evidence;
  if (typeof code !== "string" || typeof title !== "string") return null;
  if (!isOneOf(["info", "warning", "problem"], severity)) return null;
  if (!isOneOf(["flagged", "ok", "unsure"], status)) return null;
  if (!isOneOf(["high", "medium", "low"], confidence)) return null;
  if (!Array.isArray(items) || typeof arithmetic !== "string") return null;
  if (!isStrings(missing_fields) || !isStrings(not_printed_fields)) return null;
  const read = items.map((item) => readItem(item, known));
  if (read.includes(null)) return null;
  return {
    code,
    severity,
    status,
    confidence,
    title,
    evidence: {
      items: read as Finding["evidence"]["items"],
      arithmetic,
      missing_fields,
      not_printed_fields,
    },
  };
}

function readDocument(body: Record<string, unknown>): ApiDocument {
  const type = documentType(body.type as string | null) ?? "electricity_bill";
  // Bank findings also cite money-out rows, which are not fields.
  const known: BillFieldName[] = [...TYPE_FIELDS[type]];
  if (type === "bank_statement") known.push("debit");
  const sent: unknown[] = Array.isArray(body.findings) ? body.findings : [];
  const findings = sent
    .map((finding) => readFinding(finding, known))
    .filter((finding) => finding !== null);
  return {
    ...body,
    fields: readFields(body.fields, type),
    findings,
    dropped_findings: sent.length - findings.length,
    skipped_pages: Number.isInteger(body.skipped_pages) ? body.skipped_pages : 0,
  } as ApiDocument;
}

async function send(path: string, init?: RequestInit): Promise<Record<string, unknown>> {
  let response: Response;
  try {
    response = await fetch(path, { cache: "no-store", ...init });
  } catch {
    throw new ApiError(0);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body?.code === API_UNREACHABLE);
  if (!isObject(body)) throw new ApiError(502);
  return body;
}

async function request(path: string, init?: RequestInit): Promise<ApiDocument> {
  const body = await send(path, init);
  if (typeof body.id !== "number") throw new ApiError(502);
  return readDocument(body);
}

export function uploadDocument(file: File, type: DocumentType): Promise<ApiDocument> {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", type);
  return request("/api/documents", { method: "POST", body: form });
}

export function getDocument(id: number): Promise<ApiDocument> {
  return request(`/api/documents/${id}`);
}

function readHistoryEntry(value: unknown): HistoryEntry {
  if (!isObject(value)) throw new ApiError(502);
  const { id, type, status, created_at, summary } = value;
  if (typeof id !== "number" || !Number.isSafeInteger(id) || id < 1 ||
      !isOneOf(["processing", "ready", "failed"], status) || typeof created_at !== "string") {
    throw new ApiError(502);
  }
  const fields = status === "ready" && isObject(summary) ? summary : null;
  const nullableString = (input: unknown) => typeof input === "string" ? input : null;
  return {
    id,
    type: nullableString(type),
    status,
    created_at,
    summary: fields && {
      title: nullableString(fields.title),
      billing_month: nullableString(fields.billing_month),
      due_date: nullableString(fields.due_date),
      amount: nullableString(fields.amount),
      flagged: typeof fields.flagged === "number" && Number.isSafeInteger(fields.flagged) && fields.flagged > 0
        ? fields.flagged : 0,
    },
  };
}

export interface DocumentPageQuery {
  before?: number;
  type?: DocumentType;
  /** 1-100; the API defaults to 20. */
  limit?: number;
  signal?: AbortSignal;
}

export async function getDocumentPage({
  before,
  type,
  limit,
  signal,
}: DocumentPageQuery = {}): Promise<DocumentPage> {
  const params = new URLSearchParams();
  if (before !== undefined) params.set("before_id", String(before));
  if (type !== undefined) params.set("type", type);
  if (limit !== undefined) params.set("limit", String(limit));
  const search = params.toString();
  const query = search ? `?${search}` : "";
  const { items, next_cursor } = await send(`/api/documents${query}`, { signal });
  if (!Array.isArray(items) || (next_cursor !== null &&
      (typeof next_cursor !== "number" || !Number.isSafeInteger(next_cursor) || next_cursor < 1))) {
    throw new ApiError(502);
  }
  return { items: items.map(readHistoryEntry), next_cursor };
}

export const MAX_QUESTION_CHARS = 500;

export interface Answer {
  found: boolean;
  /** Urdu. */
  answer: string;
  /** The agreement's own words. */
  quotes: string[];
}

export function askQuestion(id: number, question: string): Promise<Answer> {
  return sendQuestion(`/api/documents/${id}/questions`, { question });
}

export function askAssistant(
  id: number, question: string, locale: Locale, signal?: AbortSignal,
): Promise<Answer> {
  return sendQuestion(`/api/documents/${id}/assistant`, { question, locale }, signal);
}

async function sendQuestion(
  path: string, input: { question: string; locale?: Locale }, signal?: AbortSignal,
): Promise<Answer> {
  const { found, answer, quotes } = await send(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(input),
    signal,
  });
  if (typeof found !== "boolean" || typeof answer !== "string" || !isStrings(quotes)) {
    throw new ApiError(502);
  }
  return { found, answer, quotes };
}

export function questionErrorMessage(error: unknown, locale: Locale = DEFAULT_LOCALE): string {
  const status = error instanceof ApiError ? error.status : -1;
  if (status === 409) return t(locale, "questions.error.409");
  if (status === 502) return t(locale, "questions.error.502");
  return errorMessage(error, locale);
}

/** A stable key, so stored errors can be shown in whichever language is current. */
export function errorKey(error: unknown): MessageKey {
  const status = error instanceof ApiError ? error.status : -1;
  if (error instanceof ApiError && error.unreachable) return "error.unreachable";
  switch (status) {
    case 0:
      return "error.network";
    case 401:
    case 503:
      return "error.config";
    case 404:
      return "error.notFound";
    case 413:
      return "error.tooLarge";
    case 415:
      return "error.type";
    case 502:
      return "error.storage";
    default:
      return "error.generic";
  }
}

export function errorMessage(error: unknown, locale: Locale = DEFAULT_LOCALE): string {
  return t(locale, errorKey(error));
}
