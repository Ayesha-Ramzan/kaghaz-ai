/** An invented bill for the demo page. Matches public/sample-bill.svg. */
import type { Bill, BillFieldName, Field, Finding } from "./bill";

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

/** Evidence taken from the sample bill, so it cannot drift from the fields above. */
const cite = (...names: BillFieldName[]) =>
  names.map((field) => {
    const { value, evidence } = sampleBill[field];
    return { field, value: value!, ...evidence! };
  });

export const sampleFindings: Finding[] = [
  {
    code: "units_match",
    severity: "info",
    status: "ok",
    confidence: "high",
    title: "The units match the meter readings",
    evidence: {
      items: cite("present_reading", "previous_reading", "units"),
      arithmetic: "12450 - 12150 = 300",
      missing_fields: [],
      not_printed_fields: [],
    },
  },
  {
    code: "components_sum",
    severity: "problem",
    status: "flagged",
    confidence: "high",
    title: "The charges do not add up to the amount payable",
    evidence: {
      items: cite(
        "energy_charges",
        "fpa",
        "gst",
        "electricity_duty",
        "tv_fee",
        "meter_rent",
        "arrears",
        "amount_within_due_date",
      ),
      arithmetic:
        "7770 = 6000 + 450 + 1170 + 90 + 35 + 25 + 0; the bill's amount within the due date is 7950; the bill asks for 180 more than its charges add up to",
      missing_fields: [],
      not_printed_fields: [],
    },
  },
  {
    code: "late_surcharge",
    severity: "info",
    status: "ok",
    confidence: "medium",
    title: "The late payment surcharge is in a plausible range",
    evidence: {
      items: cite("amount_within_due_date", "amount_after_due_date"),
      arithmetic: "795 = 8745 - 7950, which is 10.00% of 7950",
      missing_fields: [],
      not_printed_fields: [],
    },
  },
];

export const sampleExplanation: string[] = [
  "یہ نومبر 2026 کا بجلی کا بل ہے۔ آپ نے 300 یونٹ استعمال کیے۔",
  "آخری تاریخ 24-12-2026 ہے۔ اس تاریخ تک PKR 7,950 ادا کریں۔ دیر ہونے پر PKR 8,745 دینے ہوں گے۔",
  "ہم جو چارجز پڑھ سکے ان کا جوڑ کل رقم سے PKR 180 کم ہے۔ یہ پکا نہیں کہ بل غلط ہے، اس لیے بل خود بھی دیکھ لیں۔",
];
