/**
 * Shapes of an extracted bill and its findings, mirroring kaghaz/schemas and
 * kaghaz/checks (HTTP contract: kb/modules/api.md).
 */

export interface Field {
  /** Money and quantities arrive as decimal strings; never parse them to float. */
  value: string | null;
  evidence: { page: number; quote: string } | null;
  missing_reason: string | null;
  /** The document has no such line, as opposed to "could not be read". */
  not_printed?: boolean;
}

export const DOCUMENT_TYPES = {
  electricity_bill: "Electricity bill",
  gas_bill: "Gas bill",
  rent_agreement: "Rent agreement",
  bank_statement: "Bank statement",
} as const;
export type DocumentType = keyof typeof DOCUMENT_TYPES;

/** null (rows from before types existed) reads as electricity; an unknown type as null. */
export function documentType(type: string | null | undefined): DocumentType | null {
  if (!type) return "electricity_bill";
  return Object.hasOwn(DOCUMENT_TYPES, type) ? (type as DocumentType) : null;
}

export const FIELD_LABELS = {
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
  energy_mmbtu: "Energy used (MMBTU)",
  gross_calorific_value: "Gross calorific value (GCV)",
  gas_charges: "Gas charges",
  fixed_charges: "Fixed charges",
  late_payment_surcharge: "Late payment surcharge",
  landlord: "Landlord",
  tenant: "Tenant",
  rent_amount: "Monthly rent",
  rent_payment_day: "Monthly payment day",
  start_date: "Start date",
  end_date: "End date",
  deposit: "Security deposit",
  increase_clause: "Rent increase",
  notice_clause: "Notice period",
  renewal_clause: "Renewal terms",
  bank_name: "Bank",
  opening_balance: "Opening balance",
  closing_balance: "Closing balance",
  total_debits: "Total money out",
  total_credits: "Total money in",
  total_fees: "Total fees",
  /** Not a field: a money-out row a bank finding relies on. */
  debit: "Payment line",
};

export type BillFieldName = keyof typeof FIELD_LABELS;
/** Holds the fields of its document's type only. */
export type Bill = Partial<Record<BillFieldName, Field>>;

/** The fields of each type, in display order (kaghaz/schemas). */
export const TYPE_FIELDS: Record<DocumentType, readonly BillFieldName[]> = {
  electricity_bill: [
    "company", "reference_number", "consumer_number", "billing_month", "issue_date", "due_date",
    "units", "previous_reading", "present_reading", "energy_charges", "fpa", "gst",
    "electricity_duty", "tv_fee", "meter_rent", "arrears", "amount_within_due_date",
    "amount_after_due_date",
  ],
  gas_bill: [
    "company", "consumer_number", "billing_month", "issue_date", "due_date", "previous_reading",
    "present_reading", "energy_mmbtu", "gross_calorific_value", "gas_charges", "fixed_charges",
    "gst", "meter_rent", "arrears", "late_payment_surcharge", "amount_within_due_date",
    "amount_after_due_date",
  ],
  rent_agreement: [
    "landlord", "tenant", "rent_amount", "rent_payment_day", "start_date", "end_date", "deposit",
    "increase_clause", "notice_clause", "renewal_clause",
  ],
  bank_statement: [
    "bank_name", "start_date", "end_date", "opening_balance", "closing_balance", "total_debits",
    "total_credits", "total_fees",
  ],
};

export interface Finding {
  code: string;
  severity: "info" | "warning" | "problem";
  /** "unsure" means the check could not decide; it is never a soft "ok". */
  status: "flagged" | "ok" | "unsure";
  confidence: "high" | "medium" | "low";
  title: string;
  evidence: {
    items: {
      field: BillFieldName;
      value: string;
      page: number;
      quote: string;
      /** Set when the value was read from another stored document. */
      document_id?: number;
    }[];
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
  "energy_charges", "fpa", "gst", "electricity_duty", "tv_fee", "meter_rent", "arrears",
  "amount_within_due_date", "amount_after_due_date", "gas_charges", "fixed_charges",
  "late_payment_surcharge", "rent_amount", "deposit", "opening_balance", "closing_balance",
  "total_debits", "total_credits", "total_fees", "debit",
];
const DATES: BillFieldName[] = ["due_date", "issue_date", "start_date", "end_date"];

export function displayValue(name: BillFieldName, value: string): string {
  if (MONEY.includes(name)) return formatMoney(value);
  if (name === "billing_month") return formatDate(value, { monthOnly: true });
  if (DATES.includes(name)) return formatDate(value);
  return value;
}
