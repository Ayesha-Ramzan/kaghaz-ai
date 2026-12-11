/**
 * Server only. The API has no CORS and needs a bearer token, so the browser
 * never calls it directly.
 */
import { API_UNREACHABLE, MAX_UPLOAD_BYTES } from "./api";
import { DOCUMENT_TYPES } from "./bill";

const MULTIPART_OVERHEAD = 64 * 1024;

const reply = (status: number, detail: string, code?: string) =>
  Response.json({ detail, code }, { status });

/** Stops another website from posting files through this server with our token. */
function isCrossSite(request: Request): boolean {
  const site = request.headers.get("sec-fetch-site");
  if (site) return site !== "same-origin" && site !== "none";
  const origin = request.headers.get("origin");
  if (!origin) return false;
  return URL.parse(origin)?.host !== request.headers.get("host");
}

async function forward(path: string, init: RequestInit, timeout = 60_000): Promise<Response> {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const headers = new Headers(init.headers);
  headers.set("authorization", `Bearer ${process.env.KAGHAZ_API_TOKEN ?? ""}`);
  let upstream: Response;
  try {
    upstream = await fetch(`${base.replace(/\/+$/, "")}${path}`, {
      ...init,
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(timeout),
    });
  } catch {
    return reply(503, "API is not reachable", API_UNREACHABLE);
  }
  return new Response(await upstream.arrayBuffer(), {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
      "cache-control": "no-store",
    },
  });
}

export async function proxyUpload(request: Request): Promise<Response> {
  if (isCrossSite(request)) return reply(403, "Cross-site request refused");
  const length = request.headers.get("content-length") ?? "";
  if (!/^\d+$/.test(length)) return reply(411, "Content-Length required");
  if (Number(length) > MAX_UPLOAD_BYTES + MULTIPART_OVERHEAD) {
    return reply(413, "File is too large");
  }
  const type = request.headers.get("content-type") ?? "";
  if (!type.startsWith("multipart/form-data")) return reply(415, "Expected a file upload");
  return forward("/documents", {
    method: "POST",
    headers: { "content-type": type },
    body: await request.arrayBuffer(),
  });
}

export async function proxyDocument(id: string): Promise<Response> {
  // Digits only, so the id cannot steer the request to another API path.
  if (!/^\d{1,15}$/.test(id)) return reply(404, "Document not found");
  return forward(`/documents/${id}`, { method: "GET" });
}

export function proxyDocumentPage(request: Request): Promise<Response> {
  const input = new URL(request.url).searchParams;
  const query = new URLSearchParams();
  for (const name of ["limit", "before_id", "type"]) {
    const value = input.get(name);
    if (value === null) continue;
    if (name === "type" ? !Object.hasOwn(DOCUMENT_TYPES, value) : !/^\d{1,19}$/.test(value)) {
      return Promise.resolve(reply(422, "Invalid history page"));
    }
    query.set(name, value);
  }
  return forward(`/documents?${query}`, { method: "GET" });
}

// 500 characters of Urdu with JSON escaping fits well inside this.
const MAX_QUESTION_BYTES = 8 * 1024;

export async function proxyQuestion(
  request: Request,
  id: string,
  endpoint: "questions" | "assistant" = "questions",
): Promise<Response> {
  if (isCrossSite(request)) return reply(403, "Cross-site request refused");
  if (!/^\d{1,15}$/.test(id)) return reply(404, "Document not found");
  const length = request.headers.get("content-length") ?? "";
  if (!/^\d+$/.test(length)) return reply(411, "Content-Length required");
  if (Number(length) > MAX_QUESTION_BYTES) return reply(413, "Question is too long");
  const type = request.headers.get("content-type") ?? "";
  if (!type.startsWith("application/json")) return reply(415, "Expected JSON");
  // Longer than for other calls: the API asks the language model before it answers.
  return forward(
    `/documents/${id}/${endpoint}`,
    { method: "POST", headers: { "content-type": type }, body: await request.arrayBuffer() },
    120_000,
  );
}
