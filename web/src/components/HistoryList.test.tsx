// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { HistoryList } from "./HistoryList";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const row = (id: number, extra: Record<string, unknown>) => ({
  id, type: "electricity_bill", status: "ready", created_at: "2026-12-10T14:00:00Z",
  summary: null, ...extra,
});

it("shows summary, status and issue badges, and appends older uploads", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json({
      items: [
        row(12, { summary: { title: "LESCO", billing_month: "2026-11-01", due_date: "2026-12-15", amount: "1234.50", flagged: 1 } }),
        row(11, { type: "bank_statement", status: "processing" }),
      ],
      next_cursor: 11,
    }))
    .mockResolvedValueOnce(Response.json({
      items: [row(10, { type: "gas_bill", status: "failed" })], next_cursor: null,
    }));
  vi.stubGlobal("fetch", fetch);
  render(<HistoryList />);
  expect(screen.getByRole("status").textContent).toContain("Loading");
  expect((await screen.findByRole("link", { name: /LESCO/ })).getAttribute("href")).toBe("/documents/12");
  expect(screen.getByText("Please check")).toBeTruthy();
  expect(screen.getByText("PKR 1,234.50")).toBeTruthy();
  expect(screen.getByText("Bill month Nov 2026 · Due 15 Dec 2026")).toBeTruthy();
  expect(screen.getByText("Processing")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Load more" }));
  expect(await screen.findByText("Failed")).toBeTruthy();
  expect(screen.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual([
    "/documents/12", "/documents/11", "/documents/10",
  ]);
  expect(fetch.mock.calls.map(([url]) => url)).toEqual(["/api/documents", "/api/documents?before_id=11"]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
});

it("lets the user retry an unavailable history without showing synthetic rows", async () => {
  vi.stubGlobal("fetch", vi.fn()
    .mockResolvedValueOnce(Response.json({ code: "api_unreachable" }, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ items: [], next_cursor: null })));
  render(<HistoryList />);
  expect((await screen.findByRole("alert")).textContent).toContain("not reachable");
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "No documents yet" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Upload a document" }).getAttribute("href")).toBe("/");
});
