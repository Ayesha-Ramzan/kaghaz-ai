import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { formatDate, formatMoney } from "@/lib/bill";
import { SampleDocument } from "./SampleDocument";
import { UrduPanel } from "./UrduPanel";

describe("formatting", () => {
  it("groups money without rounding", () => {
    expect(formatMoney("12345678901234567.05")).toBe("PKR 12,345,678,901,234,567.05");
    expect(formatMoney("-500")).toBe("PKR -500");
    expect(formatMoney("n/a")).toBe("n/a");
  });

  it("formats dates and leaves unknown text alone", () => {
    expect(formatDate("2026-12-24")).toBe("24 Dec 2026");
    expect(formatDate("2026-11-01", { monthOnly: true })).toBe("Nov 2026");
    expect(formatDate("2026-13-01")).toBe("2026-13-01");
  });
});

describe("document view", () => {
  const html = renderToStaticMarkup(<SampleDocument />);

  it("says it is sample data", () => {
    expect(html).toContain("Sample data.");
  });

  it("shows the sample findings with badge, confidence, arithmetic and evidence", () => {
    expect(html).toContain("Please check · high confidence");
    expect(html).toContain("bill asks for 180 more");
    expect(html).toContain("Payable within due date 7,950");
    expect(html.indexOf("do not add up")).toBeLessThan(html.indexOf("units match"));
  });

  it("says why a field is missing", () => {
    expect(html).toContain("Not read: not found on the bill");
  });

  it("renders Urdu right-to-left with numbers isolated", () => {
    const urdu = renderToStaticMarkup(<UrduPanel urdu={["رقم PKR 7,950 ہے۔"]} roman={[]} />);
    expect(urdu).toContain('dir="rtl" lang="ur"');
    expect(urdu).toMatch(/<bdi dir="ltr"[^>]*>PKR 7,950<\/bdi>/);
  });
});
