/** An invented bill for the demo page. Matches public/sample-bill.svg. */
import type { Bill, Field, Finding } from "./bill";

const read = (value: string, quote: string): Field => ({
  value,
  evidence: { page: 1, quote },
  missing_reason: null,
});

export const sampleBill: Bill = {
  company: read("SAMPLE Electric Co", "SAMPLE Electric Co"),
  reference_number: read("00 00000 0000000", "Reference No: 00 00000 0000000"),
  consumer_number: { value: null, evidence: null, missing_reason: "not found on the bill" },
  billing_month: read("2026-11-01", "Bill month: NOV 2026"),
  issue_date: read("2026-12-08", "Issue date: 08-12-2026"),
  due_date: read("2026-12-24", "Due date: 24-12-2026"),
  units: read("300", "Units consumed: 300"),
  previous_reading: read("12150", "Previous reading: 12150"),
  present_reading: read("12450", "Present reading: 12450"),
  energy_charges: read("6000", "Energy charges 6,000"),
  fpa: read("450", "FPA 450"),
  gst: read("1170", "GST 1,170"),
  electricity_duty: read("90", "Electricity duty 90"),
  tv_fee: read("35", "TV fee 35"),
  meter_rent: read("25", "Meter rent 25"),
  arrears: read("0", "Arrears 0"),
  amount_within_due_date: read("7950", "Payable within due date 7,950"),
  amount_after_due_date: read("8745", "Payable after due date 8,745"),
};

const sampleEvidence = (arithmetic: string, fields: (keyof Bill)[]) => ({
  arithmetic,
  items: fields.flatMap((field) => {
    const entry = sampleBill[field];
    return entry && entry.value !== null && entry.evidence ? [{ field, value: entry.value, ...entry.evidence }] : [];
  }),
  missing_fields: [],
});

export const sampleFindings: Finding[] = [
  {
    code: "components_sum",
    status: "unsure",
    severity: "info",
    title: "Charges do not add up to the total",
    evidence: sampleEvidence("6,000 + 450 + 1,170 + 90 + 35 + 25 + 0 = 7,770 (bill says 7,950)", [
      "energy_charges",
      "fpa",
      "gst",
      "electricity_duty",
      "tv_fee",
      "meter_rent",
      "arrears",
      "amount_within_due_date",
    ]),
    confidence: "low",
  },
  {
    code: "units_match",
    status: "ok",
    severity: "info",
    title: "Units match the meter readings",
    evidence: sampleEvidence("12,450 − 12,150 = 300", ["present_reading", "previous_reading", "units"]),
    confidence: "high",
  },
  {
    code: "late_surcharge",
    status: "ok",
    severity: "info",
    title: "Late payment amount looks plausible",
    evidence: sampleEvidence("8,745 − 7,950 = 795 (10% of 7,950)", ["amount_after_due_date", "amount_within_due_date"]),
    confidence: "medium",
  },
];

export const sampleExplanation: string[] = [
  "یہ نومبر 2026 کا بجلی کا بل ہے۔ آپ نے 300 یونٹ استعمال کیے۔",
  "آخری تاریخ 24-12-2026 ہے۔ اس تاریخ تک PKR 7,950 ادا کریں۔ دیر ہونے پر PKR 8,745 دینے ہوں گے۔",
  "ہم جو چارجز پڑھ سکے ان کا جوڑ کل رقم سے PKR 180 کم ہے۔ یہ پکا نہیں کہ بل غلط ہے، اس لیے بل خود بھی دیکھ لیں۔",
];
