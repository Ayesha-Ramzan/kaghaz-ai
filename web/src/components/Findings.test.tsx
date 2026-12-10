import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getDocument } from "@/lib/api";
import type { Finding } from "@/lib/bill";
import { Findings } from "./Findings";

function finding(over: Partial<Finding> = {}, evidence: Partial<Finding["evidence"]> = {}): Finding {
  return {
    code: "components_sum",
    severity: "info",
    status: "ok",
    confidence: "high",
    title: "T",
    evidence: { items: [], arithmetic: "", missing_fields: [], not_printed_fields: [], ...evidence },
    ...over,
  };
}

const html = (...findings: Finding[]) => renderToStaticMarkup(<Findings findings={findings} />);

async function parse(findings: unknown[]) {
  vi.stubGlobal("fetch", async () => Response.json({ id: 1, findings }));
  return (await getDocument(1)).findings;
}

afterEach(() => vi.unstubAllGlobals());

describe("findings", () => {
  it("orders flagged by severity, then unsure, then ok", () => {
    const out = html(
      finding({ title: "t-ok", status: "ok" }),
      finding({ title: "t-unsure", status: "unsure" }),
      finding({ title: "t-info", status: "flagged", severity: "info" }),
      finding({ title: "t-problem", status: "flagged", severity: "problem" }),
      finding({ title: "t-warning", status: "flagged", severity: "warning" }),
    );
    const order = ["t-problem", "t-warning", "t-info", "t-unsure", "t-ok"].map((t) => out.indexOf(t));
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });

  it.each([
    ["flagged", "Please check"],
    ["unsure", "Could not check"],
    ["ok", "OK"],
  ] as const)("badges %s as %s", (status, badge) => {
    expect(html(finding({ status }))).toContain(`${badge} · high confidence`);
  });

  it("says an unsure check was not done and names the missing fields", () => {
    const out = html(finding({ status: "unsure" }, { missing_fields: ["gst", "tv_fee"] }));
    expect(out).toContain("This could not be checked");
    expect(out).toContain("Not read from the bill: GST, TV fee");
    expect(out).not.toContain(">OK");
    expect(out).not.toContain("emerald");
  });

  it("lists charge lines counted as 0", () => {
    const out = html(finding({ confidence: "medium" }, { not_printed_fields: ["meter_rent", "fpa"] }));
    expect(out).toContain("Not on this bill (counted as 0): Meter rent, Fuel price adjustment");
    expect(html(finding())).not.toContain("counted as 0");
  });

  it("keeps money as the exact decimal string", async () => {
    const value = "12345678901234567.10";
    const item = { field: "gst", value, page: 2, quote: "GST q" };
    const [read] = await parse([finding({}, { items: [item as never] })]);
    expect(read.evidence.items[0].value).toBe(value);
    const out = html(read);
    expect(out).toContain("PKR 12,345,678,901,234,567.10");
    expect(out).toContain("page 2");
  });

  it("drops malformed or unknown findings and keeps the rest", async () => {
    const good = finding({ title: "good" });
    const item = { field: "gst", value: "1", page: 1, quote: "q" };
    const bad = [
      null,
      "ok",
      {},
      { ...good, status: "passed" },
      { ...good, severity: "fatal" },
      { ...good, confidence: 0.9 },
      { ...good, evidence: null },
      { ...good, evidence: { ...good.evidence, items: "none" } },
      { ...good, evidence: { ...good.evidence, items: [{ ...item, value: 1 }] } },
      { ...good, evidence: { ...good.evidence, items: [{ ...item, field: "toString" }] } },
      { ...good, evidence: { ...good.evidence, missing_fields: [3] } },
    ];
    await expect(parse([...bad, good])).resolves.toEqual([good]);
  });

  it("defaults not_printed_fields when an older API omits it", async () => {
    const old = finding();
    const evidence = { items: [], arithmetic: "", missing_fields: [] };
    const [read] = await parse([{ ...old, evidence }]);
    expect(read.evidence.not_printed_fields).toEqual([]);
  });

  it("is empty for an empty list", async () => {
    await expect(parse([])).resolves.toEqual([]);
  });
});
