// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { HistoryList } from "./HistoryList";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const row = (id: number, type: string, extra: Record<string, unknown> = {}) => ({
  id, type, status: "ready", created_at: "2026-12-10T14:00:00Z",
  summary: null, ...extra,
});

function page(items: unknown[], nextCursor: number | null = null) {
  return Response.json({ items, next_cursor: nextCursor });
}

function stubHistory(handlers: Record<string, () => Response>) {
  const mock = vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input), "http://localhost");
    const type = url.searchParams.get("type");
    const before = url.searchParams.get("before_id");
    const key = type ? `${type}:${before ?? "first"}` : "latest";
    return (handlers[key] ?? (() => page([])))();
  });
  vi.stubGlobal("fetch", mock);
  return mock;
}

it("shows the latest uploads and one section per type, newest type first", async () => {
  const mock = stubHistory({
    latest: () => page([
      row(24, "electricity_bill", { summary: { title: "LESCO", billing_month: "2026-11-01", due_date: "2026-12-24", amount: "7950.00", flagged: 1 } }),
      row(23, "gas_bill", { status: "processing" }),
    ]),
    "electricity_bill:first": () => page([
      row(24, "electricity_bill", { summary: { title: "LESCO", billing_month: "2026-11-01", due_date: "2026-12-24", amount: "7950.00", flagged: 1 } }),
      row(20, "electricity_bill", { status: "failed" }),
    ], 20),
    "gas_bill:first": () => page([row(23, "gas_bill", { status: "processing" })]),
    "rent_agreement:first": () => page([
      row(22, "rent_agreement", { summary: { title: "Rent agreement", billing_month: null, due_date: "2026-12-31", amount: "27000.00", flagged: 0 } }),
    ]),
    "electricity_bill:20": () => page([row(18, "electricity_bill")]),
  });

  render(<HistoryList />);
  expect(screen.getByRole("status").textContent).toContain("Loading");

  const latest = await screen.findByRole("region", { name: "Latest" });
  expect(within(latest).getAllByRole("listitem")).toHaveLength(2);
  expect(within(latest).getByText("Please check")).toBeTruthy();
  expect(within(latest).getByText("PKR 7,950.00")).toBeTruthy();

  const headings = screen.getAllByRole("heading", { level: 2 }).map((heading) => heading.textContent);
  expect(headings).toEqual(["Latest", "Electricity bills", "Gas bills", "Rent agreements"]);
  expect(screen.queryByRole("region", { name: "Bank statements" })).toBeNull();

  const electricity = screen.getByRole("region", { name: "Electricity bills" });
  expect(within(electricity).getByText("2+ documents")).toBeTruthy();
  expect(within(electricity).getByText("Failed")).toBeTruthy();
  expect(within(electricity).getAllByRole("link").map((link) => link.getAttribute("href")))
    .toEqual(["/documents/24", "/documents/20"]);

  fireEvent.click(within(electricity).getByRole("button", { name: "Load more" }));
  await screen.findByText("3 documents", { exact: false });
  expect(within(electricity).getAllByRole("link")).toHaveLength(3);
  expect(within(electricity).queryByRole("button", { name: "Load more" })).toBeNull();
  expect(mock.mock.calls.map(([url]) => String(url))).toContain(
    "/api/documents?before_id=20&type=electricity_bill&limit=5",
  );
});

it("shows the empty state when there are no documents", async () => {
  stubHistory({});
  render(<HistoryList />);
  expect(await screen.findByRole("heading", { name: "No documents yet" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Upload a document" }).getAttribute("href")).toBe("/");
});

it("lets the user retry when the history is unavailable", async () => {
  let unavailable = true;
  vi.stubGlobal("fetch", vi.fn(async () =>
    unavailable
      ? Response.json({ code: "api_unreachable" }, { status: 503 })
      : page([]),
  ));
  render(<HistoryList />);
  expect((await screen.findByRole("alert")).textContent).toContain("not reachable");
  unavailable = false;
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("heading", { name: "No documents yet" })).toBeTruthy();
});
