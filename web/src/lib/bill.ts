/** Shapes returned by the Kaghaz API. */

export interface Field {
  /** Money and quantities arrive as decimal strings; never parse them to float. */
  value: string | null;
  evidence: { page: number; quote: string } | null;
  missing_reason: string | null;
  not_printed?: boolean;
}

export type DocumentType = "electricity_bill" | "gas_bill" | "rent_agreement" | "bank_statement";

type ElectricityFieldName =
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

type GasFieldName =
  | "energy_mmbtu"
  | "gross_calorific_value"
  | "gas_charges"
  | "fixed_charges"
  | "late_payment_surcharge";

const RENT_FIELDS = [
  "landlord", "tenant", "rent_amount", "rent_payment_day", "start_date", "end_date",
  "deposit", "increase_clause", "notice_clause", "renewal_clause",
] as const;
const BANK_FIELDS = [
  "bank_name", "start_date", "end_date", "opening_balance", "closing_balance",
  "total_debits", "total_credits", "total_fees",
] as const;
type HouseholdFieldName = typeof RENT_FIELDS[number] | typeof BANK_FIELDS[number] | "bank_transaction";

export type BillFieldName = ElectricityFieldName | GasFieldName | HouseholdFieldName;
export type Bill = Record<ElectricityFieldName, Field> & Partial<Record<GasFieldName | HouseholdFieldName, Field>>;

export interface Finding {
  code: string;
  status: "flagged" | "unsure" | "ok";
  severity: "info" | "warning" | "problem";
  title: string;
  evidence: {
    arithmetic: string;
    items: { field: string; value: string; page: number; quote: string; document_id?: number | null }[];
    missing_fields: string[];
    not_printed_fields?: string[];
  };
  confidence: "high" | "medium" | "low";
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
  "gas_charges",
  "fixed_charges",
  "late_payment_surcharge",
  "rent_amount",
  "deposit",
  "opening_balance",
  "closing_balance",
  "total_debits",
  "total_credits",
  "total_fees",
  "bank_transaction",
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
  energy_mmbtu: "Energy consumed (MMBTU)",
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
  total_debits: "Total debits",
  total_credits: "Total credits",
  total_fees: "Total fees",
  bank_transaction: "Debit entry",
};

const GAS_FIELDS = [
  "company", "consumer_number", "billing_month", "issue_date", "due_date",
  "previous_reading", "present_reading", "energy_mmbtu", "gross_calorific_value",
  "gas_charges", "fixed_charges", "gst", "meter_rent", "arrears", "late_payment_surcharge",
  "amount_within_due_date", "amount_after_due_date",
] as const satisfies readonly BillFieldName[];
const EXTRA_FIELDS = new Set<BillFieldName>([
  "energy_mmbtu", "gross_calorific_value", "gas_charges", "fixed_charges", "late_payment_surcharge",
  ...RENT_FIELDS, ...BANK_FIELDS, "bank_transaction",
]);

export function fieldsFor(type?: string | null): readonly BillFieldName[] {
  if (type === "gas_bill") return GAS_FIELDS;
  if (type === "rent_agreement") return RENT_FIELDS;
  if (type === "bank_statement") return BANK_FIELDS;
  return (Object.keys(FIELD_LABELS) as BillFieldName[]).filter((name) => !EXTRA_FIELDS.has(name));
}

export function displayValue(name: BillFieldName, value: string): string {
  if (MONEY.includes(name)) return formatMoney(value);
  if (name === "billing_month") return formatDate(value, { monthOnly: true });
  if (["due_date", "issue_date", "start_date", "end_date"].includes(name)) return formatDate(value);
  return value;
}
