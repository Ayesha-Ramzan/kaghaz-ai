import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, uploadDocument } from "./api";
import { proxyDocument, proxyDocumentPage, proxyUpload } from "./proxy";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const file = new File(["%PDF-"], "bill.pdf", { type: "application/pdf" });
const stubFetch = (impl: () => Promise<Response>) => {
  const mock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(impl);
  vi.stubGlobal("fetch", mock);
  return mock;
};
const upload = (headers: Record<string, string> = {}) =>
  new Request("http://localhost:3000/api/documents", {
    method: "POST",
    headers: {
      "content-type": "multipart/form-data; boundary=x",
      "content-length": "5",
      ...headers,
    },
    body: "--x--",
  });

describe("client", () => {
  it("posts the file as multipart field `file`", async () => {
    const mock = stubFetch(async () => Response.json({ id: 7 }, { status: 202 }));
    await expect(uploadDocument(file, "electricity_bill")).resolves.toMatchObject({ id: 7 });
    expect(mock.mock.calls[0][0]).toBe("/api/documents");
    expect((mock.mock.calls[0][1]?.body as FormData).has("file")).toBe(true);
  });

  it("flags only an unreachable API, so a rejected file never offers the sample", async () => {
    stubFetch(async () => Response.json({ code: "api_unreachable" }, { status: 503 }));
    await expect(uploadDocument(file, "electricity_bill")).rejects.toMatchObject({ unreachable: true });
    stubFetch(async () => Response.json({ detail: "no" }, { status: 415 }));
    await expect(uploadDocument(file, "electricity_bill")).rejects.toMatchObject({ status: 415, unreachable: false });
  });

  it("does not accept a success reply without a document", async () => {
    stubFetch(async () => new Response("<html>", { status: 200 }));
    await expect(uploadDocument(file, "electricity_bill")).rejects.toBeInstanceOf(ApiError);
  });
});

describe("proxy", () => {
  it("adds the token and forwards to the API", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api:8000/");
    vi.stubEnv("KAGHAZ_API_TOKEN", "test-token");
    const mock = stubFetch(async () => Response.json({ id: 1 }, { status: 202 }));
    const response = await proxyUpload(upload({ "sec-fetch-site": "same-origin" }));
    expect(response.status).toBe(202);
    expect(mock.mock.calls[0][0]).toBe("http://api:8000/documents");
    const headers = mock.mock.calls[0][1]?.headers as Headers;
    expect(headers.get("authorization")).toBe("Bearer test-token");
  });

  it.each([
    [{ "sec-fetch-site": "cross-site" }, 403],
    [{ origin: "http://evil.example", host: "localhost:3000" }, 403],
    [{ origin: "null" }, 403],
    [{ "content-length": "99999999" }, 413],
    [{ "content-length": "" }, 411],
    [{ "content-type": "text/plain" }, 415],
  ] as [Record<string, string>, number][])("refuses %o without calling the API", async (h, status) => {
    const mock = stubFetch(async () => Response.json({}));
    expect((await proxyUpload(upload(h))).status).toBe(status);
    expect(mock).not.toHaveBeenCalled();
  });

  it("does not let an id reach another API path", async () => {
    const mock = stubFetch(async () => Response.json({}));
    expect((await proxyDocument("../health")).status).toBe(404);
    expect(mock).not.toHaveBeenCalled();
  });

  it("forwards History pagination and keeps document responses out of browser caches", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api:8000/");
    vi.stubEnv("KAGHAZ_API_TOKEN", "test-token");
    const mock = stubFetch(async () => Response.json({ items: [], next_cursor: null }));
    const response = await proxyDocumentPage(new Request("http://localhost/api/documents?before_id=7&unrelated=1"));
    expect(mock.mock.calls[0][0]).toBe("http://api:8000/documents?before_id=7");
    expect((mock.mock.calls[0][1]?.headers as Headers).get("authorization")).toBe("Bearer test-token");
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("forwards a History type filter and page size", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api:8000");
    const mock = stubFetch(async () => Response.json({ items: [], next_cursor: null }));
    await proxyDocumentPage(new Request("http://localhost/api/documents?type=gas_bill&limit=5"));
    expect(mock.mock.calls[0][0]).toBe("http://api:8000/documents?limit=5&type=gas_bill");
  });

  it("rejects a malformed History cursor before forwarding", async () => {
    const mock = stubFetch(async () => Response.json({}));
    const response = await proxyDocumentPage(new Request("http://localhost/api/documents?before_id=x"));
    expect(response.status).toBe(422);
    expect(mock).not.toHaveBeenCalled();
  });

  it("rejects an unknown History type before forwarding", async () => {
    const mock = stubFetch(async () => Response.json({}));
    const response = await proxyDocumentPage(new Request("http://localhost/api/documents?type=water_bill"));
    expect(response.status).toBe(422);
    expect(mock).not.toHaveBeenCalled();
  });

  it("reports an API that is down", async () => {
    stubFetch(async () => {
      throw new TypeError("refused");
    });
    const response = await proxyDocument("1");
    expect(response.status).toBe(503);
    expect(await response.json()).toMatchObject({ code: "api_unreachable" });
  });
});
