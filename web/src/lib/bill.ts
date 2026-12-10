/**
 * Shapes of an extracted bill and its findings, mirroring kaghaz/schemas and
 * kaghaz/checks (HTTP contract: kb/modules/api.md).
 */

export interface Field {
  /** Money and quantities arrive as decimal strings; never parse them to float. */
  value: string | null;
  evidence: { page: number; quote: string } | null;
  missing_reason: string | null;
}

export type BillFieldName =
  | "company"
  | "reference_number"
  | "consumer_number"
  | "billing_month"
  | "issue_date"
  | "due_date"
  | "units"
  | "previous_reading"
  | "present_reading"
  | "energy_charges"
  | "fpa"
  | "gst"
  | "electricity_duty"
  | "tv_fee"
  | "meter_rent"
  | "arrears"
  | "amount_within_due_date"
  | "amount_after_due_date";

export type Bill = Record<BillFieldName, Field>;

export interface Finding {
  code: string;
  severity: "info" | "warning" | "problem";
  /** "unsure" means the check could not decide; it is never a soft "ok". */
  status: "flagged" | "ok" | "unsure";
  confidence: "high" | "medium" | "low";
  title: string;
  evidence: {
    items: { field: BillFieldName; value: string; page: number; quote: string }[];
    arithmetic: string;
    missing_fields: string[];
    /** Charge lines the bill does not have; counted as 0 in the arithmetic. */
    not_printed_fields: string[];
  };
}

const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

/** "-7950.5" → "PKR -7,950.5", by string handling so no digit is ever rounded. */
export function formatMoney(value: string): string {
  const match = /^(-?)(\d+)(\.\d+)?$/.exec(value);
  if (!match) return value;
  const [, sign, whole, fraction = ""] = match;
  return `PKR ${sign}${whole.replace(/\B(?=(\d{3})+$)/g, ",")}${fraction}`;
}

/** "2026-12-24" → "24 Dec 2026", without a Date object (no timezone shifts). */
export function formatDate(value: string, { monthOnly = false } = {}): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  const month = match && MONTHS[Number(match[2]) - 1];
  if (!match || !month) return value;
  return monthOnly ? `${month} ${match[1]}` : `${Number(match[3])} ${month} ${match[1]}`;
}

const MONEY: BillFieldName[] = [
  "energy_charges",
  "fpa",
  "gst",
  "electricity_duty",
  "tv_fee",
  "meter_rent",
  "arrears",
  "amount_within_due_date",
  "amount_after_due_date",
];

export const FIELD_LABELS: Record<BillFieldName, string> = {
  company: "Company",
  reference_number: "Reference number",
  consumer_number: "Consumer number",
  billing_month: "Billing month",
  issue_date: "Issue date",
  due_date: "Due date",
  units: "Units (kWh)",
  previous_reading: "Previous reading",
  present_reading: "Present reading",
  energy_charges: "Energy charges",
  fpa: "Fuel price adjustment",
  gst: "GST",
  electricity_duty: "Electricity duty",
  tv_fee: "TV fee",
  meter_rent: "Meter rent",
  arrears: "Arrears",
  amount_within_due_date: "Pay within due date",
  amount_after_due_date: "Pay after due date",
};

export function displayValue(name: BillFieldName, value: string): string {
  if (MONEY.includes(name)) return formatMoney(value);
  if (name === "billing_month") return formatDate(value, { monthOnly: true });
  if (name === "due_date" || name === "issue_date") return formatDate(value);
  return value;
}
