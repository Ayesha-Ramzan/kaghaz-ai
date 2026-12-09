import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getDocument, type ApiDocument } from "@/lib/api";
import type { Bill } from "@/lib/bill";
import { sampleBill } from "@/lib/sample";
import { DocumentView } from "./DocumentView";

const html = (document: ApiDocument | null) => renderToStaticMarkup(<DocumentView document={document} />);

const present = (value: string, quote: string) => ({
  value,
  evidence: { page: 1, quote },
  missing_reason: null,
});
const missing = (reason: string) => ({ value: null, evidence: null, missing_reason: reason });

function realFields(): Bill {
  const fields = Object.fromEntries(
    Object.keys(sampleBill).map((name) => [name, missing("not printed")]),
  ) as Bill;
  fields.due_date = present("2031-03-05", "Due 05/03/31 ZZQ");
  fields.amount_within_due_date = present("4321.50", "Pay 4,321.50 ZZQ");
  return fields;
}

const base: ApiDocument = {
  id: 9,
  paperless_id: 3,
  type: "electricity_bill",
  status: "ready",
  error: null,
  created_at: "2026-12-09T10:00:00Z",
  fields: realFields(),
  findings: [],
  skipped_pages: 0,
};

describe("a real document", () => {
  it("shows its values and evidence quotes", () => {
    const out = html(base);
    expect(out).toContain("5 Mar 2031");
    expect(out).toContain("PKR 4,321.50");
    expect(out).toContain("Due 05/03/31 ZZQ");
  });

  it("shows the reason for a missing value, never a sample value", () => {
    const out = html(base);
    expect(out).toContain("Not read: not printed");
    // Quotes are distinctive; short values like "0" would match markup.
    for (const field of Object.values(sampleBill)) {
      if (field.evidence) expect(out).not.toContain(field.evidence.quote);
    }
    expect(out).not.toContain("Sample data");
  });

  it("shows an Urdu explanation from the extracted amount and due date", () => {
    const out = html(base);
    expect(out).not.toContain("Ghalat charge");
    expect(out).toContain('dir="rtl" lang="ur"');
    expect(out).toContain("05-03-2031");
    expect(out).toContain("PKR 4,321.50");
  });

  it("shows gas fields and gas usage units for a gas document", () => {
    const fields = { ...realFields(), energy_mmbtu: present("3.2", "MMBTU 3.2"), units: present("400", "kWh 400") };
    const out = html({ ...base, type: "gas_bill", fields });
    expect(out).toContain("MMBTU 3.2");
    expect(out).toContain("ایم ایم بی ٹی یو");
    expect(out).not.toContain("kWh");
  });

  it("offers cited questions only for a rent agreement", () => {
    const fields = { ...realFields(), rent_amount: present("27000", "Rent 27000") };
    const out = html({ ...base, type: "rent_agreement", fields });
    expect(out).toContain("Ask about this agreement");
    expect(out).toContain("PKR 27,000");
    expect(out).toContain("Roman Urdu");
    expect(out).not.toContain("Pay within due date");
  });

  it("renders a real API finding with its arithmetic and evidence", async () => {
    vi.stubGlobal("fetch", async () => Response.json({
      ...base,
      findings: [{
        code: "components_sum",
        status: "flagged",
        severity: "problem",
        confidence: "high",
        title: "The charges do not add up",
        evidence: {
          arithmetic: "1000 + 25 = 1025",
          items: [{ field: "meter_rent", value: "25", page: 2, quote: "Rent 25 ZZQ" }],
          missing_fields: [],
          not_printed_fields: ["gst"],
        },
      }],
    }));
    try {
      const out = html(await getDocument(9));
      expect(out).toContain("Looks wrong · high confidence");
      expect(out).toContain("1000 + 25 = 1025");
      expect(out).toContain("Rent 25 ZZQ");
      expect(out).toContain("GST");
      expect(out).toContain("درج چارجز کا مجموعہ بل کی رقم سے مختلف ہے۔");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("warns about skipped pages", () => {
    expect(html({ ...base, skipped_pages: 3 })).toContain("3 pages of this PDF were not read");
    expect(html({ ...base, skipped_pages: 1 })).toContain("1 page of this PDF was not read");
    expect(html(base)).not.toContain("not read, so");
  });

  it("explains a document that is not an electricity bill", () => {
    const out = html({ ...base, status: "failed", error: "extract_failed", fields: null });
    expect(out).toContain("could not be read as an electricity bill");
  });

  it("keeps the other failure messages", () => {
    expect(html({ ...base, status: "failed", error: "duplicate", fields: null })).toContain(
      "already uploaded",
    );
    expect(html({ ...base, status: "failed", error: "ocr_failed", fields: null })).toContain(
      "text could not be read",
    );
  });

  it("says so when a ready row has no fields", () => {
    expect(html({ ...base, fields: null })).toContain("no bill details");
  });

  it("keeps showing progress while processing", () => {
    expect(html({ ...base, status: "processing", fields: null })).toContain("Reading your document");
  });
});

describe("client parsing", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("keeps decimal strings and fills a field the server left out", async () => {
    const body = { ...base, fields: { due_date: present("2031-03-05", "q"), units: { value: 12 } } };
    vi.stubGlobal("fetch", async () => Response.json(body));
    const { fields } = await getDocument(9);
    expect(fields?.due_date.value).toBe("2031-03-05");
    expect(fields?.units.value).toBeNull();
    expect(fields?.units.missing_reason).toBe("not returned by the server");
    expect(fields?.gst.missing_reason).toBe("not returned by the server");
  });

  it("defaults the new keys for an older API", async () => {
    vi.stubGlobal("fetch", async () => Response.json({ id: 1, status: "processing" }));
    expect(await getDocument(1)).toMatchObject({ fields: null, findings: [], skipped_pages: 0 });
  });

  it("distinguishes an absent charge from an unreadable one", async () => {
    const fields = { ...base.fields, gst: { ...missing("not printed"), not_printed: true } };
    vi.stubGlobal("fetch", async () => Response.json({ ...base, fields }));
    expect(html(await getDocument(9))).toContain("Not printed on the bill");
  });
});
