/**
 * The only way the browser talks to the API. It calls our own Next.js routes,
 * which add the token (see proxy.ts). Shapes follow kb/modules/api.md.
 */

import { FIELD_LABELS, type Bill, type BillFieldName, type DocumentType, type Field, type Finding } from "./bill";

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
  /** PDF pages that were never read; above 0 means amounts may be missing. */
  skipped_pages: number;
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
function readFields(raw: unknown): Bill | null {
  if (typeof raw !== "object" || raw === null) return null;
  const entries = raw as Record<string, Partial<Field> | null>;
  return Object.fromEntries(
    (Object.keys(FIELD_LABELS) as BillFieldName[]).map((name) => {
      const entry = entries[name];
      const value = typeof entry?.value === "string" ? entry.value : null;
      const evidence = value !== null && entry?.evidence ? entry.evidence : null;
      const reason = typeof entry?.missing_reason === "string" ? entry.missing_reason : null;
      return [
        name,
        {
          value,
          evidence,
          missing_reason: value === null ? (reason ?? "not returned by the server") : null,
          not_printed: value === null && entry?.not_printed === true,
        },
      ];
    }),
  ) as Bill;
}

async function request(path: string, init?: RequestInit): Promise<ApiDocument> {
  let response: Response;
  try {
    response = await fetch(path, { cache: "no-store", ...init });
  } catch {
    throw new ApiError(0);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body?.code === API_UNREACHABLE);
  if (typeof body?.id !== "number") throw new ApiError(502);
  return {
    ...body,
    fields: readFields(body.fields),
    findings: Array.isArray(body.findings) ? body.findings : [],
    skipped_pages: Number.isInteger(body.skipped_pages) ? body.skipped_pages : 0,
  } as ApiDocument;
}

export function uploadDocument(file: File, type: DocumentType = "electricity_bill"): Promise<ApiDocument> {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", type);
  return request("/api/documents", { method: "POST", body: form });
}

export function getDocument(id: number): Promise<ApiDocument> {
  return request(`/api/documents/${id}`);
}

export function errorMessage(error: unknown): string {
  const status = error instanceof ApiError ? error.status : -1;
  if (error instanceof ApiError && error.unreachable) {
    return "The Kaghaz server is not reachable.";
  }
  switch (status) {
    case 0:
      return "No connection. Check your network and try again.";
    case 401:
    case 503:
      return "The server is not set up correctly (API token).";
    case 404:
      return "This document was not found.";
    case 413:
      return "The file is too large (maximum 10 MB).";
    case 415:
      return "Only PDF, JPG and PNG files are accepted.";
    case 502:
      return "Document storage is unavailable. Try again later.";
    default:
      return "Something went wrong. Try again.";
  }
}
