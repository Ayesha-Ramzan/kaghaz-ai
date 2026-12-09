/**
 * The only way the browser talks to the API. It calls our own Next.js routes,
 * which add the token (see proxy.ts). Shapes follow kb/modules/api.md.
 */

export type DocumentStatus = "processing" | "ready" | "failed";

export interface ApiDocument {
  id: number;
  paperless_id: number | null;
  type: string | null;
  status: DocumentStatus;
  error: string | null;
  created_at: string;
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
  return body as ApiDocument;
}

export function uploadDocument(file: File): Promise<ApiDocument> {
  const form = new FormData();
  form.append("file", file);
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
