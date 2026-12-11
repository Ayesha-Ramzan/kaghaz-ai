// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getDocument } from "@/lib/api";
import { DOCUMENT_TYPES, TYPE_FIELDS, type Bill, type DocumentType } from "@/lib/bill";
import { explain } from "@/lib/explain";
import { proxyQuestion } from "@/lib/proxy";
import { DocumentView } from "./DocumentView";
import { HomeUpload } from "./HomeUpload";
import { RentQuestions } from "./RentQuestions";
import { SampleDocument } from "./SampleDocument";
import { Upload } from "./Upload";
import { UrduPanel } from "./UrduPanel";

const replace = vi.fn();
const router = { replace };
vi.mock("next/navigation", () => ({ useRouter: () => router }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const stubFetch = (body: unknown, status = 200) => {
  const mock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () =>
    Response.json(body, { status }),
  );
  vi.stubGlobal("fetch", mock);
  return mock;
};

const present = (value: string) => ({
  value,
  evidence: { page: 1, quote: `q ${value}` },
  missing_reason: null,
});

/** A document as the API sends it, read through the client. */
async function load(type: string, fields: Record<string, unknown>, findings: unknown[] = []) {
  stubFetch({ id: 5, type, status: "ready", error: null, skipped_pages: 0, fields, findings });
  return getDocument(5);
}
const view = async (...args: Parameters<typeof load>) =>
  renderToStaticMarkup(<DocumentView document={await load(...args)} />);

const finding = (code: string, items: unknown[], extra: Record<string, unknown> = {}) => ({
  code,
  severity: "info",
  status: "flagged",
  confidence: "low",
  title: `title ${code}`,
  evidence: { items, arithmetic: "", missing_fields: [], ...extra },
});
const item = (field: string, value: string, extra: Record<string, unknown> = {}) => ({
  field,
  value,
  page: 1,
  quote: "q",
  ...extra,
});

describe("upload", () => {
  const upload = async (onUploaded: ReturnType<typeof vi.fn>) => {
    const input = screen.getByLabelText("Choose a file");
    const file = new File(["%PDF-"], "x.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [file] } });
    expect(onUploaded).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Process document" }));
    await vi.waitFor(() => expect(onUploaded).toHaveBeenCalledWith(3));
  };

  it("keeps a spinner in the process button while the server is reading", () => {
    const { rerender } = render(<Upload processing />);
    const button = screen.getByRole("button", { name: "Processing…" });
    expect(button.getAttribute("aria-busy")).toBe("true");
    expect(button.querySelector("span")?.className).toContain("animate-spin");
    expect((button as HTMLButtonElement).disabled).toBe(true);

    rerender(<Upload processing={false} />);
    const idle = screen.getByRole("button", { name: "Process document" });
    expect(idle.getAttribute("aria-busy")).toBe("false");
    expect(idle.querySelector("span")).toBeNull();
  });

  it.each([null, "gas_bill", "rent_agreement", "bank_statement"])(
    "sends the chosen type (%s)",
    async (choice) => {
      const onUploaded = vi.fn();
      const mock = stubFetch({ id: 3 }, 202);
      render(<Upload onUploaded={onUploaded} />);
      if (choice) {
        fireEvent.click(screen.getByRole("radio", { name: DOCUMENT_TYPES[choice as DocumentType] }));
      }
      await upload(onUploaded);
      const form = mock.mock.calls[0][1]?.body as FormData;
      expect(form.get("document_type")).toBe(choice ?? "electricity_bill");
    },
  );
});

describe("upload navigation", () => {
  it("keeps the spinner on the upload page until the document is ready", async () => {
    vi.useFakeTimers();
    replace.mockClear();
    try {
      const id = 7;
      const document = { id, type: "electricity_bill", status: "processing" };
      const fetchMock = vi.fn()
        .mockResolvedValueOnce(Response.json(document))
        .mockResolvedValueOnce(Response.json({ ...document, status: "ready" }));
      vi.stubGlobal("fetch", fetchMock);

      render(<HomeUpload activeId={id} />);
      await act(async () => {});
      expect(screen.getByRole("button", { name: "Processing…" }).getAttribute("aria-busy")).toBe("true");
      expect(replace).not.toHaveBeenCalled();

      await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
      expect(replace).toHaveBeenCalledWith("/documents/7");
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("each type", () => {
  it.each([
    ["gas_bill", ["Energy used (MMBTU)", "Late payment surcharge"], "Fuel price adjustment"],
    ["rent_agreement", ["Monthly rent", "Renewal terms", "Ask about this agreement"], "Units (kWh)"],
    ["bank_statement", ["Opening balance", "Total money out"], "Due date"],
  ])("%s shows its own labelled fields", async (type, labels, other) => {
    const out = await view(type, {});
    for (const text of labels) expect(out).toContain(text);
    expect(out).not.toContain(other);
    for (const name of TYPE_FIELDS[type as DocumentType]) expect(out).not.toContain(`>${name}<`);
  });

  it("only a rent agreement has the question box", async () => {
    expect(await view("gas_bill", {})).not.toContain("Ask about this agreement");
  });

  it("says a not-printed line is not on the bill", async () => {
    const out = await view("gas_bill", {
      meter_rent: { value: null, evidence: null, missing_reason: null, not_printed: true },
    });
    expect(out).toContain("Not on this bill");
  });

  it("keeps a gas finding that cites the earlier bill and links to it", async () => {
    const out = await view("gas_bill", {}, [
      finding("previous_month", [
        item("energy_mmbtu", "3.1"),
        item("energy_mmbtu", "2.0", { document_id: 4 }),
      ]),
    ]);
    expect(out).toContain('href="/documents/4"');
    expect(out).not.toContain("could not be shown");
  });

  it("keeps bank payment-line findings and names what was missing", async () => {
    const out = await view("bank_statement", {}, [
      finding("recurring_payment", [item("debit", "1500"), item("debit", "1500")]),
      finding("statement_fees", [], { missing_fields: ["fee_lines"] }),
    ]);
    expect(out).toContain("Payment line: <strong>PKR 1,500</strong>");
    expect(out).toContain("Not read from the statement: Fee lines");
  });

  it("names a field missing on the previous bill", async () => {
    const out = await view("gas_bill", {}, [
      finding("previous_month", [], { missing_fields: ["previous.energy_mmbtu"] }),
    ]);
    expect(out).toContain("Previous bill: Energy used (MMBTU)");
  });

  it.each([
    ["a field of another type", item("units", "1")],
    ["a payment line outside a bank statement", item("debit", "1")],
    ["a document id that is not an id", item("gst", "1", { document_id: "../x" })],
  ])("says a check is hidden for %s", async (_name, bad) => {
    const out = await view("gas_bill", {}, [finding("components_sum", [bad])]);
    expect(out).toContain("Some checks could not be shown");
    expect(out).not.toContain("title components_sum");
  });

  it("names the type in the failure message", async () => {
    const document = await load("rent_agreement", {});
    const out = renderToStaticMarkup(
      <DocumentView document={{ ...document, status: "failed", error: "extract_failed" }} />,
    );
    expect(out).toContain("could not be read as a rent agreement");
  });

  it("does not guess the fields of an unknown type", async () => {
    expect(await view("passport", {})).toContain("cannot be shown yet");
  });
});

describe("summary", () => {
  it("says what is missing and invents no number", () => {
    for (const type of Object.keys(TYPE_FIELDS)) {
      const { urdu, roman } = explain({}, [], type);
      expect(urdu.length).toBeGreaterThan(0);
      for (const line of urdu) expect(line).toContain("پڑھا نہیں جا سکا");
      for (const line of roman) expect(line).toContain("parha nahi ja saka");
      expect([...urdu, ...roman].join(" ")).not.toMatch(/\d/);
    }
  });

  it("uses a value only when it has evidence", () => {
    const bill: Bill = {
      rent_amount: present("45000"),
      deposit: { value: "99999", evidence: null, missing_reason: null },
      end_date: present("2027-06-30"),
    };
    const text = explain(bill, [], "rent_agreement").roman.join(" ");
    expect(text).toContain("PKR 45,000");
    expect(text).toContain("30-06-2027");
    expect(text).not.toContain("99");
    expect(text).toContain("Security deposit parha nahi ja saka.");
  });

  it("switches between Urdu and Roman Urdu", () => {
    render(<UrduPanel urdu={["اردو"]} roman={["Roman line"]} />);
    expect(screen.queryByText("Roman line")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Roman Urdu" }));
    expect(screen.getByText("Roman line").closest("[dir]")?.getAttribute("dir")).toBe("ltr");
  });

  it("is on the sample page, built from the sample values", () => {
    const out = renderToStaticMarkup(<SampleDocument />);
    expect(out).toContain("Sample data.");
    expect(out).toContain("PKR 7,950");
    expect(out).toContain("چارجز کا جوڑ بل کی رقم سے نہیں ملتا");
  });
});

describe("rent questions", () => {
  const ask = () => {
    render(<RentQuestions id={5} />);
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: " notice? " } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  };

  it("shows loading, then the answer with its quotes", async () => {
    const mock = stubFetch({ found: true, answer: "ایک ماہ", quotes: ["one month notice"] });
    ask();
    expect(screen.getByText("Reading the agreement…")).toBeTruthy();
    expect(await screen.findByText("“one month notice”")).toBeTruthy();
    expect(screen.getByText("ایک ماہ")).toBeTruthy();
    expect(mock.mock.calls[0][0]).toBe("/api/documents/5/questions");
    expect(mock.mock.calls[0][1]?.body).toBe(JSON.stringify({ question: "notice?" }));
  });

  it("says when the agreement does not answer", async () => {
    stubFetch({ found: false, answer: "not found in the agreement", quotes: [] });
    ask();
    expect(await screen.findByText("Not found in the agreement.")).toBeTruthy();
  });

  it.each([
    [502, "could not be answered right now"],
    [409, "only on a rent agreement"],
    [200, "could not be answered right now"],
  ])("handles a %i reply without an answer", async (status, message) => {
    stubFetch({ detail: "x" }, status);
    ask();
    expect(await screen.findByText(new RegExp(message))).toBeTruthy();
  });

  it("is forwarded by the proxy only when it is a same-site JSON question", async () => {
    const mock = stubFetch({ found: false });
    const send = (headers: Record<string, string>, id = "5") =>
      proxyQuestion(
        new Request("http://localhost/x", {
          method: "POST",
          headers: { "content-type": "application/json", "content-length": "2", ...headers },
          body: "{}",
        }),
        id,
      );
    expect((await send({ "sec-fetch-site": "cross-site" })).status).toBe(403);
    expect((await send({}, "../5")).status).toBe(404);
    expect((await send({ "content-length": "100000" })).status).toBe(413);
    expect((await send({ "content-type": "text/plain" })).status).toBe(415);
    expect(mock).not.toHaveBeenCalled();
    expect((await send({})).status).toBe(200);
    expect(mock.mock.calls[0][0]).toMatch(/\/documents\/5\/questions$/);
  });
});
